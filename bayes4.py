"""ALLOCATION SKILL v4 — the unit is the CONTRACT, not the order.

The user, 2026-11-09: "what was the probability of the group buying those calls
to make what they did? ... providing that 10% of the money knew WHERE it is
going."

THREE EARLIER VERSIONS AND WHAT EACH GOT WRONG
  v1  the null reassigned a $1M order to a 10-cent contract - a counterfactual
      nobody could execute. Payoff multiple is inverse to premium, so uniform
      reallocation invented winners and real allocation looked worse than chance.
  v2  fixed the null (replacement drawn with probability proportional to each
      contract's own session dollar volume) but used a DENSITY ratio against a
      MIXTURE H1, which has fatter tails on BOTH sides - CALM scored LR 403 at
      percentile 0, i.e. "informed because they did so badly".
  v3  one-sided tail ratio fixed that, and exposed the real flaw: treating each
      of hundreds of ORDERS as an independent draw makes the simulated mean
      concentrate to a razor, so 21 cases landed at percentile 100 and 17 at
      <=2 against ~2 expected at each tail. The test was reading ORDER COUNT.

v4: A PAYOFF IS A PROPERTY OF A CONTRACT. Every order in one contract shares one
multiple, so the effective sample size is the number of CONTRACTS the money
reached, not the number of orders. The null therefore resamples at CONTRACT
level: each contract the case actually funded has its dollars reassigned to a
contract drawn from that session's menu, weighted by the menu's own dollar
volume. Dispersion is then honest.

H1(f): a fraction f of the TOTAL DOLLARS is moved into the single best-paying
contract available on the session that dollar was spent; the rest reallocates
as under H0. One-sided tail ratio, Laplace-smoothed.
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
PRIOR=float(sys.argv[3]) if len(sys.argv)>3 else 0.05
MINCON=int(sys.argv[4]) if len(sys.argv)>4 else 6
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
# CONTRACT-DAY is the unit: dollars into it, and its one payoff
CD=defaultdict(lambda: defaultdict(lambda: [0.0,None]))   # case -> (date,exp,strike) -> [$, mult]
for k,v in O.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or date>=anch or v["px"]<=0: continue
    if v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    cl=CLOSE.get((sym,iso(exp),strike,"C"),{})
    on=[x for x in cl if x>=anch]
    if not on: continue
    e=CD[(sym,anch)][(date,exp,strike)]
    e[0]+=v["prem"]; e[1]=cl[min(on)]/v["px"]
rnd=random.Random(20261109)
print("  ALLOCATION SKILL v4 — unit is the CONTRACT-DAY, H1: %.0f%% of dollars knew WHERE"
      % (100*FRAC))
print("  prior %.2f, %d sims/case, >=%d funded contract-days" % (PRIOR,NSIM,MINCON))
print()
print("  %-6s%-12s%8s%6s%12s%9s%9s%8s%9s%8s"
      % ("sym","anchor","gap","cons","staked $","M_obs","M_null","pctile","LR","post P"))
out=[]
for case in sorted(CD,key=lambda c:-(GAP.get(c) or -999)):
    g=GAP.get(case); cds=CD[case]
    funded=[(d,e[0],e[1]) for d,e in cds.items() if e[0]>0 and e[1] is not None]
    if g is None or len(funded)<MINCON: continue
    tot=sum(p for _,p,_ in funded)
    if tot<=0: continue
    Mobs=sum(p*m for _,p,m in funded)/tot
    menu=defaultdict(lambda: [[],[]])
    for (date,exp,strike),e in cds.items():
        if e[1] is None or e[0]<=0: continue
        menu[date][0].append(e[1]); menu[date][1].append(e[0])
    best={d:max(v[0]) for d,v in menu.items()}
    s0=[]; s1=[]
    for _ in range(NSIM):
        a=b_=0.0
        for (date,exp,strike),p,m in funded:
            mn=menu.get(date)
            r=rnd.choices(mn[0],weights=mn[1],k=1)[0] if mn and mn[0] else m
            a+=p*r
            b_+= p*best.get(date,r) if rnd.random()<FRAC else p*r
        s0.append(a/tot); s1.append(b_/tot)
    pct=sum(1 for x in s0 if x<=Mobs)/len(s0)
    t0=(sum(1 for x in s0 if x>=Mobs)+1)/(len(s0)+2)
    t1=(sum(1 for x in s1 if x>=Mobs)+1)/(len(s1)+2)
    LR=t1/t0; po=LR*PRIOR/(1-PRIOR); post=po/(1+po)
    out.append((case,g,len(funded),tot,Mobs,st.median(s0),pct,LR,post))
n=len(out)
for case,g,nc,tot,Mo,Mn,pc,LR,po in sorted(out,key=lambda x:-x[7])[:16]:
    print("  %-6s%-12s%+7.1f%%%6d%12s%9.2f%9.2f%7.0f%%%9.2f%7.0f%%"
          % (case[0],case[1],g,nc,f"{tot:,.0f}",Mo,Mn,100*pc,LR,100*po))
print()
print("  DISPERSION SANITY — the thing v3 failed")
print("    cases at percentile >=99%%: %d  (expect %.1f)"
      % (sum(1 for x in out if x[6]>=0.99),0.01*n))
print("    cases at percentile <=1%%:  %d  (expect %.1f)"
      % (sum(1 for x in out if x[6]<=0.01),0.01*n))
print("    median contract-days funded per case: %.0f" % st.median([x[2] for x in out]))
print()
print("  IS THERE ALLOCATION SKILL AT ALL?  (%d cases)" % n)
ab=sum(1 for x in out if x[6]>0.5)
print("    above own null median: %d of %d (expect %d)" % (ab,n,n//2))
sd=math.sqrt(n*0.25)
print("    that is %+.1f SD from chance" % ((ab-n/2)/sd))
print("    median percentile %.0f%%   median LR %.2f"
      % (100*st.median([x[6] for x in out]),st.median([x[7] for x in out])))
print("    cases with LR>3: %d   LR>10: %d" % (sum(1 for x in out if x[7]>3),sum(1 for x in out if x[7]>10)))
big=[x for x in out if x[1]>=10]
if big:
    print("    restricted to the %d cases that gapped >=+10%%: above median %d, median pctile %.0f%%"
          % (len(big),sum(1 for x in big if x[6]>0.5),100*st.median([x[6] for x in big])))
