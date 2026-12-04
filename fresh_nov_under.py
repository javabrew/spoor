"""1-MINUTE UNDERLYING bars for every name in the TimeAndSale tape.

WHY. Two things need minute-level spot and neither can be done from the option
tape alone:

  1. SPOT AT THE TIME. Moneyness must be computed from the stock price at the
     OBSERVATION, not at the anchor close. Breaking this has cost four separate
     results in this project and the user has raised it five times
     ([[feedback-spot-at-the-time]]).
  2. LEAD vs LAG. Option prints FOLLOW stock moves 3-12x more often than they
     precede them ([[option-flow-is-reactive]]). Without minute bars there is
     no way to tell an informed option buy from a reaction to a stock move
     that already happened, which is the difference between a spoor and an echo.

We do NOT collect a Quote stream. TimeAndSale fires only on trades and already
carries bid_price/ask_price AT THE TRADE at 100%, so quote-only ticks would add
volume and no information - the user, 2026-11-13: "we don't need 0 trades
ticks I think."

LIMITS, MEASURED 2026-11-13 - the cap is an EVENT COUNT, not a time window:

  * **8,001 bars per symbol per request.** 16 of 28 names landed on exactly
    8001, so it is a hard cap, roughly 20.5 trading days of RTH minutes.
    Asking for a longer window does NOT reach further - it returns the newest
    8,000 again. Paging would need a raw FEED_SUBSCRIPTION with `toTime`,
    the same trick tns_backfill.py uses with `fromTime`.
  * **IT DOES NOT BIND US.** TimeAndSale history reaches only ~4 days
    ([[tick-data-is-free]]), so 20 trading days of minute bars already exceeds
    anything the option tape can cover. Revisit only if TnS depth changes.
  * **EXTENDED-HOURS BARS ARE INCLUDED** despite passing
    extended_trading_hours=False: 8,412 bars at 08:00 ET and 28 at 17:00.
    The library inverts that flag when building the symbol suffix. Filter to
    09:30-16:00 ET at JOIN time if a study needs RTH only; the raw file keeps
    everything.

Coverage check on the sessions the option tape covers: 0 of 112
(name, session) cells under 100 bars, median 372 bars against 390 RTH minutes.

Run it DAILY: the 8,000-bar cap means the oldest minutes roll off continuously.

Resumable: one row per (symbol, minute), appended, never rewritten.

Usage: python3.12 tns_under.py [days_back]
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
OUT = H / "FRESHNOV_eqbar_1min.csv"
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
CHUNK, BUDGET, TIMEOUT, QUIET = 8, 110.0, 6.0, 3
COLS = ["sym", "minute_utc", "open", "high", "low", "close", "volume",
        "vwap", "count"]

async def main():
    # FRESHNOV, 2026-11-16. Symbols come from the BLIND draw, not from the
    # forward tape. SPOT AT THE TIME is required for the OTM clause - the user,
    # on seeing moneyness computed off the pre-anchor close: "NO. OTM in the
    # moment of trade." That is the SIXTH time this has been raised
    # ([[feedback-spot-at-the-time]]); the pre-anchor close is legitimate only
    # for choosing which strikes to COLLECT, never for a clause.
    import json
    _b = json.loads((H/"FRESHNOV_blind.json").read_text())
    unders = sorted({c["sym"] for c in _b["cases"]})
    have = set()
    if OUT.exists():
        for r in csv.DictReader(OUT.open()): have.add((r["sym"], r["minute_utc"]))
    print("  %d underlyings, %d (sym,minute) rows on file, asking %.0f days back"
          % (len(unders), len(have), DAYS), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    sess = await fdj.get_session()
    start = datetime.now(timezone.utc) - timedelta(days=DAYS)
    reach = {}
    total = 0
    def num(x):
        try: return "" if x is None else float(x)
        except Exception: return ""
    for i in range(0, len(unders), CHUNK):
        chunk = unders[i:i+CHUNK]
        got = defaultdict(dict)
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle(chunk, "1m", start_time=start)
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
                    if k not in chunk: continue
                    anyrow = True
                    m = datetime.fromtimestamp(cd.time/1000, tz=timezone.utc)
                    got[k][m.isoformat()] = cd
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        n = 0
        for sym, ser in got.items():
            ms = sorted(ser)
            if ms: reach[sym] = (ms[0][:16], ms[-1][:16], len(ms))
            for m in ms:
                if (sym, m) in have: continue
                cd = ser[m]
                w.writerow([sym, m, num(cd.open), num(cd.high), num(cd.low),
                            num(cd.close), num(cd.volume),
                            num(getattr(cd, "vwap", None)),
                            num(getattr(cd, "count", None))])
                have.add((sym, m)); n += 1; total += 1
        fh.flush()
        print("    %d/%d names  +%d rows  (total %d)"
              % (min(i+CHUNK, len(unders)), len(unders), n, total), flush=True)
    fh.close()
    print("\n  ACTUAL 1-MINUTE REACH PER NAME")
    for s in sorted(reach):
        a, b, c = reach[s]
        days = (datetime.now(timezone.utc) - datetime.fromisoformat(a+":00+00:00")).days
        print("    %-6s %s .. %s  %6d bars  reach %d days" % (s, a, b, c, days))
    print("  TNS UNDERLYING DONE -> %s  (%d new rows)" % (OUT.name, total), flush=True)

asyncio.run(main())
