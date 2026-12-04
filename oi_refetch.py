"""RE-FETCH daily option candles and OVERWRITE stored rows with settled values.

WHY THIS EXISTS. tns_oi.py and sealed_oi.py are APPEND-ONLY: they skip any
(contract, date) already on file. A row written on the evening of day d therefore
freezes the PROVISIONAL open interest dxFeed held at that moment - open interest is
published overnight, so the evening value may still refer to the previous close.
The row is never corrected.

The consequence, measured 2026-11-14 on 7,428 contract-sessions: imposing a single
differencing convention made 7.7% of sessions violate |dOI| <= volume, which is
arithmetically impossible. Classifying instead by WHICH convention works:

    both conventions OK        69.7%
    only OI(d+1)-OI(d)         23.4%
    only OI(d)-OI(d-1)          6.4%
    NEITHER                     0.5%   <- the only genuinely broken cells

So the data was not corrupt, it was AMBIGUOUS, and the ambiguity is ours. OCC
confirmed the LEVELS independently (occ_check.py).

WHAT THIS DOES. Re-reads every contract's full daily history and writes a new file
preferring the FRESH value, with a `fetched_utc` column so staleness can never again
be invisible. Settled candles do not move, so a re-fetch of an old session is
idempotent; only the provisional tail changes.

It writes to <name>.refetch.csv and CHANGES NOTHING IN PLACE. Compare, then swap.

Usage:  python3.12 oi_refetch.py tns_oi.csv [days_back]
        python3.12 oi_refetch.py DX_optcandle_perday_oct26.csv 80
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
SRC = H / sys.argv[1]
BACK = int(sys.argv[2]) if len(sys.argv) > 2 else 60
OUT = H / (SRC.stem + ".refetch.csv")
CHUNK, BUDGET, TIMEOUT, QUIET = 60, 70.0, 5.0, 3

def num(x):
    try: return "" if x is None else float(x)
    except Exception: return ""

async def main():
    old = {}
    with SRC.open() as fh:
        rd = csv.DictReader(fh)
        cols = list(rd.fieldnames)
        for r in rd:
            old[(r["contract"], r["date"])] = r
    # bid_volume / ask_volume ADDED 2026-11-15 (Amendment 29p). The source file
    # predates them, so append rather than assume: old rows get "" and re-served
    # rows get the STATED aggressor-signed split.
    for _c in ("bid_volume", "ask_volume"):
        if _c not in cols: cols.append(_c)
    meta = {}
    for (k, d), r in old.items():
        meta[k] = (r["under"], r["expiry"], r["side"], r["strike"], r.get("thin", ""))
    print("  %s: %d rows, %d contracts" % (SRC.name, len(old), len(meta)), flush=True)
    sess = await fdj.get_session()
    syms = sorted(meta)
    start = datetime.now(timezone.utc) - timedelta(days=BACK)
    today = datetime.now(timezone.utc).date()
    fresh = {}

    async def pull(chunk):
        got = {}
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle(chunk, "1d", start_time=start)
                it = st.listen(Candle).__aiter__()
                t0, quiet, anyrow = time.time(), 0, False
                while time.time() - t0 < BUDGET:
                    try:
                        cd = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                    except asyncio.TimeoutError:
                        quiet += 1
                        if anyrow and quiet >= QUIET: break
                        continue
                    except StopAsyncIteration:
                        break
                    quiet = 0
                    if cd.volume is None or cd.close is None: continue
                    k = cd.event_symbol.split("{")[0]
                    if k not in meta: continue
                    anyrow = True
                    d = datetime.fromtimestamp(cd.time / 1000, tz=timezone.utc).date()
                    if d >= today: continue          # live candle, OI not settled
                    got[(k, d.isoformat())] = cd
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        return got

    for i in range(0, len(syms), CHUNK):
        got = await pull(syms[i:i + CHUNK])
        fresh.update(got)
        print("    %d/%d contracts   fresh rows so far %d"
              % (min(i + CHUNK, len(syms)), len(syms), len(fresh)), flush=True)

    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # 2026-12-02: the source ALREADY carries fetched_utc (tns_oi.csv was itself a
    # swapped refetch), and appending a second one gave a duplicated column name.
    extra = [] if "fetched_utc" in cols else ["fetched_utc"]
    newcols = cols + extra
    kept = changed = added = stale = 0
    deltas = []
    with OUT.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(newcols)
        keys = sorted(set(old) | set(fresh))
        for k, d in keys:
            cd = fresh.get((k, d))
            if cd is None:
                r = old[(k, d)]
                w.writerow([r.get(c, "") for c in cols] + ([""] if extra else []))
                stale += 1
                continue
            u, e, sd, st_, thin = meta[k]
            oi = cd.open_interest
            oiv = float(oi) if oi is not None and float(oi) > 0 else ""
            row = {"contract": k, "under": u, "expiry": e, "side": sd, "strike": st_,
                   "date": d, "volume": float(cd.volume), "open_interest": oiv,
                   "close": float(cd.close), "vwap": num(getattr(cd, "vwap", None)),
                   "count": num(getattr(cd, "count", None)),
                   "imp_volatility": num(getattr(cd, "imp_volatility", None)),
                   "bid_volume": num(getattr(cd, "bid_volume", None)),
                   "ask_volume": num(getattr(cd, "ask_volume", None)),
                   "thin": thin}
            o = old.get((k, d))
            if o is None:
                added += 1
            else:
                a, b = (o.get("open_interest") or ""), ("" if oiv == "" else str(oiv))
                try: same = abs(float(a) - float(b)) < 0.5
                except Exception: same = (a == b)
                if same: kept += 1
                else:
                    changed += 1
                    try: deltas.append((float(b) - float(a), k, d, a, b))
                    except Exception: pass
            row["fetched_utc"] = stamp
            w.writerow([row.get(c, "") for c in cols] + ([stamp] if extra else []))
    print()
    print("  -> %s" % OUT.name)
    print("     OI unchanged  %6d" % kept)
    print("     OI CHANGED    %6d   <- rows that were frozen provisional" % changed)
    print("     new rows       %6d" % added)
    print("     not re-served  %6d   (kept from the old file, fetched_utc blank)" % stale)
    if deltas:
        deltas.sort(key=lambda t: -abs(t[0]))
        print("\n     largest corrections:")
        for dl, k, d, a, b in deltas[:12]:
            print("       %-22s %s   %8s -> %-8s  (%+.0f)" % (k, d, a, b, dl))

asyncio.run(main())
