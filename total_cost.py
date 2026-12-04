"""TOTAL COST OF THE SUSPECTED ORDERS, as a case-level floor.

The user, 2026-11-10: "The total cost of suspected informed transactions should
be more than 50K".

Per-ORDER filters pick the candidates; then the case fires only if the SUM of
their premium clears a floor. That is not an aggregate over the whole case - it
is the size of the suspected position, which is the thing a floor should be on.
One $20 lottery ticket is noise; $50,000 of cheap far-OTM calls in one name
before earnings is conviction however it was split up.

Candidate order: outright (not a package leg), OTM call, opening (dOI > 0),
and either BOUGHT (lean > 0) or cheap enough that it must be a buy.
"""
import csv, random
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
def candidate(r,minotm,cheap_ok):
    if {c for c in r["cond"].split(",") if c} & MULTI: return False
    o=f(r["otm_at_trade"])
    if o is None or o < minotm: return False
    d=f(r["doi"])
    if d is None or d<=0: return False
    ln=f(r["lean"])
    if ln is not None and ln>0: return True
    if cheap_ok and ln is None and f(r["price"],0)<=0.20: return True   # bought by construction
    return False
cases=set(C)-SKIP
UP={k for k in cases if C[k]["segment"] in ("UP10","UP_SOME")}
base=len(UP)/len(cases); L=[1 if k in UP else 0 for k in cases]
print("  %d earnings cases, base UP>=+3%% = %.0f%%" % (len(cases),100*base))
print()
for minotm,lab in ((0.0,"OTM > 0"),(5.0,"OTM >= 5%"),(10.0,"OTM >= 10%")):
    tot=defaultdict(float); cnt=defaultdict(int)
    for r in R:
        if candidate(r,minotm,True):
            k=(r["sym"],r["anchor"]); tot[k]+=f(r["premium"],0); cnt[k]+=1
    print("  %s — total suspected cost per case" % lab)
    print("    %-14s %6s %5s %10s %7s %8s %12s" % ("floor","fires","UP","precision","lift","perm p","median orders"))
    import statistics as st
    for fl in (0,10000,25000,50000,100000,250000):
        fr=[k for k in cases if tot.get(k,0.0)>=fl and tot.get(k,0.0)>0]
        if len(fr)<4:
            print("    %-14s %6d  (too few)" % ("$%s"%'{:,.0f}'.format(fl),len(fr))); continue
        h=len([k for k in fr if k in UP]); random.seed(293)
        p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
        print("    %-14s %6d %5d %9.0f%% %6.2fx %8.4f %12.0f" % (
          "$%s"%'{:,.0f}'.format(fl),len(fr),h,100*h/len(fr),(h/len(fr))/base,p,
          st.median([cnt[k] for k in fr])))
    print()
