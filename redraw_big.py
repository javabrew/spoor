"""Corrected de-dup: keep the LARGEST gap per company, not the first in file order.

The original HOLDOUT screen populated `seen` on first encounter, so a company
with a 12% gap and an earlier 6% gap kept the 6%. That took >=10% cases from
13 to 4 and is why the 96-case playground has 2 UP10 and 0 DOWN10.

Same screens as the original, one change (marked), plus TODAY moved to Nov 8 so
the IB retention wall is recomputed.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib
from datetime import date
H = pathlib.Path(SPOOR_HOME)
ev   = json.loads((H/"broad_gaps.json").read_text())
px   = json.loads((H/"broad_daily.json").read_text())
conv = json.loads((H/"data/strike_conv.json").read_text())
ETF=set('SPY QQQ IWM SMH SOXX SOXL XLK XBI ARKK TQQQ SQQQ SLV GLD GDX GDXJ USO TLT EEM FXI KWEB TAN URA IBIT SOXQ QTEC SPXL UPRO SVXY FBTC GBTC REMX COPX EWY ARTY PSI GGLL EMBJ CHPY XLE XLF XLV XLU XLP XLY XLI XLB XLC XLRE DIA MDY'.split())
def grid(s):
    c=conv.get(s)
    if c is None: return False
    v=c.get("step") if isinstance(c,dict) else c
    try: return float(v)>0
    except Exception: return False
TEST={('SMG','2026-10-15'),('HAS','2026-10-20'),('HXL','2026-10-22'),('KEYS','2026-10-22'),
('PNR','2026-10-27'),('FFIV','2026-10-28'),('ZWS','2026-10-28'),('LH','2026-10-28'),
('TXT','2026-10-29'),('APG','2026-10-29'),('FDXF','2026-10-30'),('REGN','2026-10-30'),
('GPN','2026-10-30'),('BTSG','2026-10-30'),('RMD','2026-10-30')}
TODAY=date(2026,11,8); WALL=34            # recomputed for today

# everything already spoken for, so a playground addition cannot touch a sealed set
sealed_test=set()
for f in ("TEST328_sealed.json","TEST52_sealed.json"):
    try:
        for c in json.load(open(H/f)): sealed_test.add((c["sym"],c["anchor"]))
    except Exception: pass
print("  cases locked in sealed TEST sets: %d" % len(sealed_test))

cand=[]
for x in ev:
    s,a,g,p0=x["sym"],x["anchor"],x["gap"],x["px"]
    if s in ETF or not grid(s): continue
    if abs(g)<5 or p0<20: continue
    if (s,a) in TEST or (s,a) in sealed_test: continue
    d=date.fromisoformat(a)
    if not (date(2026,10,1)<=d<=date(2026,11,5)): continue
    p=px.get(s) or {}; ds=sorted(q for q in p if p.get(q))
    if a not in ds: continue
    i=ds.index(a)
    if i<7: continue
    w17=max((abs(100*(p[ds[j]]/p[ds[j-1]]-1)) for j in range(max(i-17,1),i)),default=99)
    w60=max((abs(100*(p[ds[j]]/p[ds[j-1]]-1)) for j in range(max(i-60,1),i)),default=99)
    if w17>=5 or w60>=8: continue
    s6=ds[max(i-6,0)]
    if WALL-(TODAY-date.fromisoformat(s6)).days < 2: continue
    cand.append(dict(sym=s,anchor=a,gap=g,spot=p0,
                     spans=[ds[j] for j in range(max(i-6,0),i)]))

# *** THE FIX: largest |gap| per company wins ***
best={}
for c in cand:
    if c["sym"] not in best or abs(c["gap"])>abs(best[c["sym"]]["gap"]):
        best[c["sym"]]=c
pool=sorted(best.values(), key=lambda c:-abs(c["gap"]))
nb=sum(1 for c in pool if abs(c["gap"])>=10)
print("  candidates passing all screens: %d rows -> %d companies" % (len(cand),len(pool)))
print("  of those companies, |gap| >= 10%%: %d   (old rule gave 4)" % nb)
print("    up >=+10%%: %d    down <=-10%%: %d"
      % (sum(1 for c in pool if c["gap"]>=10), sum(1 for c in pool if c["gap"]<=-10)))

# what BATCH1 currently holds
b1=json.load(open(H/"BATCH1_sealed.json"))
gapped=[c for c in b1 if not c.get("flat")]
have={c["sym"]:c for c in gapped}
print("\n  BATCH1 gapped arm: %d cases, |gap| max %.1f%%" % (len(gapped),max(abs(c["gap"]) for c in gapped)))

# A) companies in BATCH1 held by a SMALLER gap than available -> swap
swaps=[]
for sym,c in have.items():
    b=best.get(sym)
    if b and abs(b["gap"])>abs(c["gap"])+0.5:
        swaps.append((c,b))
swaps.sort(key=lambda t:-(abs(t[1]["gap"])-abs(t[0]["gap"])))
print("\n  A) SAME COMPANY, BIGGER GAP AVAILABLE  (%d)" % len(swaps))
if swaps:
    print("     %-7s%-12s%8s   ->  %-12s%8s" % ("sym","have","gap","instead","gap"))
    for c,b in swaps[:15]:
        print("     %-7s%-12s%+7.1f%%   ->  %-12s%+7.1f%%" % (c["sym"],c["anchor"],c["gap"],b["anchor"],b["gap"]))

# B) big gappers from companies NOT in BATCH1 at all -> pure additions
adds=[c for c in pool if abs(c["gap"])>=10 and c["sym"] not in have]
adds.sort(key=lambda c:-abs(c["gap"]))
print("\n  B) BIG GAPPERS, COMPANY NOT IN THE PLAYGROUND  (%d)" % len(adds))
print("     %-7s%-12s%8s%10s   earliest session needed" % ("sym","anchor","gap","spot"))
for c in adds[:25]:
    print("     %-7s%-12s%+7.1f%%%10.2f   %s" % (c["sym"],c["anchor"],c["gap"],c["spot"],c["spans"][0]))
json.dump(adds, open(H/"ADD_big.json","w"), indent=1)
json.dump([{"drop":c,"use":b} for c,b in swaps], open(H/"SWAP_big.json","w"), indent=1)
print("\n  wrote ADD_big.json (%d) and SWAP_big.json (%d)" % (len(adds),len(swaps)))
