"""GOOG's pre-event tape at ONE-MINUTE resolution. Hunting the spoor.

GOOG reported after the close on 2026-10-28 and fell 12.5% on 10-29. The
aggregate flow was net put SELLING (-5% over the span, -13% on the eve), so the
majority was bullish and wrong. If an informed buyer was there, they are inside
the other side of those prints.

1m option candles carry bid_volume and ask_volume and reach back ~3 months, so
late October is available. At 1m a sweep is a single bar; at 1h it is averaged
into the noise, which is why the dissent test at 1h found nothing.

Collects puts 0.85-1.05 of spot, calls 1.00-1.15, expiries 10-30 / 11-06 /
11-13 / 11-20, sessions 2026-10-19 to 2026-10-29, plus GOOG itself at 1m for
context (was the put buying into strength or into weakness?).

Writes goog_1m.csv.

Usage:  python3.12 study/spoor/goog_spoor.py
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
OUT = H / "goog_1m.csv"
SPOT = 322.35
STEP = 2.5
EXPS = ["261030", "261106", "261113", "261120"]
START = date(2026, 10, 19)
CHUNK, TIMEOUT, BUDGET = 40, 2.0, 90.0
FIELDS = ["sym", "side", "contract", "expiry", "strike", "ts", "date",
          "open", "close", "volume", "bid_volume", "ask_volume",
          "open_interest", "iv", "vwap"]


def strikes(lo, hi):
    out, k = [], int(SPOT * lo / STEP) * STEP
    while k <= SPOT * hi:
        out.append(round(k, 2))
        k += STEP
    return out


async def candles(session, syms, interval="1m"):
    got, errs = defaultdict(list), 0
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], interval,
                    start_time=datetime.combine(START, datetime.min.time(),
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
            errs += 1
        print(f"    chunk {i//CHUNK+1}/{(len(syms)-1)//CHUNK+1}  "
              f"{sum(len(v) for v in got.values()):,} bars", flush=True)
    return got, errs


async def main():
    puts = [(f".GOOG{e}P{k:g}", "P", e, k) for e in EXPS for k in strikes(0.85, 1.05)]
    calls = [(f".GOOG{e}C{k:g}", "C", e, k) for e in EXPS for k in strikes(1.00, 1.15)]
    pairs = puts + calls
    print(f"  {len(pairs)} option symbols ({len(puts)} puts, {len(calls)} calls), "
          f"1m from {START}", flush=True)
    s = await fdj.get_session()
    data, errs = await candles(s, [p[0] for p in pairs])
    meta = {p[0]: (p[1], p[2], p[3]) for p in pairs}
    eq, _ = await candles(s, ["GOOG"])
    n = 0
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for cn, bars in list(data.items()) + list(eq.items()):
            m = meta.get(cn, ("EQ", "", 0.0))
            for c in bars:
                dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                w.writerow(dict(
                    sym="GOOG", side=m[0], contract=cn, expiry=m[1], strike=m[2],
                    ts=dt.isoformat(), date=dt.date().isoformat(),
                    open=c.open, close=c.close, volume=c.volume,
                    bid_volume=c.bid_volume, ask_volume=c.ask_volume,
                    open_interest=c.open_interest, iv=c.imp_volatility,
                    vwap=c.vwap))
                n += 1
    print(f"\n  wrote {OUT.name}  {n:,} bars   chunk errors {errs}", flush=True)


asyncio.run(main())
