"""DOES INFORMED ACTION CONCENTRATE IN THE LAST SESSIONS? 6-day window.

The user, 2026-11-10: "Informed action should be more pronounced in the last
week. Given the data is expensive let's stay with 6 days if we have no more."

So the question is proximity WITHIN the 6 sessions we hold. Nothing tonight has
split on it. Measured on small outright OTM call purchases - the population the
evening's work points at - with no size floor and institutions excluded.
"""
import csv, random, bisect, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
SKIP={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C
   and (r["sym"],r["anchor"]) not in SKIP and r["side"]=="C"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
# small outright OTM call purchases, institutions excluded
sel=[r for r in R
     if not ({c for c in r["cond"].split(",") if c} & MULTI)
     and (f(r["otm_at_trade"],-1) or -1) >= 5.0
     and f(r["premium"],0) <= 25000]
cases=set(C)-SKIP
UP={k for k in cases if C[k]["segment"] in ("UP10","UP_SOME")}
base=len(UP)/len(cases)
print("  %d small outright OTM(>=5%%) call orders, %d cases, base UP %.0f%%"
      % (len(sel),len({(r['sym'],r['anchor']) for r in sel}),100*base))
print()
# per-session counts and premium, by distance to the anchor
D=defaultdict(lambda: defaultdict(float))
N=defaultdict(lambda: defaultdict(int))
for r in sel:
    d=int(r["sessions_before"]) if r["sessions_before"] else None
    if d is None: continue
    k=(r["sym"],r["anchor"])
    D[k][d]+=f(r["premium"],0); N[k][d]+=1
print("  SHAPE: mean share of each case's own far-OTM call ORDERS by session")
print("  %-10s %s" % ("", " ".join("T-%-2d"%d for d in range(6,0,-1))))
for lab,grp in (("UP",[k for k in cases if k in UP]),("non-UP",[k for k in cases if k not in UP])):
    rows=[]
    for k in grp:
        tot=sum(N[k].values())
        if tot<4: continue
        rows.append([N[k].get(d,0)/tot for d in range(6,0,-1)])
    if rows:
        m=[st.mean(x[i] for x in rows) for i in range(6)]
        print("  %-10s %s   n=%d" % (lab," ".join("%.2f"%x for x in m),len(rows)))
print()
# the per-case statistic: share of orders in the last 2 sessions
A={}; Bv={}
for k in cases:
    tot=sum(N[k].values())
    if tot<4: continue
    A[k]=(N[k].get(1,0)+N[k].get(2,0))/tot
    pt=sum(D[k].values())
    if pt>0: Bv[k]=(D[k].get(1,0.0)+D[k].get(2,0.0))/pt
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R_=6000,seed=281):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<5 or len(w)<5: print("  %-44s too few (%d/%d)"%(lab,len(u),len(w))); return
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R_):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-44s AUC %.4f  p %.4f  (n %d/%d)" % (lab,a,hi/R_,len(u),len(w)))
print("  HARNESS")
one({k:(1.0 if k in UP else 0.0) for k in A},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in A},"PLANTED null")
print()
one(A,"share of far-OTM call ORDERS in last 2 sessions")
one(Bv,"share of far-OTM call PREMIUM in last 2 sessions")
print()
# and simple presence at each distance
print("  PRESENCE of a far-OTM small outright call buy, by session distance")
print("  %-12s %7s %5s %9s %7s" % ("distance","cases","UP","prec","lift"))
for d in range(1,7):
    cs={(r["sym"],r["anchor"]) for r in sel if r["sessions_before"]==str(d)}
    if len(cs)<8: continue
    h=len([k for k in cs if k in UP])
    print("  %-12s %7d %5d %8.0f%% %6.2fx" % ("T-%d"%d,len(cs),h,100*h/len(cs),(h/len(cs))/base))
