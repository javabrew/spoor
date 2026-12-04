"""Collect PUT candles for the down-event sample, with EXPIRY AND WINDOW left
as analysis choices rather than baked into the collection.

The user's rule, 2026-10-31: "If the nearest expiration is very close (1-5
days) you need to ALSO look for the next one. Monthly or weekly does not
matter. If expiration > 5 days it should suffice. And yes, a LADDER built in
10-to-1 or 7-to-1 days prior to announcement."

The previous panel took 3 MONTHLIES, which misses the short-dated expiry where
the money was in both GOOG and INTC - INTC's blatant print, 10,304 contracts
into open interest of 238 at $0.05, was a short weekly, invisible to a
monthly-only panel. So collect EVERY Friday expiry out to MAX_DTE and let the
analysis pick. Days back is widened to cover a 10-session window plus a
baseline before it.

Writes panel_down2.csv. Incremental and resumable.

Usage:  python3.12 study/spoor/collect_down2.py [draw.json] [out.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
DRAW = H / (sys.argv[1] if len(sys.argv) > 1 else "down_draw.json")
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "panel_down2.csv")
MAX_DTE = 45          # every Friday expiry from 1 to 45 days after the anchor
DAYS = 45             # calendar days back: ~31 sessions, enough for 10-to-1
                      # plus a baseline before it
LO, HI = 0.60, 1.10   # PUTS: the OTM wing is BELOW spot
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 30.0
FIELDS = ["grp", "sym", "anchor", "gap", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]


def fridays_after(d, max_dte):
    out, x = [], d + timedelta(days=1)
    while (x - d).days <= max_dte:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def candles(session, syms, start):
    got, tod = defaultdict(list), date.today()
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:   # PHANTOM GUARD
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    draw = json.loads(DRAW.read_text())
    conv = json.loads((D / "strike_conv.json").read_text())
    eq = json.loads((D / "equity_daily.json").read_text())

    def step(s):
        c = conv.get(s)
        v = c.get("step") if isinstance(c, dict) else c
        return float(v) if v else None

    px = {}
    for s, v in eq.items():
        d = {}
        for k, x in v.items():
            if len(k) != 10:
                continue
            c = x[0] if isinstance(x, list) else x
            if c:
                d[date.fromisoformat(k)] = float(c)
        if d:
            px[s] = d

    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["grp"], r["sym"], r["anchor"]))
    todo = [t for t in draw
            if (t["grp"], t["sym"], t["anchor"]) not in done
            and (t.get("step") or step(t["sym"])) and
            (px.get(t["sym"]) or t.get("spot"))]
    print(f"  draw {len(draw)}  done {len(done)}  to collect {len(todo)}",
          flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()

    tot, empty = 0, 0
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        ser = px.get(sym) or {}
        stp = t.get("step") or step(sym)
        ks = sorted(k for k in ser if k < anchor)      # STRICTLY BEFORE
        if ks and (anchor - ks[-1]).days <= 7:
            spot = ser[ks[-1]]
        elif t.get("spot"):
            spot = float(t["spot"])
        else:
            continue
        strikes, k = [], int(spot * LO / stp) * stp
        while k <= spot * HI:
            if k > 0:
                strikes.append(round(k, 2))
            k += stp
        exps = fridays_after(anchor, MAX_DTE)
        pairs = [(f".{sym}{e:%y%m%d}P{kk:g}", e, kk)
                 for e in exps for kk in strikes]
        data = await candles(s, [p[0] for p in pairs],
                             anchor - timedelta(days=DAYS))
        meta = {p[0]: (p[1], p[2]) for p in pairs}
        lo = anchor - timedelta(days=DAYS)
        sess = sorted({d for rws in data.values() for d, *_ in rws
                       if lo <= d <= anchor})
        if not sess:
            empty += 1
            continue
        idx = {d: n for n, d in enumerate(reversed(sess))}
        n = 0
        for cn, rws in data.items():
            e, kk = meta[cn]
            for d, c, v, o in rws:
                if not (lo <= d <= anchor):
                    continue
                sp = ser.get(d) or spot
                w.writerow(dict(grp=t["grp"], sym=sym, anchor=t["anchor"],
                                gap=t.get("gap", 0), contract=cn,
                                expiry=e.isoformat(), strike=kk,
                                date=d.isoformat(), sessions_before=idx[d],
                                close=c, volume=v, open_interest=o, spot=sp,
                                moneyness=round(kk / sp, 4) if sp else "",
                                dte=(e - d).days))
                n += 1
        fh.flush()
        tot += n
        if i % 10 == 0:
            print(f"  [{i}/{len(todo)}] {t['grp']:<5} {sym:<6} {anchor}  "
                  f"{len(exps)} exps  {n:>5} rows   total {tot:,}", flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}  {tot:,} rows   empty {empty}", flush=True)


asyncio.run(main())
