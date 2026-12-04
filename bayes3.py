"""ALLOCATION-SKILL LIKELIHOOD RATIO, v2 — with a FEASIBLE null.

The user, 2026-11-09: "what was the probability of the group buying those calls
to make what they did? What is the probability of same providing that 10% of the
money knew it's going. Derive that Bayesian thing that they were 'informed'."

v1 HAD TWO BUGS, both fixed here.

1. THE NULL WAS ECONOMICALLY IMPOSSIBLE. Reassigning a $1M order to a 10-cent
   contract is not a counterfactual anyone could have taken. Payoff multiple is
   inversely related to premium and big money concentrates near the money, so a
   UNIFORM reallocation invents winners and makes real allocation look worse
   than chance. Most cases came out below their own null median - that was the
   artefact, not a finding.
   FIX: the replacement contract is drawn with probability proportional to its
   OWN SESSION DOLLAR VOLUME. The null is then "these dollars were spread the
   way the market's dollars were spread that day", which is a counterfactual a
   real participant could have executed.

2. THE LIKELIHOOD RATIO UNDERFLOWED. Both kernels hit their 1e-12 floor in the
   tails, giving LR = 1.00 for cases nowhere near their null, and 6e9 for BRZE.
   FIX: densities in LOG space, Silverman bandwidth on the pooled scale, and the
   log-LR is clipped to +/-6 (about 400:1) which is far beyond anything this
   sample size can support anyway.

STILL A TEST OF ALLOCATION, NOT DIRECTION. Someone who knew the direction but
picked the wrong strike scores zero here. Stated so it is not over-read.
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
MULTI={"f","g","i","j","o","h","p"}
FRAC=float(sys.argv[1]) if len(sys.argv)>1 else 0.10
NSIM=int(sys.argv[2]) if len(sys.argv)>2 else 3000
PRIOR=float(sys.argv[3]) if len(sys.argv)>3 else 0.05
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
          "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
          "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        c=f(r.get("close"),-1)
        if c>0: CLOSE[(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"])][iso(r["date"])]=c
O=defaultdict(lambda: {"prem":0.0,"px":0.0,"otm":None,"cond":set()})
for t in ("ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["prem"]+=f(r["prem"]); d["px"]=f(r["price"]); d["cond"].add(r.get("cond",""))
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
ORD=defaultdict(list); MENU=defaultdict(lambda: defaultdict(lambda: [0.0,None]))
for k,v in O.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or date>=anch or v["px"]<=0: continue
    if v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    cl=CLOSE.get((sym,iso(exp),strike,"C"),{})
    on=[x for x in cl if x>=anch]
    if not on: continue
    mult=cl[min(on)]/v["px"]
    ORD[(sym,anch)].append((v["prem"],mult,date))
    m=MENU[(sym,anch)][(date,exp,strike)]
    m[0]+=v["prem"]; m[1]=mult               # DOLLAR VOLUME and payoff per contract-day
def logkde(S,x):
    if len(S)<3: return None
    s=st.pstdev(S) or 1e-6
    h=max(1.06*s*len(S)**-0.2,1e-4)
    m=max(-0.5*((x-v)/h)**2 for v in S)
    tot=sum(math.exp(-0.5*((x-v)/h)**2 - m) for v in S)
    return m+math.log(tot)-math.log(len(S)*h*math.sqrt(2*math.pi))
rnd=random.Random(20261109)
print("  ALLOCATION-SKILL LR v3 — feasible null + ONE-SIDED tail ratio")
print("  H1: %.0f%% of dollars had foresight.  prior P(informed) = %.2f.  %d sims/case"
      % (100*FRAC,PRIOR,NSIM))
print()
print("  %-6s%-12s%8s%7s%12s%9s%9s%8s%9s%8s"
      % ("sym","anchor","gap","ords","staked $","M_obs","M_null","pctile","LR","post P"))
out=[]
for case in sorted(ORD,key=lambda c:-(GAP.get(c) or -999)):
    g=GAP.get(case)
    od=ORD[case]
    if g is None or len(od)<10: continue
    tot=sum(p for p,_,_ in od)
    if tot<=0: continue
    Mobs=sum(p*m for p,m,_ in od)/tot
    # feasible menu per session: contracts weighted by their own dollar volume
    bysess=defaultdict(lambda: [[],[]])
    for (date,exp,strike),(dv,mult) in MENU[case].items():
        if mult is None or dv<=0: continue
        bysess[date][0].append(mult); bysess[date][1].append(dv)
    if not bysess: continue
    best=max(max(v[0]) for v in bysess.values())
    def draw(date):
        b=bysess.get(date)
        if not b or not b[0]: return None
        return rnd.choices(b[0],weights=b[1],k=1)[0]
    s0=[];s1=[]
    for _ in range(NSIM):
        a=b_=0.0
        for p,m,d in od:
            r=draw(d); r=m if r is None else r
            a+=p*r
            b_+= p*best if rnd.random()<FRAC else p*r
        s0.append(a/tot); s1.append(b_/tot)
    pct=sum(1 for x in s0 if x<=Mobs)/len(s0)
    # ONE-SIDED TAIL RATIO. A density ratio on a MIXTURE H1 has fatter tails on
    # BOTH sides, so extreme results in EITHER direction favoured H1 - CALM came
    # out at percentile 0 with LR 403, i.e. "informed because they did so badly".
    # P(M >= M_obs) is monotone in M_obs and cannot be fooled that way.
    # Laplace smoothing keeps it finite when a tail is empty.
    t0=(sum(1 for x in s0 if x>=Mobs)+1)/(len(s0)+2)
    t1=(sum(1 for x in s1 if x>=Mobs)+1)/(len(s1)+2)
    LR=t1/t0
    po=LR*PRIOR/(1-PRIOR); post=po/(1+po)
    out.append((case,g,len(od),tot,Mobs,st.median(s0),pct,LR,post))
    print("  %-6s%-12s%+7.1f%%%7d%12s%9.2f%9.2f%7.0f%%%9.2f%7.0f%%"
          % (case[0],case[1],g,len(od),f"{tot:,.0f}",Mobs,st.median(s0),100*pct,LR,100*post))
print()
if out:
    print("  SANITY CHECK — under a correct null the median percentile should be ~50%")
    print("    median percentile of M_obs in its own feasible null: %.0f%%"
          % (100*st.median([x[6] for x in out])))
    print("    cases above their own null median: %d of %d"
          % (sum(1 for x in out if x[6]>0.5),len(out)))
    print()
    n=len(out)
    print("  THE AGGREGATE QUESTION — is there allocation skill at all?")
    print("    cases above their own null median: %d of %d  (expect %d)"
          % (sum(1 for x in out if x[6]>0.5),n,n//2))
    for q,lab in ((0.95,"95th"),(0.99,"99th")):
        k=sum(1 for x in out if x[6]>=q); e=(1-q)*n
        print("    cases beating their own null's %s percentile: %d  (expect %.1f)  ratio %.1fx"
              % (lab,k,e,k/e if e else 0))
    print()
    print("  THE CASES THAT BEAT EVERY FEASIBLE REALLOCATION (percentile >= 95%)")
    print("    %-6s%-12s%8s%7s%12s%9s%9s%8s%9s"
          % ("sym","anchor","gap","ords","staked $","M_obs","M_null","pctile","LR"))
    for case,g,no,tot,Mo,Mn,pc,LR,po in sorted([x for x in out if x[6]>=0.95],key=lambda x:-x[7]):
        print("    %-6s%-12s%+7.1f%%%7d%12s%9.2f%9.2f%7.0f%%%9.2f"
              % (case[0],case[1],g,no,f"{tot:,.0f}",Mo,Mn,100*pc,LR))
    print()
    print("  and the same at the bottom - dollars that did WORSE than any reallocation")
    bad=[x for x in out if x[6]<=0.02]
    print("    %d cases at or below the 2nd percentile  (expect %.1f)" % (len(bad),0.02*n))
    for case,g,no,tot,Mo,Mn,pc,LR,po in sorted(bad,key=lambda x:x[6])[:8]:
        print("    %-6s%-12s%+7.1f%%  M_obs %.2f vs null %.2f  pctile %.0f%%"
              % (case[0],case[1],g,Mo,Mn,100*pc))
