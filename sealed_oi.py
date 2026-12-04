"""Daily OI for the SEALED-case contracts. Thin names first.

WHY. The detector's clauses are ALL open-interest based - dormancy, the build,
"it stuck", the conversion ceiling - yet dOI is present on only 44.1% of the
thin slice. The playground recorded a contract-day only when one of OUR
captured orders traded it, median 4 sessions per contract; DX_optcandle_perday_play.json fixed
that for 749 contracts and reached a median of 17.

NO DEADLINE, UNLIKE THE QUOTES. DAILY option candles serve EXPIRED contracts
for years ([[daily-option-candles-reach-back]]), so this can be run any time -
which is exactly why it keeps being postponed. The quotes expire 2026-11-20;
this does not. Run it anyway, because without OI the quotes are useless: a
bought call that CLOSED someone's position is not a new bet.

THIN FIRST, at the user's instruction. The thin band (vol20 < 2,000) is where
FROZEN_thinband lives and where every clause will be scored first.

Usage: python3.12 sealed_oi.py [days_back]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, statistics as st, sys, time
from collections import defaultdict, Counter
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "DX_optcandle_perday_oct26.csv"
BACK = int(sys.argv[1]) if len(sys.argv) > 1 else 75
CHUNK, BUDGET, TIMEOUT, QUIET = 60, 75.0, 5.0, 3
COLS = ["contract","under","expiry","side","strike","date","volume",
        "open_interest","close","vwap","count","imp_volatility","thin"]

def dxsym(sym, expiry, strike, side):
    """.HRI261120C140 / .LUNR261120C12.5 - whole strikes carry no decimal."""
    e = expiry.replace("-", "")[2:]
    k = float(strike)
    ks = str(int(k)) if abs(k - int(k)) < 1e-9 else ("%g" % k)
    return ".%s%s%s%s" % (sym, e, side, ks)

async def main():
    V = defaultdict(list)
    for r in csv.DictReader((H/"scan_log.csv").open()):
        try: V[r["sym"]].append(float(r["vol20"]))
        except Exception: pass
    vol = {s: st.median(v) for s, v in V.items()}
    rows = list(csv.DictReader((H/"IB_nbbo_worklist_oct26.csv").open()))
    cnt = Counter((r["sym"], r["anchor"]) for r in rows)
    meta = {}
    for r in rows:
        v = vol.get(r["sym"])
        thin = (v is not None and v < 2000) or (v is None and cnt[(r["sym"], r["anchor"])] <= 200)
        c = dxsym(r["sym"], r["expiry"], r["strike"], r["side"])
        if c not in meta:
            meta[c] = (r["sym"], r["expiry"], r["side"], r["strike"], 1 if thin else 0)
    have = set()
    if OUT.exists():
        for r in csv.DictReader(OUT.open()): have.add((r["contract"], r["date"]))
    # THIN FIRST
    syms = sorted(meta, key=lambda c: (-meta[c][4], c))
    nthin = sum(1 for c in syms if meta[c][4])
    print("  %d contracts (%d THIN first), %d rows on file" % (len(syms), nthin, len(have)), flush=True)
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    sess = await fdj.get_session()
    start = datetime.now(timezone.utc) - timedelta(days=BACK)
    total = 0
    def num(x):
        try: return "" if x is None else float(x)
        except Exception: return ""
    for i in range(0, len(syms), CHUNK):
        chunk = syms[i:i+CHUNK]
        got = {}
        try:
            async with DXLinkStreamer(sess) as stt:
                await stt.subscribe_candle(chunk, "1d", start_time=start)
                it = stt.listen(Candle).__aiter__()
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
                    if k not in meta: continue
                    anyrow = True
                    d = datetime.fromtimestamp(cd.time/1000, tz=timezone.utc).date()
                    # DROP TODAY. Added 2026-11-14 - tns_oi.py has always had this
                    # guard and sealed_oi.py did not, so a run during the session
                    # froze a LIVE candle (partial volume, stale OI) that the
                    # append-only write then never corrected.
                    if d >= datetime.now(timezone.utc).date(): continue
                    got[(k, d.isoformat())] = cd
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:70], flush=True)
        n = 0
        for (k, d), cd in sorted(got.items()):
            if (k, d) in have: continue
            u, e, sd, stk, th = meta[k]
            oi = cd.open_interest
            # <=0 is MISSING, written EMPTY, never 0
            oiv = float(oi) if oi is not None and float(oi) > 0 else ""
            w.writerow([k, u, e, sd, stk, d, float(cd.volume), oiv, float(cd.close),
                        num(getattr(cd,"vwap",None)), num(getattr(cd,"count",None)),
                        num(getattr(cd,"imp_volatility",None)), th])
            have.add((k, d)); n += 1; total += 1
        fh.flush()
        print("    %d/%d contracts  +%d rows (total %d)"
              % (min(i+CHUNK, len(syms)), len(syms), n, total), flush=True)
    fh.close()
    print("  SEALED OI DONE -> %s  (%d rows)" % (OUT.name, total), flush=True)

asyncio.run(main())
