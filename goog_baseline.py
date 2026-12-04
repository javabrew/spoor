"""GOOG's OWN baseline: are those one-sided put lifts unusual FOR GOOG?

The event span (2026-10-19..10-28) showed 25 minutes buying +6,739 contracts
net while the whole span sold 6,489. Striking - unless GOOG does that every
week. GOOG trades enormous option volume and a 490-contract minute may be
routine, so the finding means nothing without its own distribution.

Three quiet 8-session spans inside the ~3-month 1m retention, each with no
earnings in it (GOOG reported 2026-07-22 and 2026-10-28):
    2026-08-19, 2026-09-16, 2026-10-14   (anchors; the 8 sessions before each)

Puts only, strikes 0.85-1.05 of the then-spot, four Friday expiries ahead,
1-minute bars - identical geometry to the event measurement.

Writes goog_base_1m.csv.

Usage:  python3.12 study/spoor/goog_baseline.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "goog_base_1m.csv"
ANCHORS = [date(2026, 10, 2), date(2026, 10, 9), date(2026, 10, 16)]
STEP = 2.5
BACK_DAYS = 13          # ~8 sessions
CHUNK, TIMEOUT, BUDGET = 40, 2.0, 90.0
FIELDS = ["anchor", "contract", "expiry", "strike", "ts", "date",
          "close", "volume", "bid_volume", "ask_volume", "open_interest", "iv"]


def fridays(d, n=4):
    out, x = [], d + timedelta(days=1)
    while len(out) < n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def pull(session, syms, start, interval="1m"):
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], interval,
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:
                            continue
                        got[c.event_symbol.split("{")[0]].append(c)
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    s = await fdj.get_session()
    dly = await pull(s, ["GOOG"], date(2026, 7, 1), "1d")
    px = {}
    for c in dly.get("GOOG", []):
        px[datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()] = float(c.close)
    print(f"  GOOG daily closes: {len(px)} bars", flush=True)

    n = 0
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for a in ANCHORS:
            ks = sorted(k for k in px if k <= a)
            if not ks:
                print(f"  {a}  no spot")
                continue
            spot = px[max(ks)]
            strikes, k = [], int(spot * 0.85 / STEP) * STEP
            while k <= spot * 1.05:
                strikes.append(round(k, 2))
                k += STEP
            exps = fridays(a)
            syms = [f".GOOG{e:%y%m%d}P{kk:g}" for e in exps for kk in strikes]
            print(f"  {a}  spot {spot:.2f}  {len(strikes)} strikes x {len(exps)} "
                  f"expiries = {len(syms)} symbols", flush=True)
            data = await pull(s, syms, a - timedelta(days=BACK_DAYS))
            for cn, bars in data.items():
                kk = float(cn.split("P")[-1])
                for c in bars:
                    dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                    if dt.date() > a:
                        continue
                    w.writerow(dict(anchor=a.isoformat(), contract=cn,
                                    expiry=cn[5:11], strike=kk,
                                    ts=dt.isoformat(), date=dt.date().isoformat(),
                                    close=c.close, volume=c.volume,
                                    bid_volume=c.bid_volume,
                                    ask_volume=c.ask_volume,
                                    open_interest=c.open_interest,
                                    iv=c.imp_volatility))
                    n += 1
            print(f"       -> {n:,} bars so far", flush=True)
    print(f"\n  wrote {OUT.name}  {n:,} bars", flush=True)


asyncio.run(main())
