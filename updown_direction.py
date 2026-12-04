"""DIRECTION, on the first properly-balanced arms: high-IV UP vs high-IV DOWN.

Arms verified indistinguishable at selection (updown_gate.py): behind a
top-half ATM-IV gate, UP and DOWN match on IV, premium, volume, spot, ask share
and clip size - every CI straddles zero. 319 UP vs 249 DOWN.

DISCIPLINE
  CONTRACT-DAY is the measurement object, never the case average. Case-level ask
  share was 0.513 vs 0.513 FLAT while contract-days separated +18.8pt
  (aggregation-across-contracts-is-the-killer).
  CASE is the unit of observation for resampling (feedback-one-stock-per-event).
  PRE rows only; anchor and post dropped (feedback-drop-anchor-day-rows).
  DATE-SEALED HOLDOUT: features chosen on anchors before 2026-01-01, scored ONCE
  on 2026 anchors. Nothing from the holdout touches the choice.
  MAX-STAT CEILING on the training half, labels shuffled BY CASE, whole search
  repeated (feedback-ceiling-test-first, search-noise-floor).
  NO OPRA CODES - spread legs cannot be excluded. Recorded weakness.

FEATURES, all from PRE rows, each computed per case from CONTRACT-DAY rows:
  ask share of the OI BUILD, puts and calls separately (the one direction result
    that ever replicated: build-signing-direction, AUC 0.573/0.581)
  ask share on the single largest contract-day by premium, puts and calls
  put/call premium ratio, and the same at matched moneyness
  clip size (count) in puts vs calls
  share of premium in puts
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
SP=pathlib.Path(SPOOR_SCRATCH)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
CD=defaultdict(lambda: defaultdict(lambda: {"ask":0.0,"bid":0.0,"prem":0.0,"vol":0.0,
                                            "cnt":[],"oi":{},"money":[]}))
META={}
rd=csv.DictReader(open(H/"panel_sched.csv")); n=0
for r in rd:
    n+=1
    if r.get("half")!="PRE": continue
    if r["grp"] not in ("EARN_GAP_UP","EARN_GAP_DOWN"): continue
    k=(r["sym"],r["anchor"])
    META[k]=(r["grp"],f(r["gap"]))
    key=(r["contract"],r["side"])
    d=CD[k][key]
    av=f(r.get("ask_volume"),0.0) or 0.0; bv=f(r.get("bid_volume"),0.0) or 0.0
    vol=f(r.get("volume"),0.0) or 0.0; cl=f(r.get("close"),0.0) or 0.0
    d["ask"]+=av; d["bid"]+=bv; d["prem"]+=vol*cl*100.0; d["vol"]+=vol
    ct=f(r.get("count"),0.0) or 0.0
    if ct>0: d["cnt"].append(ct)
    oi=f(r.get("open_interest"))
    if oi and oi>0: d["oi"][r["date"]]=oi
    m=f(r.get("moneyness"))
    if m is not None: d["money"].append(m)
print("  %d rows; %d gap cases with PRE contract rows" % (n,len(CD)), flush=True)
IVG={}
for r in json.load(open(SP/"updown_cases.json")): IVG[(r["sym"],r["anchor"])]=r["iv"]
thr=sorted(IVG.values())[len(IVG)//2]
print("  IV gate (top half): %.4f" % thr, flush=True)

def build(d):
    """OI build over the pre-window: last - first, >0 means accumulated."""
    if len(d["oi"])<2: return 0.0
    ds=sorted(d["oi"]); return d["oi"][ds[-1]]-d["oi"][ds[0]]
def featurise(k):
    cons=CD[k]
    F={}
    for side,tag in (("P","put"),("C","call")):
        S=[d for (c,s),d in cons.items() if s==side]
        if not S: continue
        bl=[d for d in S if build(d)>0]
        a=sum(d["ask"] for d in bl); b=sum(d["bid"] for d in bl)
        if a+b>0: F["askshare_build_%s"%tag]=a/(a+b)
        big=max(S,key=lambda d:d["prem"])
        if big["ask"]+big["bid"]>0: F["askshare_biggest_%s"%tag]=big["ask"]/(big["ask"]+big["bid"])
        cl=[x for d in S for x in d["cnt"]]
        if cl: F["clip_%s"%tag]=st.median(cl)
        F["prem_%s"%tag]=sum(d["prem"] for d in S)
    pp=F.get("prem_put",0.0); pc=F.get("prem_call",0.0)
    if pp+pc>0: F["put_premium_share"]=pp/(pp+pc)
    if pc>0: F["put_call_premium_ratio"]=pp/pc
    for t in ("put","call"): F.pop("prem_%s"%t,None)
    return F
rows=[]
for k in CD:
    if IVG.get(k) is None or IVG[k]<thr: continue
    F=featurise(k)
    if not F: continue
    rows.append(dict(case=k,grp=META[k][0],gap=META[k][1],year=k[1][:4],F=F))
print("  %d gated cases with features" % len(rows), flush=True)
TR=[r for r in rows if r["year"]<"2026"]; HO=[r for r in rows if r["year"]>="2026"]
print("  TRAIN (anchors < 2026): %d   HOLDOUT (2026): %d" % (len(TR),len(HO)), flush=True)
for nm,S in (("TRAIN",TR),("HOLDOUT",HO)):
    print("    %s  UP %d  DOWN %d" % (nm,sum(1 for r in S if r["grp"]=="EARN_GAP_UP"),
                                      sum(1 for r in S if r["grp"]=="EARN_GAP_DOWN")))
KEYS=sorted({k for r in rows for k in r["F"]})
def auc(S,key):
    a=[r["F"][key] for r in S if key in r["F"] and r["grp"]=="EARN_GAP_UP"]
    b=[r["F"][key] for r in S if key in r["F"] and r["grp"]=="EARN_GAP_DOWN"]
    if len(a)<20 or len(b)<20: return None,0,0
    nn=tt=0
    for x in a:
        for y in b:
            tt+=1; nn+= 1 if x>y else (0.5 if x==y else 0)
    return nn/tt,len(a),len(b)
print("\n  TRAINING AUCs (UP vs DOWN, 0.5 = no direction)")
res=[]
for key in KEYS:
    v,na,nb=auc(TR,key)
    if v is None: print("    %-28s n too small" % key); continue
    res.append((abs(v-0.5),v,key))
    print("    %-28s %.3f   (n %d up / %d down)" % (key,v,na,nb))
res.sort(reverse=True)
best=res[0]
print("\n  best TRAINING feature: %s at AUC %.3f" % (best[2],best[1]))
rnd=random.Random(20261108); nm=[]
for _ in range(300):
    sh=[dict(r,grp=g) for r,g in zip(TR,[r["grp"] for r in TR])]
    gs=[r["grp"] for r in TR]; rnd.shuffle(gs)
    sh=[dict(r,grp=g) for r,g in zip(TR,gs)]
    bb=0.0
    for key in KEYS:
        v,_,_=auc(sh,key)
        if v is not None: bb=max(bb,abs(v-0.5))
    nm.append(bb)
nm.sort()
p=(sum(1 for x in nm if x>=best[0])+1)/(len(nm)+1)
print("  MAX-STAT CEILING on TRAIN, labels shuffled by case, %d shuffles" % len(nm))
print("    null best |AUC-0.5|: median %.3f  75th %.3f  95th %.3f  max %.3f"
      % (st.median(nm),nm[int(.75*len(nm))],nm[int(.95*len(nm))],nm[-1]))
print("    real %.3f  ->  p = %.3f" % (best[0],p))
print("\n  SCORING THE SEALED 2026 HOLDOUT ONCE, on %s" % best[2])
v,na,nb=auc(HO,best[2])
if v is None: print("    holdout too small to score")
else: print("    HOLDOUT AUC %.3f   (n %d up / %d down)" % (v,na,nb))
