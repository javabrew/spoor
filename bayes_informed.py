"""WAS THE MONEY ALLOCATED BETTER THAN CHANCE? A per-case likelihood ratio.

The user, 2026-11-09: "what was the probability of the group buying those calls
to make what they did? What is the probability of same providing that 10% of the
money knew it's going. Derive that Bayesian thing that they were 'informed'."

THE NULL HAS TO CONDITION ON THE MOVE. If a stock gapped +31%, almost every call
paid, so "they made money" is not evidence. The question is whether the DOLLARS
SAT IN THE CONTRACTS THAT PAID MOST, more than chance would put them there.

  observable   M_obs = dollar-weighted mean payoff multiple of the case's
               pre-anchor outright OTM call orders
  H0           nobody knew: the same set of dollar amounts is randomly
               REASSIGNED among the contracts this case actually traded that
               span. Holds the name, the session mix and the contract set fixed,
               and varies ONLY which contract each sum went into.
  H1(f)        a fraction f of the dollars had perfect foresight and went to the
               single best-paying contract; the remaining 1-f is reassigned at
               random as in H0.
  LR           P(M_obs | H1) / P(M_obs | H0), both estimated by simulation with
               a Gaussian kernel on the simulated M distributions.
  posterior    LR x prior odds. Prior stated explicitly, not hidden.

This is a test of ALLOCATION SKILL, not of direction. A trader who knew the
direction but picked the wrong strike scores zero here, and one who knew the
level without knowing the direction scores high. Stated so the result is not
over-read.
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
NSIM=int(sys.argv[2]) if len(sys.argv)>2 else 4000
PRIOR=float(sys.argv[3]) if len(sys.argv)>3 else 0.05   # prior P(informed present)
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
# per case: the orders (premium, realised multiple) and the MENU of contracts
# whose payoff a dollar could have landed on, priced on the same session
CASE=defaultdict(lambda: {"orders":[],"menu":defaultdict(dict)})
for k,v in O.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or date>=anch or v["px"]<=0: continue
    if v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    cl=CLOSE.get((sym,iso(exp),strike,"C"),{})
    on=[x for x in cl if x>=anch]
    if not on: continue
    mult=cl[min(on)]/v["px"]
    c=CASE[(sym,anch)]
    c["orders"].append((v["prem"],mult,(exp,strike)))
    c["menu"][date][(exp,strike)]=mult
def kde(samples,x,bw=None):
    if not samples: return 1e-12
    s=st.pstdev(samples) or 1e-6
    h=bw or 1.06*s*len(samples)**-0.2
    h=max(h,1e-6)
    return max(sum(math.exp(-0.5*((x-v)/h)**2) for v in samples)/(len(samples)*h*math.sqrt(2*math.pi)),1e-12)
rnd=random.Random(20261109)
print("  ALLOCATION-SKILL LIKELIHOOD RATIO   H1: %.0f%% of dollars had foresight"
      % (100*FRAC))
print("  prior P(informed present) = %.2f ; %d simulations per case" % (PRIOR,NSIM))
print()
print("  %-6s%-12s%8s%7s%12s%10s%10s%9s%11s%9s"
      % ("sym","anchor","gap","ords","staked $","M_obs","M_null","pctile","LR","post P"))
out=[]
for case,c in sorted(CASE.items(),key=lambda t:-(GAP.get(t[0]) or -999)):
    g=GAP.get(case)
    if g is None or len(c["orders"])<8: continue
    tot=sum(p for p,_,_ in c["orders"])
    if tot<=0: continue
    Mobs=sum(p*m for p,m,_ in c["orders"])/tot
    # H0: reassign each order's dollars to a random contract traded THAT SESSION
    sims0=[]; sims1=[]
    bydate=defaultdict(list)
    for p,m,ck in c["orders"]: bydate[ck]  # touch
    orders=c["orders"]
    # map each order to the session it printed on, for a same-session menu
    sess=[]
    for k,v in O.items():
        pass
    # rebuild order->date cheaply
    od=[]
    for k,v in O.items():
        sym,anch,date,ts,exp,strike,side=k
        if (sym,anch)!=case or side!="C" or date>=anch or v["px"]<=0: continue
        if v["otm"] is None or v["otm"]<=0: continue
        if {x for x in v["cond"] if x} & MULTI: continue
        cl=CLOSE.get((sym,iso(exp),strike,"C"),{})
        on=[x for x in cl if x>=anch]
        if not on: continue
        od.append((v["prem"],cl[min(on)]/v["px"],date))
    if len(od)<8: continue
    menus={d:list(c["menu"][d].values()) for d in c["menu"] if c["menu"][d]}
    if not menus: continue
    best=max(max(v) for v in menus.values())
    for _ in range(NSIM):
        s=0.0
        for p,m,d in od:
            mm=menus.get(d) or [m]
            s+=p*rnd.choice(mm)
        sims0.append(s/tot)
    for _ in range(NSIM):
        s=0.0
        for p,m,d in od:
            if rnd.random()<FRAC: s+=p*best
            else:
                mm=menus.get(d) or [m]
                s+=p*rnd.choice(mm)
        sims1.append(s/tot)
    pct=sum(1 for x in sims0 if x<=Mobs)/len(sims0)
    LR=kde(sims1,Mobs)/kde(sims0,Mobs)
    post=(LR*PRIOR/(1-PRIOR))/(1+LR*PRIOR/(1-PRIOR))
    out.append((case,g,len(od),tot,Mobs,st.median(sims0),pct,LR,post))
    print("  %-6s%-12s%+7.1f%%%7d%12s%10.2f%10.2f%8.0f%%%11s%8.0f%%"
          % (case[0],case[1],g,len(od),f"{tot:,.0f}",Mobs,st.median(sims0),100*pct,
             ("%.2f"%LR) if LR<1000 else "%.0e"%LR,100*post))
print()
if out:
    print("  %d cases scored.  LR > 3 (worth a look): %d    LR > 10 (strong): %d"
          % (len(out),sum(1 for x in out if x[7]>3),sum(1 for x in out if x[7]>10)))
    print("  median LR %.2f   median percentile of M_obs in its own null %.0f%%"
          % (st.median([x[7] for x in out]),100*st.median([x[6] for x in out])))
    print()
    print("  SANITY: if allocation were random, the median percentile should be ~50%")
