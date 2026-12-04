"""CONCENTRATION: do the informed cluster on the strikes they mean?

The user, 2026-11-08: "Maybe the wrong target. Informed win big from losers that
lost equally big? Or losers are less concentrated around strikes in focus?"

The second idea is testable and new. Everything measured so far was a LEVEL (how
much premium, how many orders, how big a clip) and every level turned out to be
activity. Concentration is a SHAPE OF A DISTRIBUTION - scale-free by
construction, so doubling a case's premium leaves it unchanged. That is exactly
the property the eight failed shapes lacked.

Someone who knows the level buys a few strikes. Someone guessing spreads across
the chain. Measures, per case, per wing, from PRE rows only:
  HHI          sum of squared premium shares across strikes (1 = one strike)
  top1 / top3  share of the wing's premium in its biggest 1 and 3 strikes
  n80          how many strikes hold 80% of the wing's premium (fewer = tighter)
  entropy      Shannon entropy of the premium shares, in nats
  spread_mny   premium-weighted standard deviation of moneyness - are the
               strikes bought CLOSE TOGETHER in moneyness, not just few?
and the same computed on the OI BUILD rather than premium.

ARMS: the balanced high-IV UP vs DOWN pair from updown_gate.py (every property's
CI straddles zero). Date-sealed 2026 holdout, max-stat ceiling on train.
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
ST=defaultdict(lambda: defaultdict(lambda: {"prem":0.0,"oi":{},"money":[]}))
META={}
rd=csv.DictReader(open(H/"panel_sched.csv")); n=0
for r in rd:
    n+=1
    if r.get("half")!="PRE": continue
    if r["grp"] not in ("EARN_GAP_UP","EARN_GAP_DOWN"): continue
    k=(r["sym"],r["anchor"]); META[k]=(r["grp"],f(r["gap"]))
    sk=(r["side"],f(r.get("strike"),0.0),r.get("expiry",""))
    d=ST[k][sk]
    vol=f(r.get("volume"),0.0) or 0.0; cl=f(r.get("close"),0.0) or 0.0
    d["prem"]+=vol*cl*100.0
    oi=f(r.get("open_interest"))
    if oi and oi>0: d["oi"][r["date"]]=oi
    m=f(r.get("moneyness"))
    if m is not None: d["money"].append(m)
print("  %d rows; %d cases" % (n,len(ST)), flush=True)
IVG={}
for r in json.load(open(SP/"updown_cases.json")): IVG[(r["sym"],r["anchor"])]=r["iv"]
thr=sorted(IVG.values())[len(IVG)//2]
def conc(items,wkey):
    """items: list of (weight, moneyness). Returns concentration measures."""
    tot=sum(w for w,_ in items if w>0)
    if tot<=0 or len(items)<3: return None
    sh=sorted((w/tot for w,_ in items if w>0),reverse=True)
    if len(sh)<3: return None
    hhi=sum(x*x for x in sh)
    top1=sh[0]; top3=sum(sh[:3])
    c=0.0; n80=0
    for x in sh:
        c+=x; n80+=1
        if c>=0.80: break
    ent=-sum(x*math.log(x) for x in sh if x>0)
    mw=[(w,m) for w,m in items if w>0 and m is not None]
    sd=None
    if len(mw)>=3:
        W=sum(w for w,_ in mw); mu=sum(w*m for w,m in mw)/W
        sd=math.sqrt(sum(w*(m-mu)**2 for w,m in mw)/W)
    return dict(hhi=hhi,top1=top1,top3=top3,n80=n80,entropy=ent,spread_mny=sd)
rows=[]
for k,strikes in ST.items():
    if IVG.get(k) is None or IVG[k]<thr: continue
    F={}
    for side,tag in (("C","call"),("P","put")):
        P=[(d["prem"], st.median(d["money"]) if d["money"] else None)
           for sk,d in strikes.items() if sk[0]==side]
        c=conc(P,"prem")
        if c:
            for kk,v in c.items():
                if v is not None: F["%s_prem_%s"%(kk,tag)]=v
        B=[]
        for sk,d in strikes.items():
            if sk[0]!=side or len(d["oi"])<2: continue
            ds=sorted(d["oi"]); b=d["oi"][ds[-1]]-d["oi"][ds[0]]
            if b>0: B.append((b, st.median(d["money"]) if d["money"] else None))
        c=conc(B,"oi")
        if c:
            for kk,v in c.items():
                if v is not None: F["%s_build_%s"%(kk,tag)]=v
    if F: rows.append(dict(case=k,grp=META[k][0],year=k[1][:4],F=F))
print("  %d gated cases with concentration features" % len(rows), flush=True)
TR=[r for r in rows if r["year"]<"2026"]; HO=[r for r in rows if r["year"]>="2026"]
print("  TRAIN %d (UP %d / DOWN %d)   HOLDOUT %d (UP %d / DOWN %d)"
      % (len(TR),sum(1 for r in TR if r["grp"]=="EARN_GAP_UP"),sum(1 for r in TR if r["grp"]=="EARN_GAP_DOWN"),
         len(HO),sum(1 for r in HO if r["grp"]=="EARN_GAP_UP"),sum(1 for r in HO if r["grp"]=="EARN_GAP_DOWN")), flush=True)
KEYS=sorted({k for r in rows for k in r["F"]})
def auc(S,key):
    a=[r["F"][key] for r in S if key in r["F"] and r["grp"]=="EARN_GAP_UP"]
    b=[r["F"][key] for r in S if key in r["F"] and r["grp"]=="EARN_GAP_DOWN"]
    if len(a)<20 or len(b)<20: return None,0,0
    nn=tt=0
    for x in a:
        for y in b: tt+=1; nn+= 1 if x>y else (0.5 if x==y else 0)
    return nn/tt,len(a),len(b)
print("\n  TRAINING AUCs — UP vs DOWN on CONCENTRATION (0.5 = nothing)")
res=[]
for key in KEYS:
    v,na,nb=auc(TR,key)
    if v is None: continue
    res.append((abs(v-0.5),v,key))
    print("    %-30s %.3f   (%d up / %d down)" % (key,v,na,nb))
if not res: raise SystemExit("  nothing measurable")
res.sort(reverse=True); best=res[0]
print("\n  best TRAINING feature: %s at AUC %.3f" % (best[2],best[1]))
rnd=random.Random(1108); nm=[]
for _ in range(300):
    gs=[r["grp"] for r in TR]; rnd.shuffle(gs)
    sh=[dict(r,grp=g) for r,g in zip(TR,gs)]
    bb=0.0
    for key in KEYS:
        v,_,_=auc(sh,key)
        if v is not None: bb=max(bb,abs(v-0.5))
    nm.append(bb)
nm.sort()
p=(sum(1 for x in nm if x>=best[0])+1)/(len(nm)+1)
print("  MAX-STAT CEILING, labels shuffled by case, %d shuffles over %d features" % (len(nm),len(KEYS)))
print("    null best |AUC-0.5|: median %.3f  75th %.3f  95th %.3f  max %.3f"
      % (st.median(nm),nm[int(.75*len(nm))],nm[int(.95*len(nm))],nm[-1]))
print("    real %.3f  ->  p = %.3f" % (best[0],p))
print("\n  SEALED 2026 HOLDOUT, scored ONCE on %s" % best[2])
v,na,nb=auc(HO,best[2])
print("    HOLDOUT AUC %s  (%d up / %d down)" % (("%.3f"%v) if v else "too small",na,nb))
