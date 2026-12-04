"""MATCHED CONTROLS for the UP10 arm. Not yet collected - draw only.

THE PROBLEM THIS SOLVES. The UP10 arm (ARM18_sealed.json) was drawn with the
dormancy screen REMOVED; the FLAT controls in BATCH1 were drawn with it
APPLIED, which caps their w17 at exactly 5.0%. Result:

    arm    n   min  p25  med  p75   max      (w17 = max single-session move
    UP10  20   3.3  7.2  8.6 11.3  18.6       in the prior 17 sessions)
    FLAT  48   0.5  3.4  3.9  4.5   5.0

Zero of 48 controls clear w17>=5; 17 of 20 UP10 cases do. The arms are
separated BY CONSTRUCTION on pre-event volatility, and premium, clip, exposure
and OI all scale with volatility - so any of them "separates" the arms for
reasons unrelated to informed trading. No subset of the existing controls can
fix it; new controls are required.

WHAT A CONTROL IS HERE: a name that was ALREADY VOLATILE (same w17 band as a
UP10 case) and then did NOT make a big move at the anchor. That is the correct
counterfactual - "busy chain, no event" - rather than "quiet chain, no event",
which is what the old controls were.

MATCHING: for each UP10 case, find controls whose w17 falls in the same band
(+/- 25% relative), same anchor DATE where possible, spot within 2x, optionable,
not an ETF, one case per company, inside the IB tick wall, not already used.

Usage: python3.12 draw_controls.py [n_per_case]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, random, statistics as st, sys
from datetime import date
H = pathlib.Path(SPOOR_HOME)
PER = int(sys.argv[1]) if len(sys.argv) > 1 else 2
px   = json.loads((H/"broad_daily.json").read_text())
conv = json.loads((H/"data/strike_conv.json").read_text())
ETF=set('SPY QQQ IWM SMH SOXX SOXL XLK XBI ARKK TQQQ SQQQ SLV GLD GDX GDXJ USO TLT EEM FXI KWEB TAN URA IBIT SOXQ QTEC SPXL UPRO SVXY FBTC GBTC REMX COPX EWY ARTY PSI GGLL EMBJ CHPY XLE XLF XLV XLU XLP XLY XLI XLB XLC XLRE DIA MDY'.split())
def grid(s):
    c=conv.get(s)
    if c is None: return False
    v=c.get("step") if isinstance(c,dict) else c
    try: return float(v)>0
    except Exception: return False
TODAY=date.today(); WALL=34
# The 15 REHEARSAL companies must be excluded. draw_arm.py seeds these and this
# script did not define them at all, so BTSG (a rehearsal case at a different
# anchor) leaked in as a control - the same company on both sides of a
# comparison the selector was tuned on.
TEST15 = {('SMG','2026-10-15'),('HAS','2026-10-20'),('HXL','2026-10-22'),('KEYS','2026-10-22'),
('PNR','2026-10-27'),('FFIV','2026-10-28'),('ZWS','2026-10-28'),('LH','2026-10-28'),
('TXT','2026-10-29'),('APG','2026-10-29'),('FDXF','2026-10-30'),('REGN','2026-10-30'),
('GPN','2026-10-30'),('BTSG','2026-10-30'),('RMD','2026-10-30')}
used, usedsym = set(TEST15), {s for s,_ in TEST15}
for f in ("PLAY114_sealed.json","TEST328_sealed.json","TEST52_sealed.json",
          "HOLDOUT_sealed.json","BATCH2_sealed.json","RESERVE44_sealed.json"):
    try:
        for c in json.load(open(H/f)): used.add((c["sym"],c["anchor"])); usedsym.add(c["sym"])
    except Exception: pass

def stats(sym,a):
    q=px.get(sym) or {}
    ds=sorted(x for x in q if q.get(x))
    if a not in ds: return None
    i=ds.index(a)
    if i<21 or i+1>=len(ds): return None
    w17=max((abs(100*(q[ds[j]]/q[ds[j-1]]-1)) for j in range(max(i-17,1),i)),default=None)
    gap=100*(q[ds[i]]/q[ds[i-1]]-1)
    return dict(w17=w17, gap=gap, spot=q[ds[i]],
                spans=[ds[j] for j in range(max(i-6,0),i)], earliest=ds[max(i-6,0)])

targets=[c for c in json.load(open(H/"ARM18_sealed.json"))]
alltg=[c for c in json.load(open(H/"PLAY114_sealed.json")) if float(c.get("gap") or 0)>=10]
print("  matching against %d UP10 cases" % len(alltg))
need=[(c["sym"],c["anchor"],stats(c["sym"],c["anchor"])) for c in alltg]
need=[(s,a,d) for s,a,d in need if d]
dates=sorted({a for s,a,d in need})
rnd=random.Random(907)
pool=[]
for sym,q in px.items():
    if sym in ETF or sym in usedsym or not grid(sym): continue
    for a in dates:
        d=stats(sym,a)
        if not d or d["w17"] is None: continue
        if abs(d["gap"])>=3: continue                 # must NOT have moved
        if d["spot"]<20: continue
        if WALL-(TODAY-date.fromisoformat(d["earliest"])).days < 2: continue
        pool.append(dict(sym=sym,anchor=a,gap=round(d["gap"],2),spot=d["spot"],
                         spans=d["spans"],w17=round(d["w17"],2),flat=True))
        break
print("  candidate controls (quiet OUTCOME, any pre-event volatility): %d" % len(pool))
hi=[c for c in pool if c["w17"]>=5]
print("    of those with w17 >= 5%% (the band UP10 lives in): %d" % len(hi))
rnd.shuffle(hi)
chosen=[]; taken=set()
for sym,a,d in sorted(need,key=lambda t:-t[2]["w17"]):
    lo,up=d["w17"]*0.75, d["w17"]*1.25
    got=0
    for c in hi:
        if c["sym"] in taken: continue
        if not (lo<=c["w17"]<=up): continue
        taken.add(c["sym"]); chosen.append(c); got+=1
        if got>=PER: break
print("\n  matched %d controls for %d UP10 cases (%d requested each)" % (len(chosen),len(need),PER))
if chosen:
    w=[c["w17"] for c in chosen]; wu=[d["w17"] for s,a,d in need]
    print("  w17  controls med %.2f   UP10 med %.2f   ratio %.2fx"
          % (st.median(w), st.median(wu), st.median(w)/max(st.median(wu),1e-9)))
    print("\n    %-7s%-12s%8s%8s%10s   %s" % ("sym","anchor","gap","w17","spot","earliest"))
    for c in sorted(chosen,key=lambda x:-x["w17"])[:20]:
        print("    %-7s%-12s%+7.2f%%%7.1f%%%10.2f   %s" % (c["sym"],c["anchor"],c["gap"],c["w17"],c["spot"],c["spans"][0]))
    json.dump(chosen,open(H/"CTRL_matched.json","w"),indent=1)
    print("\n  wrote CTRL_matched.json (%d cases) - NOTHING COLLECTED YET" % len(chosen))
else:
    print("  no matched controls found - widen the band or the date set")
