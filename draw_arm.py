"""DRAW AN ARM. Saved as a file on purpose.

The original HOLDOUT/BATCH1 draw was run inline via `python3.12 -c`, so the
screens were unrecoverable and had to be dug out of the session transcript on
2026-11-08. Every draw goes in this file from now on.

CHANGES vs the original draw, both decided 2026-11-08:
  1. DORMANCY SCREEN REMOVED (user: "ok. remove it then").
     Original: reject if any session in the prior 17 moved >=5%, or any in the
     prior 60 moved >=8%. It cut 1,332 candidates to 129 - a 90% cut - and it
     is a low-IV gate in disguise (quiet stock -> low realised vol -> cheap
     options). The payoff case for it is real and measured (low-IV tercile
     19.02x vs 2.20x, +16.82x [+5.02,+33.90]) but as a gate on the whole pool
     it was NET NEGATIVE: recall 55%->6% while FPR only 23.6%->8.9%, so the
     break-even universe got WORSE, 1 in 18 -> 1 in 28.
     COST OF REMOVAL: the MRVL false-positive mode returns - a position that
     passes every filter where the catalyst was already public.
  2. ONE-PER-COMPANY TIE-BREAK FIXED: keep the LARGEST |gap| per company, not
     the first encountered in file order.

Screens kept: optionable (real strike grid), not an ETF, spot >= $20,
|gap| >= threshold, anchor inside the date window, earliest needed session
inside the IB option-tick wall, one case per company, and nothing already
allocated to another set.

Usage: python3.12 draw_arm.py [min_gap] [direction up|down|both] [n]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys
from datetime import date, timedelta
H = pathlib.Path(SPOOR_HOME)
MINGAP = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
DIRN   = sys.argv[2] if len(sys.argv) > 2 else "up"
WANT   = int(sys.argv[3]) if len(sys.argv) > 3 else 48
TODAY  = date.today(); WALL = 34          # IB option-tick retention, conservative

ev   = json.loads((H/"broad_gaps.json").read_text())
px   = json.loads((H/"broad_daily.json").read_text())
conv = json.loads((H/"data/strike_conv.json").read_text())
ETF=set('SPY QQQ IWM SMH SOXX SOXL XLK XBI ARKK TQQQ SQQQ SLV GLD GDX GDXJ USO TLT EEM FXI KWEB TAN URA IBIT SOXQ QTEC SPXL UPRO SVXY FBTC GBTC REMX COPX EWY ARTY PSI GGLL EMBJ CHPY XLE XLF XLV XLU XLP XLY XLI XLB XLC XLRE DIA MDY'.split())
def grid(s):
    c = conv.get(s)
    if c is None: return False
    v = c.get("step") if isinstance(c, dict) else c
    try: return float(v) > 0
    except Exception: return False

# every case already spoken for, by (sym,anchor) AND by company
TEST15={('SMG','2026-10-15'),('HAS','2026-10-20'),('HXL','2026-10-22'),('KEYS','2026-10-22'),
('PNR','2026-10-27'),('FFIV','2026-10-28'),('ZWS','2026-10-28'),('LH','2026-10-28'),
('TXT','2026-10-29'),('APG','2026-10-29'),('FDXF','2026-10-30'),('REGN','2026-10-30'),
('GPN','2026-10-30'),('BTSG','2026-10-30'),('RMD','2026-10-30')}
used, usedsym = set(TEST15), {s for s,_ in TEST15}
for f in ("TEST328_sealed.json","TEST52_sealed.json","HOLDOUT_sealed.json",
          "BATCH1_sealed.json","BATCH2_sealed.json","RESERVE44_sealed.json"):
    try:
        for c in json.load(open(H/f)):
            used.add((c["sym"],c["anchor"])); usedsym.add(c["sym"])
    except Exception: pass

att = dict(raw=0, gapdir=0, etfgrid=0, spot=0, hist=0, wall=0, free=0)
cand = []
for x in ev:
    s,a,g,p0 = x["sym"],x["anchor"],x["gap"],x["px"]
    att["raw"] += 1
    if DIRN=="up"   and g <  MINGAP: continue
    if DIRN=="down" and g > -MINGAP: continue
    if DIRN=="both" and abs(g) < MINGAP: continue
    att["gapdir"] += 1
    if s in ETF or not grid(s): continue
    att["etfgrid"] += 1
    if p0 < 20: continue
    att["spot"] += 1
    p = px.get(s) or {}; ds = sorted(q for q in p if p.get(q))
    if a not in ds: continue
    i = ds.index(a)
    if i < 7: continue
    att["hist"] += 1
    # NO DORMANCY SCREEN HERE - removed 2026-11-08, see module docstring
    s6 = ds[max(i-6,0)]
    if WALL - (TODAY - date.fromisoformat(s6)).days < 2: continue
    att["wall"] += 1
    if (s,a) in used or s in usedsym: continue
    att["free"] += 1
    cand.append(dict(sym=s, anchor=a, gap=g, spot=p0,
                     spans=[ds[j] for j in range(max(i-6,0), i)]))

print("  ATTRITION  (min_gap %.0f%%, direction %s)" % (MINGAP, DIRN))
for k,lbl in (("raw","all gap records"),("gapdir","gap + direction"),
              ("etfgrid","optionable, not ETF"),("spot","spot >= $20"),
              ("hist","enough price history"),("wall","inside IB tick wall"),
              ("free","not already allocated")):
    print("    %-24s %6d" % (lbl, att[k]))

best = {}
for c in cand:
    if c["sym"] not in best or abs(c["gap"]) > abs(best[c["sym"]]["gap"]):
        best[c["sym"]] = c          # FIXED tie-break: largest gap wins
pool = sorted(best.values(), key=lambda c: -abs(c["gap"]))
print("\n  %d rows -> %d distinct companies available" % (len(cand), len(pool)))
if not pool: raise SystemExit("  nothing available")
print("  gap range %+.1f%% .. %+.1f%%" % (pool[-1]["gap"], pool[0]["gap"]))
dates = sorted({c["anchor"] for c in pool})
print("  anchors %s .. %s over %d dates" % (dates[0], dates[-1], len(dates)))
print("  earliest session any of them needs: %s" % min(c["spans"][0] for c in pool))
print("\n  TOP %d BY SIZE" % min(WANT,len(pool)))
print("    %-7s%-12s%9s%10s   %s" % ("sym","anchor","gap","spot","earliest"))
for c in pool[:min(WANT,len(pool))]:
    print("    %-7s%-12s%+8.1f%%%10.2f   %s" % (c["sym"],c["anchor"],c["gap"],c["spot"],c["spans"][0]))
json.dump(pool, open(H/"ARM_pool.json","w"), indent=1)
print("\n  wrote ARM_pool.json (%d companies) - NOT a sealed set, nothing collected yet" % len(pool))
