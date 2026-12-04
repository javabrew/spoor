"""Pull ORDER-LEVEL ticks for the fresh November playground, from IB.

RACE AGAINST THE CONTRACT, not the vendor. IB serves ticks for ~6 weeks but a
contract dies about a week past expiry and then resolves to nothing. These cases
read the 2026-11-20 monthly, so the deadline is FRIDAY.

GRID IS WIDER THAN THE SPEC READS, deliberately. A threshold sitting at the edge
of the collected grid measures the GRID, not the market - so the band is
-10%..+20% around the pre-anchor close on BOTH sides, where the frozen spec only
reads roughly -2.5%..+7.5% (reach -0.25..+0.75 implied moves). Puts are pulled
because the DOWN arm and the conflict veto need them and neither can be
backfilled later.

BLIND. Reads FRESHNOV_blind.json, which carries no gap. Nothing here sees an
outcome.

Usage: python3.12 fresh_nov_pull.py [n_cases] [out.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio as aio, csv, json, pathlib, signal, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo

H  = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
NC  = int(sys.argv[1]) if len(sys.argv) > 1 else 10
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "FRESHNOV_ticks.csv")
EXP = "20261120"
BAND_LO, BAND_HI = -0.10, 0.20     # of the pre-anchor close
# SCOPED 2026-11-16 after measuring IB at 5-7 s/REQUEST (pacing, not code).
# The full grid was 14 strikes x 2 sides x 8 sessions = 224 requests/case = ~19
# min, so 212 cases would be 66 hours against a Friday deadline. 8 strikes and 5
# sessions is ~80 requests/case and fits.
# SESSIONS WERE CUT, NOT STRIKES-TO-THE-BONE, because DORMANCY IS COMPUTED FROM
# DAILY OI, not from ticks. The tick window only has to be long enough to
# identify the ORDER; the 5-prior-session dormancy test reads the daily candle
# file and is unaffected by this cut.
SESS = 5                           # last N pre-anchor sessions
MAXK = 8                           # strikes per side, nearest the money first
NTICK = 1000

from ib_insync import IB, Option, Stock

blind = json.loads((H / "FRESHNOV_blind.json").read_text())
cases = blind["cases"][:NC]
print("  %d cases, expiry %s, band %+.0f%%..%+.0f%%, <=%d strikes/side"
      % (len(cases), EXP, 100 * BAND_LO, 100 * BAND_HI, MAXK), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=921, timeout=20, readonly=True)
COLS = ["sym","anchor","date","expiry","strike","side","ts","price","size",
        "exch","cond","spot_prev"]
new = not OUT.exists()
fh  = OUT.open("a", newline=""); w = csv.writer(fh)
if new: w.writerow(COLS)
# RESUME. A 20+ hour pull will be interrupted - by a disconnect, a TWS nightly
# reset, or a laptop lid. Without this, a restart re-pulls everything and never
# finishes. One line per COMPLETED contract, written as it completes, so the
# unit of work lost to a crash is one contract and not one case.
DONE = H / "FRESHNOV_done.txt"
done = set()
if DONE.exists():
    done = {l.strip() for l in DONE.open() if l.strip()}
    print("  resuming: %d contracts already pulled" % len(done), flush=True)
dfh = DONE.open("a")

t0 = time.time(); nreq = 0; nrow = 0
for ci, c in enumerate(cases, 1):
    sym, spot = c["sym"], float(c["spot_prev"])
    tc = time.time()
    try:
        s = Stock(sym, "SMART", "USD"); ib.qualifyContracts(s)
        prm = ib.reqSecDefOptParams(s.symbol, "", s.secType, s.conId)
        ks = sorted({float(k) for p in prm if EXP in p.expirations for k in p.strikes})
    except Exception as e:
        print("  %-6s chain EXC %s" % (sym, type(e).__name__), flush=True); continue
    lo, hi = spot * (1 + BAND_LO), spot * (1 + BAND_HI)
    inband = [k for k in ks if lo <= k <= hi]
    inband.sort(key=lambda k: abs(k - spot))
    inband = sorted(inband[:MAXK])
    if not inband:
        print("  %-6s no strikes in band (chain has %d for %s)" % (sym, len(ks), EXP), flush=True)
        continue
    got = 0
    for side in ("C", "P"):
        for K in inband:
            key = "%s|%s|%s|%s" % (sym, c["anchor"], K, side)
            if key in done: continue
            o = Option(sym, EXP, K, side, "SMART", currency="USD")
            try:
                if not ib.qualifyContracts(o): continue
            except Exception: continue
            for d in c["spans"][-SESS:]:
                end = d.replace("-", "") + "-21:00:00"
                try:
                    tk = ib.run(aio.wait_for(ib.reqHistoricalTicksAsync(
                        o, "", end, NTICK, "TRADES", useRth=True), timeout=20))
                except Exception:
                    nreq += 1; continue
                nreq += 1
                for t in (tk or []):
                    ts = t.time.astimezone(ET).isoformat()
                    if ts[:10] != d: continue        # the request returns the LAST n BEFORE end
                    w.writerow([sym, c["anchor"], d, EXP, K, side, ts,
                                t.price, t.size, getattr(t, "exchange", ""),
                                getattr(t, "specialConditions", ""), spot])
                    got += 1; nrow += 1
            dfh.write(key + "\n"); dfh.flush(); fh.flush()
    dt = time.time() - tc
    print("  %2d/%d %-6s spot %7.2f  %2d strikes x2 x%d sess  %5d ticks  %5.1fs  (%.2fs/req)"
          % (ci, len(cases), sym, spot, len(inband), len(c["spans"]), got, dt,
             dt / max(len(inband) * 2 * len(c["spans"]), 1)), flush=True)

el = time.time() - t0
print("\n  %d cases, %d requests, %d tick rows, %.1f min  (%.2f s/request)"
      % (len(cases), nreq, nrow, el / 60, el / max(nreq, 1)))
print("  -> %s" % OUT.name)
print("  EXTRAPOLATION to the full 212-case pool: %.1f hours"
      % (el / max(len(cases), 1) * 212 / 3600))
ib.disconnect()
