"""1-HOUR bars with signed volume, for the intraday directional test.

Verified 2026-10-31: 1h option candles reach back ~9 months and carry
bid_volume, ask_volume and imp_volatility. 5m reaches only ~3 months. Daily
bars average opposing flow together - if informed buyers lift offers in three
bars and market makers sell it back across the rest of the session, the DAILY
net is ~0 while the intraday pattern is obvious. That averaging is why the
daily directional test was null, and it is the one thing 1h bars can fix.

Only the SELECTED expiry is collected - nearest at the anchor, plus the next if
the nearest is 1-5 DTE. The rule is calendar-deterministic so it needs no data
to apply, and it cuts the symbol count ~6x versus every Friday.

Strikes 0.60-1.05 of spot for puts, 0.95-1.40 for calls, spot taken STRICTLY
BEFORE the anchor. Sessions back: 12, enough for a 7-to-1 window plus slack.

Incremental and resumable. Writes panel_intra.csv.

Usage:  python3.12 study/spoor/collect_intraday_signed.py [draw] [out]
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
DRAW = H / (sys.argv[1] if len(sys.argv) > 1 else "intraday_draw.json")
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "panel_intra.csv")
DAYS_BACK = 20
P_LO, P_HI, C_LO, C_HI = 0.60, 1.05, 0.95, 1.40
CHUNK, TIMEOUT, BUDGET = 60, 2.0, 60.0
FIELDS = ["grp", "sym", "anchor", "gap", "side", "contract", "expiry", "strike",
          "ts", "date", "close", "volume", "bid_volume", "ask_volume",
          "open_interest", "iv", "vwap"]


def expiries_for(anchor):
    """nearest Friday after the anchor; plus the next if the nearest is 1-5 DTE"""
    f, x = [], anchor + timedelta(days=1)
    while len(f) < 3:
        if x.weekday() == 4:
            f.append(x)
        x += timedelta(days=1)
    keep = [f[0]]
    if (f[0] - anchor).days <= 5:
        keep.append(f[1])
    return keep


async def candles(session, syms, start):
    got, tod = defaultdict(list), date.today()
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1h",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:   # PHANTOM GUARD
                            continue
                        dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                        if dt.date() >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]].append(
                            (dt, float(c.close), float(c.volume),
                             float(c.bid_volume or 0), float(c.ask_volume or 0),
                             float(c.open_interest or 0),
                             float(c.imp_volatility or 0), float(c.vwap or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    draw = json.loads(DRAW.read_text())
    eq = json.loads((D / "equity_daily.json").read_text())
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
    todo = [t for t in draw if (t["grp"], t["sym"], t["anchor"]) not in done
            and px.get(t["sym"])]
    print(f"  draw {len(draw)}  done {len(done)}  to collect {len(todo)}",
          flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()
    tot, empty, t0 = 0, 0, time.time()
    for i, t in enumerate(todo, 1):
        sym, anchor, stp = t["sym"], date.fromisoformat(t["anchor"]), t["step"]
        ser = px[sym]
        ks = sorted(k for k in ser if k < anchor)      # STRICTLY BEFORE
        if not ks or (anchor - ks[-1]).days > 7:
            continue
        spot = ser[ks[-1]]
        pairs = []
        for e in expiries_for(anchor):
            k = int(spot * P_LO / stp) * stp
            while k <= spot * P_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}P{round(k,2):g}", "P", e, round(k, 2)))
                k += stp
            k = int(spot * C_LO / stp) * stp
            while k <= spot * C_HI:
                if k > 0:
                    pairs.append((f".{sym}{e:%y%m%d}C{round(k,2):g}", "C", e, round(k, 2)))
                k += stp
        data = await candles(s, [p[0] for p in pairs],
                             anchor - timedelta(days=DAYS_BACK))
        meta = {p[0]: (p[1], p[2], p[3]) for p in pairs}
        n = 0
        for cn, rws in data.items():
            side, e, kk = meta[cn]
            for dt, c, v, bv, av, oi, iv, vw in rws:
                if dt.date() > anchor:
                    continue
                w.writerow(dict(grp=t["grp"], sym=sym, anchor=t["anchor"],
                                gap=t["gap"], side=side, contract=cn,
                                expiry=e.isoformat(), strike=kk,
                                ts=dt.isoformat(), date=dt.date().isoformat(),
                                close=c, volume=v, bid_volume=bv,
                                ask_volume=av, open_interest=oi, iv=iv, vwap=vw))
                n += 1
        if n == 0:
            empty += 1
        fh.flush()
        tot += n
        if i % 10 == 0:
            el = time.time() - t0
            print(f"  [{i}/{len(todo)}] {t['grp']:<12} {sym:<6} {anchor}  "
                  f"{n:>5} rows  total {tot:,}  "
                  f"ETA {el/i*(len(todo)-i)/60:.0f} min", flush=True)
    fh.close()
    print(f"\n  wrote {OUT.name}  {tot:,} rows   empty {empty}", flush=True)


asyncio.run(main())
