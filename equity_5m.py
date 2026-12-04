"""The UNDERLYING at 5-minute, for every name in panel_parts.csv.

Backfill for the recurring error: moneyness was judged against the PRIOR DAY's
close held fixed all session. 39% of the 4,108 traces sit closer to spot than a
typical one-day move in these names, so an ordinary intraday swing
reclassifies them.

With this, the OTM test uses the underlying's price at the TIMESTAMP OF THE
OPTION BAR, which is what it should always have done.

Writes equity_5m.csv.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "equity_5m.csv"
START = date(2026, 7, 25)
CHUNK, TIMEOUT, BUDGET = 60, 1.5, 70.0

syms = sorted({r["sym"] for r in csv.DictReader(open(H / "panel_parts.csv"))})
print(f"  {len(syms)} distinct underlyings, 5m from {START}", flush=True)


async def main():
    s = await fdj.get_session()
    tod = date.today()
    n, errs = 0, 0
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["sym", "ts", "date", "close", "volume"])
        w.writeheader()
        for i in range(0, len(syms), CHUNK):
            t0 = time.time()
            got = defaultdict(list)
            try:
                async with DXLinkStreamer(s) as st:
                    await st.subscribe_candle(
                        syms[i:i + CHUNK], "5m",
                        start_time=datetime.combine(START, datetime.min.time(),
                                                    tzinfo=timezone.utc))
                    it = st.listen(Candle).__aiter__()
                    try:
                        while time.time() - t0 < BUDGET:
                            c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                            if c.close is None or float(c.close) <= 0:
                                continue
                            dt = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                            if dt.date() >= tod:
                                continue
                            got[c.event_symbol.split("{")[0]].append(
                                (dt, float(c.close), float(c.volume or 0)))
                    except Exception:
                        pass
            except Exception as e:
                errs += 1
                print(f"    chunk {i} FAILED {type(e).__name__}", flush=True)
            for sym, bars in got.items():
                for dt, c, v in bars:
                    w.writerow(dict(sym=sym, ts=dt.isoformat(),
                                    date=dt.date().isoformat(), close=c, volume=v))
                    n += 1
            print(f"    {min(i+CHUNK,len(syms))}/{len(syms)}  {len(got)} named  "
                  f"{n:,} bars", flush=True)
    print(f"\n  wrote {OUT.name}  {n:,} bars   chunk failures {errs}", flush=True)


asyncio.run(main())
