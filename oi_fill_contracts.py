"""DAILY OI CANDLES for an explicit contract list, from dxFeed.

WHY. 42% of qualifying call orders in the scheduled playground set have NO usable
dOI, and 21 cases have none at all. Causes: the symbol was never in the candle pull
(BIIB, DHI, SMCI, WDC, LH...), or the strike was not collected, or the session row
is missing. sealed_oi.py and tns_oi.py build their contract list from a TAPE, so a
contract that never appeared in a tape they read is invisible to them.

This takes the list explicitly, from OIFILL_contracts.txt, which is derived from the
orders that actually need a dOI.

dxFeed daily candles reach back YEARS including expired contracts, so there is no
deadline on this one - unlike the IB option ticks, where the 2026-11-13 expiry is
already unqualifiable.

Appends to the same file sealed_oi.py writes, so downstream joins need no change.

Usage:  python3.12 oi_fill_contracts.py [days_back]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
LIST = H / "OIFILL_contracts.txt"
OUT = H / "DX_optcandle_perday_oct26.csv"
BACK = int(sys.argv[1]) if len(sys.argv) > 1 else 90
CHUNK, BUDGET, TIMEOUT, QUIET = 50, 70.0, 5.0, 3

def main_cols():
    with OUT.open() as fh:
        return next(csv.reader(fh))

async def main():
    want = [l.strip() for l in LIST.open() if l.strip()]
    cols = main_cols()
    have = set()
    for r in csv.DictReader(OUT.open()):
        have.add((r["contract"], r["date"]))
    print("  %d contracts requested, %d (contract,date) rows already on file"
          % (len(want), len(have)), flush=True)
    sess = await fdj.get_session()
    start = datetime.now(timezone.utc) - timedelta(days=BACK)
    today = datetime.now(timezone.utc).date()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    total = 0
    def num(x):
        try: return "" if x is None else float(x)
        except Exception: return ""
    for i in range(0, len(want), CHUNK):
        chunk = want[i:i+CHUNK]
        got = {}
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle(chunk, "1d", start_time=start)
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
                    if cd.volume is None or cd.close is None: continue
                    k = cd.event_symbol.split("{")[0]
                    if k not in chunk: continue
                    anyrow = True
                    d = datetime.fromtimestamp(cd.time/1000, tz=timezone.utc).date()
                    if d >= today: continue          # live candle, OI not settled
                    got[(k, d.isoformat())] = cd
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        n = 0
        for (k, d), cd in sorted(got.items()):
            if (k, d) in have: continue
            # .SYM261120C105 -> SYM, 2026-11-20, C, 105
            body = k[1:]
            j = 0
            while j < len(body) and not body[j].isdigit(): j += 1
            sym = body[:j]; rest = body[j:]
            exp = "20%s-%s-%s" % (rest[0:2], rest[2:4], rest[4:6])
            side = rest[6]; strike = rest[7:]
            oi = cd.open_interest
            oiv = float(oi) if oi is not None and float(oi) > 0 else ""
            row = {"contract": k, "under": sym, "expiry": exp, "side": side,
                   "strike": strike, "date": d, "volume": float(cd.volume),
                   "open_interest": oiv, "close": float(cd.close),
                   "vwap": num(getattr(cd, "vwap", None)),
                   "count": num(getattr(cd, "count", None)),
                   "imp_volatility": num(getattr(cd, "imp_volatility", None)),
                   "thin": "", "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            w.writerow([row.get(c, "") for c in cols])
            have.add((k, d)); n += 1; total += 1
        fh.flush()
        print("    %d/%d contracts  +%d rows  (total %d)"
              % (min(i+CHUNK, len(want)), len(want), n, total), flush=True)
    fh.close()
    print("  -> appended %d rows to %s" % (total, OUT.name))

asyncio.run(main())
