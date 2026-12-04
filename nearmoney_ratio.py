"""DOES AN UNUSUALLY HIGH NEAR-THE-MONEY OTM CALL RATIO PRECEDE UP MOVES?

The user, 2026-11-09: "Does the unusually high ratio of OTM calls near the money
to itself historically tends towards UP?"

"TO ITSELF" is the important part - a WITHIN-CASE ratio, not a cross-sectional
level. Levels have been activity eight times over.

    measure   near-money OTM CALL premium in the LATE half of the span
              divided by the same name's own EARLY half
    control   the identical measure on near-money OTM PUTS. If calls rise
              before UP and puts before DOWN, that is DIRECTION. If both rise
              before both, it is MAGNITUDE - which is what RAMP 2x2 found on
              TOTAL premium ("rises before EVERY earnings move, both wings").
              The open question is whether the NEAR-MONEY BAND behaves
              differently from the whole chain.

ARMS: the balanced high-IV UP vs DOWN pair, where every observable's CI
straddles zero (R20). Both arms earnings, same draw, same gate on PRE data.
KNOWN LIMIT: panel_sched has no OPRA codes, so spread legs cannot be removed -
34% of prints and 36% of premium on the tick tape. Stated, not worked around.

Bands swept because "near the money" needs defining, with a max-stat ceiling
over the sweep.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
SP=pathlib.Path(SPOOR_SCRATCH)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
IVG={}
try:
    for r in json.load(open(SP/"updown_cases.json")): IVG[(r["sym"],r["anchor"])]=r["iv"]
except Exception: pass
thr=sorted(IVG.values())[len(IVG)//2] if IVG else None
# per case, per side, per moneyness band, premium split early/late half of the span
ACC=defaultdict(lambda: defaultdict(float))     # (case,side,band,half) -> premium
SESS=defaultdict(set)
rd=csv.DictReader(open(H/"panel_sched.csv")); n=0
META={}
for r in rd:
    n+=1
    if r.get("half")!="PRE": continue
    if r["grp"] not in ("EARN_GAP_UP","EARN_GAP_DOWN"): continue
    k=(r["sym"],r["anchor"]); META[k]=(r["grp"],f(r["gap"]))
    sb=f(r.get("sessions_before"))
    if sb is None: continue
    SESS[k].add(int(sb))
    m=f(r.get("moneyness")); vol=f(r.get("volume"),0.0) or 0.0; cl=f(r.get("close"),0.0) or 0.0
    if m is None or vol<=0 or cl<=0: continue
    otm=100.0*(m-1.0) if r["side"]=="C" else 100.0*(1.0-m)
    if otm<=0: continue
    ACC[(k,r["side"])][(otm,int(sb))]+=vol*cl*100.0
print("  %d panel rows; %d gap cases" % (n,len(META)), flush=True)
def ratio(case,side,lo,hi):
    """late-half premium / early-half premium in the band, for this case."""
    sess=sorted(SESS[case])
    if len(sess)<4: return None
    mid=sess[len(sess)//2]                     # sessions_before: larger = earlier
    early=late=0.0
    for (otm,sb),p in ACC[(case,side)].items():
        if not (lo<=otm<hi): continue
        if sb>mid: early+=p
        else:      late+=p
    if early<=0: return None
    return late/early
rows=[]
for case,(grp,gap) in META.items():
    if thr is not None and (IVG.get(case) is None or IVG[case]<thr): continue
    rows.append(dict(case=case,grp=grp,gap=gap,year=case[1][:4]))
print("  %d cases behind the high-IV gate" % len(rows), flush=True)
BANDS=[(0,3),(0,5),(0,8),(2,8),(3,10),(0,12),(5,15)]
def auc(S,key):
    a=[r[key] for r in S if r.get(key) is not None and r["grp"]=="EARN_GAP_UP"]
    b=[r[key] for r in S if r.get(key) is not None and r["grp"]=="EARN_GAP_DOWN"]
    if len(a)<20 or len(b)<20: return None,0,0
    nn=tt=0
    for x in a:
        for y in b: tt+=1; nn+= 1 if x>y else (0.5 if x==y else 0)
    return nn/tt,len(a),len(b)
for lo,hi in BANDS:
    for side,tag in (("C","call"),("P","put")):
        for r in rows: r["%s_%d_%d"%(tag,lo,hi)]=ratio(r["case"],side,lo,hi)
print()
print("  WITHIN-CASE LATE/EARLY PREMIUM RATIO, by moneyness band")
print("  AUC is UP vs DOWN. >0.5 means the ratio is HIGHER before UP moves.")
print("  %-14s%9s%9s%11s%11s%12s%12s"
      % ("band %OTM","n up","n down","CALL AUC","PUT AUC","call med UP","call med DN"))
res=[]
for lo,hi in BANDS:
    ck="call_%d_%d"%(lo,hi); pk="put_%d_%d"%(lo,hi)
    ca,na,nb=auc(rows,ck); pa,_,_=auc(rows,pk)
    if ca is None: print("  %-14s  too few" % ("%d-%d%%"%(lo,hi))); continue
    up=[r[ck] for r in rows if r.get(ck) is not None and r["grp"]=="EARN_GAP_UP"]
    dn=[r[ck] for r in rows if r.get(ck) is not None and r["grp"]=="EARN_GAP_DOWN"]
    res.append((abs(ca-0.5),ca,pa,lo,hi))
    print("  %-14s%9d%9d%11.3f%11s%12.2f%12.2f"
          % ("%d-%d%%"%(lo,hi),na,nb,ca,("%.3f"%pa) if pa else "-",
             st.median(up),st.median(dn)))
print()
print("  THE CONTROL THAT DECIDES IT: if this is DIRECTION, the CALL AUC should be")
print("  above 0.5 AND the PUT AUC below 0.5 (puts ramping before DOWN). If both")
print("  sit on the same side, the band is reading MAGNITUDE, not direction.")
print()
if res:
    res.sort(reverse=True)
    b=res[0]
    print("  best CALL band: %d-%d%% at AUC %.3f  (its PUT mirror %.3f)"
          % (b[3],b[4],b[1],b[2] if b[2] else float("nan")))
    rnd=random.Random(1109); nm=[]
    keys=["call_%d_%d"%(lo,hi) for lo,hi in BANDS]
    for _ in range(400):
        gs=[r["grp"] for r in rows]; rnd.shuffle(gs)
        sh=[dict(r,grp=g) for r,g in zip(rows,gs)]
        bb=0.0
        for k in keys:
            v,_,_=auc(sh,k)
            if v is not None: bb=max(bb,abs(v-0.5))
        nm.append(bb)
    nm.sort()
    p=(sum(1 for x in nm if x>=b[0])+1)/(len(nm)+1)
    print("  MAX-STAT over the %d bands, labels shuffled by case, %d shuffles" % (len(keys),len(nm)))
    print("    null best |AUC-0.5|: median %.3f  95th %.3f  max %.3f"
          % (st.median(nm),nm[int(.95*len(nm))],nm[-1]))
    print("    real %.3f  ->  p = %.3f" % (b[0],p))
