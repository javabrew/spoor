"""Collect PUT daily candles for the down-event sample in down_draw.json.

100 down gaps (-15% to -60%, 8-K that day) + 100 price-matched controls.
Same geometry as collect_mine_puts.py so the ladder is comparable:
strikes 0.60-1.10 of spot, 3 monthlies after the anchor, 32 days back.

THREE THINGS CARRIED OVER DELIBERATELY:
  spot STRICTLY BEFORE the anchor. Centring the grid on the anchor-date price
  uses a price that ALREADY CONTAINS the gap; positives then carry grids offset
  from their pre-event spot and a model reads the offset as the answer.
  Measured 2026-10-25: a spurious AUC of 0.854.
  PHANTOM GUARD. DXFeed returns a candle for ANY syntactically valid option
  symbol with a close and a NULL volume. Only non-null volume proves a trade.
  CHUNK 100 / timeout 1.5, not 35 / 4.0 - a strike grid is mostly empty
  symbols and every empty chunk waits out the full timeout.

Incremental and resumable: appends per window, skips (grp, sym, anchor) already
present. Writes panel_down.csv.

Usage:  python3.12 study/spoor/collect_down.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = H / "panel_down.csv"
DAYS, CHUNK, N_EXP, TIMEOUT = 32, 100, 3, 1.5
LO, HI = 0.60, 1.10          # PUTS: the OTM wing is BELOW spot
BUDGET = 25.0                # live chains keep streaming during market hours
FIELDS = ["grp", "sym", "anchor", "gap", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies_after(d, n):
    out, y, m = [], d.year, d.month
    while len(out) < n:
        e = third_friday(y, m)
        if e > d:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


async def candles(session, syms, start):
    got, errs = defaultdict(list), 0
    import time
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
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            errs += 1
    return got, errs


async def main():
    draw = json.loads((H / "down_draw.json").read_text())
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
            and step(t["sym"]) and px.get(t["sym"])]
    print(f"  draw {len(draw)}  done {len(done)}  to collect {len(todo)}"
          f"   (DOWN {sum(1 for t in todo if t['grp']=='DOWN')}, "
          f"CTRL {sum(1 for t in todo if t['grp']=='CTRL')})", flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()

    tot, empty = 0, 0
    for i, t in enumerate(todo, 1):
        sym, anchor = t["sym"], date.fromisoformat(t["anchor"])
        ser = px[sym]
        ks = sorted(k for k in ser if k < anchor)      # STRICTLY BEFORE
        if not ks or (anchor - ks[-1]).days > 7:
            continue
        spot = ser[ks[-1]]
        stp = step(sym)
        strikes, k = [], int(spot * LO / stp) * stp
        while k <= spot * HI:
            if k > 0:
                strikes.append(round(k, 2))
            k += stp
        pairs = [(f".{sym}{e:%y%m%d}P{kk:g}", e, kk)
                 for e in monthlies_after(anchor, N_EXP) for kk in strikes]
        data, _ = await candles(s, [p[0] for p in pairs],
                               anchor - timedelta(days=DAYS))
        meta = {p[0]: (p[1], p[2]) for p in pairs}
        lo = anchor - timedelta(days=DAYS)
        sess = sorted({d for rws in data.values() for d, *_ in rws
                       if lo <= d <= anchor})
        if not sess:
            empty += 1
            print(f"  [{i}/{len(todo)}] {t['grp']:<4} {sym:<6} {anchor}  EMPTY",
                  flush=True)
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
                                gap=t["gap"], contract=cn, expiry=e.isoformat(),
                                strike=kk, date=d.isoformat(),
                                sessions_before=idx[d], close=c, volume=v,
                                open_interest=o, spot=sp,
                                moneyness=round(kk / sp, 4) if sp else "",
                                dte=(e - d).days))
                n += 1
        fh.flush()
        tot += n
        if i % 10 == 0 or n == 0:
            print(f"  [{i}/{len(todo)}] {t['grp']:<4} {sym:<6} {anchor}  "
                  f"{n:>5} rows   total {tot:,}", flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}  {tot:,} rows   empty windows {empty}", flush=True)


asyncio.run(main())
