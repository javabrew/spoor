"""TOP UP the FRESHNOV pull: the 3 MISSING PRE-ANCHOR sessions + the ANCHOR + 2 AFTER.

WHY THIS IS NEEDED, and it is my scoping error from 2026-11-16. The first pull
took spans[-5:] - five pre-anchor sessions - because I cut 8 to 5 to beat the
Friday expiry, reasoning "the tick window only has to be long enough to identify
the ORDER". TRUE for dormancy, which reads OI. FALSE for the blatant run, where
the tick window must SPAN THE RUN: a dead baseline plus three growing sessions
needs four, so with five collected the run has nowhere to sit. Measured: ONE
fire across all 18 grid cells.

AND THE REACTION WAS NEVER COLLECTED. spans ends the session before the anchor,
so the only available label is the STOCK GAP - not whether the call position
actually paid. The user, on roll_watch's POST=2: "collect also 1 - 2 days past
earnings, then exclude". The anchor session and the one after carry the
REACTION, which is what makes the pre-anchor flow interpretable
([[spoor-labels-redesigned]] - the label should be MADE MONEY from real closes).

BOTH HALVES SIT ON THE SAME 2026-11-20 CONTRACTS AND DIE FRIDAY.

SAME STRIKE GRID. Contracts come from FRESHNOV_done.txt, so this adds DATES to
contracts already pulled and changes no selection.

SEPARATE RESUME FILE, keyed WITH the date. FRESHNOV_done.txt is keyed
sym|anchor|strike|side and would mark every contract done.

POST-ANCHOR ROWS ARE LABEL-ONLY ([[feedback-post-event-is-label-only]],
[[feedback-drop-anchor-day-rows]]). They carry the date, so any pre-anchor
measurement must filter date < anchor. Collecting them does not contaminate
anything; USING them in a feature would.

Usage: python3.12 fresh_nov_topup.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio as aio, csv, json, pathlib, time
from datetime import datetime
from zoneinfo import ZoneInfo
from ib_insync import IB, Option

H  = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
EXP, NTICK = "20261120", 1000
OUT  = H/"FRESHNOV_ticks.csv"
DONE = H/"FRESHNOV_topup_done.txt"

daily = json.loads((H/"broad_daily.json").read_text())
blind = json.loads((H/"FRESHNOV_blind.json").read_text())
CASE  = {c["sym"]: c for c in blind["cases"]}

# contracts already pulled, grouped by case - SAME GRID
grid = {}
for ln in open(H/"FRESHNOV_done.txt"):
    p = ln.strip().split("|")
    if len(p) != 4: continue
    grid.setdefault((p[0], p[1]), set()).add((float(p[2]), p[3]))

def post_sessions(sym, anchor, n=3):
    """the anchor session and the n-1 after it, from the name's own calendar"""
    ds = sorted(d for d in daily.get(sym, {}) if d >= anchor)
    return ds[:n]

jobs = []
for (sym, anchor), ks in sorted(grid.items()):
    c = CASE.get(sym)
    if not c: continue
    dates = list(c["spans"][:-5]) + post_sessions(sym, anchor)
    for K, side in sorted(ks):
        for d in dates:
            jobs.append((sym, anchor, K, side, d))
done = {l.strip() for l in open(DONE) if l.strip()} if DONE.exists() else set()
jobs = [j for j in jobs if "|".join(map(str, j)) not in done]
print("  %d (contract,date) requests queued, %d already done, ~%.1f h at 5.4s"
      % (len(jobs), len(done), len(jobs)*5.4/3600), flush=True)

ib = IB(); ib.connect("127.0.0.1", 7497, clientId=931, timeout=25, readonly=True)
fh = OUT.open("a", newline=""); w = csv.writer(fh)
dfh = DONE.open("a")
t0 = time.time(); n = rows = 0
cur = None; o = None
for sym, anchor, K, side, d in jobs:
    key = "|".join(map(str, (sym, anchor, K, side, d)))
    if (sym, K, side) != cur:
        o = Option(sym, EXP, K, side, "SMART", currency="USD")
        try:
            if not ib.qualifyContracts(o): o = None
        except Exception: o = None
        cur = (sym, K, side)
    n += 1
    if o is not None:
        try:
            tk = ib.run(aio.wait_for(ib.reqHistoricalTicksAsync(
                o, "", d.replace("-","")+"-21:00:00", NTICK, "TRADES", useRth=True), timeout=20))
        except Exception:
            tk = None
        for t in (tk or []):
            ts = t.time.astimezone(ET).isoformat()
            if ts[:10] != d: continue
            w.writerow([sym, anchor, d, EXP, K, side, ts, t.price, t.size,
                        getattr(t,"exchange",""), getattr(t,"specialConditions",""),
                        CASE[sym]["spot_prev"]])
            rows += 1
    dfh.write(key+"\n")
    if n % 100 == 0:
        dfh.flush(); fh.flush()
        el = time.time()-t0
        print("  %d/%d  %d rows  %.0f min  (%.2f s/req, eta %.1f h)"
              % (n, len(jobs), rows, el/60, el/n, (len(jobs)-n)*el/n/3600), flush=True)
dfh.flush(); fh.flush()
print("\n  DONE %d requests, %d tick rows, %.1f h" % (n, rows, (time.time()-t0)/3600))
ib.disconnect()
