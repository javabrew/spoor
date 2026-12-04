"""Intraday bar archive for the index ETFs. Re-runnable; MERGES, never drops.

DXFeed retention is tiered and ROLLING, measured 2026-10-26:
    5m / 15m / 30m   ~3 months
    1h / 4h          ~9 months
    1d               back to 2022-12
So a day of 5-minute history is lost for every day we do not collect. This
script is meant to be run regularly; each run adds whatever is new and keeps
everything already stored.

Writes data/bars_intraday.csv  (sym, period, ts, open, high, low, close, volume)

Usage:  python3.12 study/spoor/collect_bars.py [SYM ...]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys
from datetime import datetime, timezone, timedelta
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(__file__).parent; D = H / "data"
OUT = D / "bars_intraday.csv"
SYMS = sys.argv[1:] or ["SPY", "QQQ", "IWM"]
PERIODS = ["5m", "15m", "30m", "1h"]
BACK = 400                      # beyond any retention tier; server truncates
FIELDS = ["sym", "period", "ts", "open", "high", "low", "close", "volume"]

async def pull(s, sym, period, start):
    got = {}
    async with DXLinkStreamer(s) as st:
        await st.subscribe_candle([sym], period, start_time=start)
        it = st.listen(Candle).__aiter__()
        try:
            while True:
                c = await asyncio.wait_for(it.__anext__(), timeout=6)
                if c.close is None:
                    continue
                ts = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                got[ts.isoformat()] = {
                    "sym": sym, "period": period, "ts": ts.isoformat(),
                    "open": c.open, "high": c.high, "low": c.low,
                    "close": c.close, "volume": c.volume}
        except asyncio.TimeoutError:
            pass
    return got

async def main():
    have = {}
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                have[(r["sym"], r["period"], r["ts"])] = r
    print(f"existing archive: {len(have):,} bars")
    s = await fdj.get_session()
    start = datetime.now(timezone.utc) - timedelta(days=BACK)
    added = 0
    for sym in SYMS:
        for period in PERIODS:
            try:
                got = await pull(s, sym, period, start)
            except Exception as e:
                print(f"  {sym:<5} {period:<4} ERROR {type(e).__name__}"); continue
            new = 0
            for ts, row in got.items():
                k = (sym, period, ts)
                if k not in have:
                    have[k] = row; new += 1
                else:
                    have[k] = row            # refresh the last, possibly partial, bar
            added += new
            if got:
                ds = sorted(got)
                print(f"  {sym:<5} {period:<4} {len(got):>6,} bars  "
                      f"{ds[0][:10]} .. {ds[-1][:10]}   new {new:,}")
    rows = sorted(have.values(), key=lambda r: (r["sym"], r["period"], r["ts"]))
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    print(f"\nwrote {OUT}: {len(rows):,} bars (+{added:,} this run)")

asyncio.run(main())
