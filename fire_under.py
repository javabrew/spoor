"""1-MINUTE stock bars for the FIVE October fire names, before they roll off.

WHY NOW. The hedging mechanics say the stock's direction around a qualifying
call purchase identifies WHOSE call it is:

    a real informed CALL buy  -> dealer is short the call, short delta
                              -> dealer BUYS stock  -> stock ticks UP
    a dealer's own call buy   -> he is hedging a PUT sold to an informed bear
                              -> he SELLS stock      -> stock ticks DOWN

That is a mechanism-derived discriminator for exactly the cases that cost us
(NOW -26.9%, FTNT -20.2%, COIN, ILMN - all aggressive long calls before
crashes). It cannot be tested on the five October fires because those names were
never in the forward 1-minute collection, and dxFeed keeps ~8,001 bars per
symbol = ~23 trading days. The fire windows are 17-26 days old, so this is
fetchable for about another week and then gone.

Same mechanics as tns_under.py; only the symbol list differs. Writes to its own
file so it cannot disturb the forward corpus.

Usage: python3.12 fire_under.py [days_back]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "DX_eqbar_1min_oct26fires.csv"
SYMS = ["FTAI", "VRT", "FLEX", "ALGN", "FIX"]
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 32.0
CHUNK, BUDGET, TIMEOUT, QUIET = 5, 180.0, 8.0, 4
COLS = ["sym", "minute_utc", "open", "high", "low", "close", "volume", "vwap", "count"]

async def main():
    have = set()
    if OUT.exists():
        for r in csv.DictReader(OUT.open()): have.add((r["sym"], r["minute_utc"]))
    print("  %d symbols, %d rows on file, asking %.0f days back"
          % (len(SYMS), len(have), DAYS), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    sess = await fdj.get_session()
    start = datetime.now(timezone.utc) - timedelta(days=DAYS)
    def num(x):
        try: return "" if x is None else float(x)
        except Exception: return ""
    got = defaultdict(dict)
    try:
        async with DXLinkStreamer(sess) as st:
            await st.subscribe_candle(SYMS, "1m", start_time=start)
            it = st.listen(Candle).__aiter__()
            t0, quiet, anyrow = time.time(), 0, False
            while time.time() - t0 < BUDGET:
                try: cd = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                except asyncio.TimeoutError:
                    quiet += 1
                    if anyrow and quiet >= QUIET: break
                    continue
                except StopAsyncIteration: break
                quiet = 0
                if cd.close is None: continue
                k = cd.event_symbol.split("{")[0]
                if k not in SYMS: continue
                anyrow = True
                m = datetime.fromtimestamp(cd.time/1000, tz=timezone.utc)
                got[k][m.isoformat()] = cd
    except Exception as ex:
        print("    stream error: %s" % str(ex)[:90], flush=True)
    n = 0
    for sym in sorted(got):
        ms = sorted(got[sym])
        print("    %-6s %5d bars  %s .. %s" % (sym, len(ms), ms[0][:16], ms[-1][:16]), flush=True)
        for m in ms:
            if (sym, m) in have: continue
            cd = got[sym][m]
            w.writerow([sym, m, num(cd.open), num(cd.high), num(cd.low), num(cd.close),
                        num(cd.volume), num(getattr(cd, "vwap", None)),
                        num(getattr(cd, "count", None))])
            n += 1
    fh.close()
    print("  wrote %d new rows -> %s" % (n, OUT.name), flush=True)

if __name__ == "__main__":
    asyncio.run(main())
