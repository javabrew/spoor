"""Daily OPEN INTEREST for every contract in the TimeAndSale tape.

WHY A SEPARATE FILE. dxFeed `TimeAndSale` carries codes, aggressor, spread_leg
and NBBO at 100% but has NO open_interest field - OI is an end-of-day published
figure and only exists on the daily `Candle`. So the tape alone cannot say
whether a print OPENED or CLOSED a position, which is the difference between a
naked buy and a close-out.

THE LAG. OI is published after the close and lags one session:
`OI(d+1) - OI(d)` is the build created by session d's trading
([[oi-lag-and-missing-data]]). This file stores the raw series; dOI is computed
downstream so the lag convention lives in one place.

MISSING, NOT ZERO. `open_interest <= 0` is written EMPTY. Taken literally it
invents huge builds and drops - 22% of rows in an earlier corpus
([[oi-zeros-are-missing]]).

Resumable: one row per (contract, date), appended, never rewritten. Re-running
tops up new contracts and extends existing ones.

ONE EVENT LOOP. An earlier version called asyncio.run() PER CHUNK, which closes
the loop each time while the tastytrade session's connection stays bound to the
first one. It worked for ~9 chunks then raised "Event loop is closed" and
silently returned zero rows for every chunk after - 300 of 615 contracts came
back empty and looked like missing data. Everything now runs inside one loop.

Usage: python3.12 tick_oi.py TAPE.csv OUT.csv [back_days]   (generalised from fresh_nov_oi.py 2026-11-17 for b1/t2)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
SRC = H / sys.argv[1]   # tick tape: sym,expiry(YYYYMMDD),side,strike
OUT = H / sys.argv[2]
BACK = int(sys.argv[3]) if len(sys.argv) > 3 else 60
CHUNK, BUDGET, TIMEOUT, QUIET = 60, 70.0, 5.0, 3
COLS = ["contract", "under", "expiry", "side", "strike", "date",
        "volume", "open_interest", "close", "vwap", "count", "imp_volatility",
        "bid_volume", "ask_volume"]
# bid_volume / ask_volume ADDED 2026-11-15. The user: "but dxFeed does have a
# direction and aggressor, right?" It does, and the DAILY candle carries the
# STATED aggressor-signed split - on the one feed that reaches back years.
# We had been dropping both fields, so clause c could only sign 48 of 257
# qualifying orders: 137 were never quoted and 72 printed INSIDE the spread,
# where position-in-spread is a measured direction NULL. Dormancy makes a daily
# aggregate nearly order-level - our orders are median 58% of the contract-day
# and >=70% on 31 of 83 days. See Amendment 29p of FROZEN_dormant_long.md.

async def main():
    # FRESHNOV, 2026-11-16. The IB tape has no dxFeed event_symbol, so it is
    # BUILT: "." + under + YYMMDD + side + strike with trailing zeros stripped,
    # the format tns_oi.csv already stores (e.g. .BBWI261113C21).
    # WHY THIS PULL IS THE BLOCKING DEPENDENCY. The user: "into DORMANT is k[ey]".
    # Dormancy and the `volume >= 2x PRIOR-session OI` test both need daily OI,
    # which is not in a tick file. The DAILY CANDLE also carries the STATED
    # aggressor split (bid_volume / ask_volume, ~63% populated on the October
    # pull) - and because dormancy makes the contract-day nearly equal to the
    # single order, that split signs the order WITHOUT a per-trade IB request.
    # That is what makes "CALLS BOUGHT" recoverable at all.
    meta = {}
    with SRC.open() as fh:
        for r in csv.DictReader(fh):
            k = float(r["strike"])
            ks = ("%f" % k).rstrip("0").rstrip(".")
            sym = ".%s%s%s%s" % (r["sym"], r["expiry"][2:], r["side"], ks)
            meta.setdefault(sym, (r["sym"], r["expiry"], r["side"], r["strike"]))
    have = set()
    if OUT.exists():
        with OUT.open() as fh:
            for r in csv.DictReader(fh): have.add((r["contract"], r["date"]))
    print("  %d contracts in the tape, %d (contract,date) rows already stored"
          % (len(meta), len(have)), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    sess = await fdj.get_session()
    syms = sorted(meta)
    start = datetime.now(timezone.utc) - timedelta(days=BACK)
    total = 0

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
                    d = datetime.fromtimestamp(cd.time/1000, tz=timezone.utc).date()
                    # drop TODAY: the candle is still live and its OI is stale
                    if d >= datetime.now(timezone.utc).date(): continue
                    got[(k, d.isoformat())] = cd
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        return got

    for i in range(0, len(syms), CHUNK):
        chunk = [s for s in syms[i:i+CHUNK]]
        got = await pull(chunk)
        n = 0
        for (k, d), cd in sorted(got.items()):
            if (k, d) in have: continue
            u, e, sd, st_ = meta[k]
            oi = cd.open_interest
            # <=0 is MISSING, written EMPTY, never 0
            oiv = float(oi) if oi is not None and float(oi) > 0 else ""
            def num(x):
                try: return "" if x is None else float(x)
                except Exception: return ""
            w.writerow([k, u, e, sd, st_, d, float(cd.volume), oiv, float(cd.close),
                        num(getattr(cd, "vwap", None)), num(getattr(cd, "count", None)),
                        num(getattr(cd, "imp_volatility", None)),
                        num(getattr(cd, "bid_volume", None)),
                        num(getattr(cd, "ask_volume", None))])
            have.add((k, d)); n += 1; total += 1
        fh.flush()
        print("    %d/%d contracts  +%d rows  (total %d)"
              % (min(i+CHUNK, len(syms)), len(syms), n, total), flush=True)
    fh.close()
    print("  TNS OI DONE -> %s  (%d new rows)" % (OUT.name, total), flush=True)

asyncio.run(main())
