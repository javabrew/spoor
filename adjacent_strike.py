"""SPOOR ONE OR TWO STRIKES ABOVE THE INSTITUTIONAL STRIKE.

The user, 2026-11-10: "Institution bought 30 CALLS and spoor sits at 31-32
CALLS ... as an example".

So the measure is a DISTANCE IN STRIKE STEPS from where the big size is, not a
percentage of spot. The institution anchors the strike; the informed buyer
reaches one or two steps past it, where the leverage is and the crowd is not.

The strike grid is taken from the chain actually traded in that (sym, expiry),
so "one step" means the next listed strike, whatever its spacing.
"""
import csv, random, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
SKIP={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C and (r["sym"],r["anchor"]) not in SKIP]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
UP={k for k in B if C[k]["segment"] in ("UP10","UP_SOME")}
GRID=defaultdict(set)
for r in R: GRID[(r["sym"],r["expiry"])].add(f(r["strike"]))
GRID={k:sorted(v) for k,v in GRID.items()}

def steps_above(k):
    """for each case: how many strike STEPS above the biggest outright call
    order does the largest BOUGHT outright call sit? None if either is absent."""
    v=[r for r in B[k] if r["side"]=="C" and not ({c for c in r["cond"].split(",") if c} & MULTI)]
    if not v: return None
    inst=max(v,key=lambda r:f(r["lots"],0))                     # the size
    bought=[r for r in v if (f(r["lean"],-9) or -9)>0 and r is not inst]
    if not bought: return None
    cand=max(bought,key=lambda r:f(r["lots"],0))
    g=GRID.get((k[0],cand["expiry"]))
    if not g or cand["expiry"]!=inst["expiry"]: return None      # same expiry only
    try:
        return g.index(f(cand["strike"]))-g.index(f(inst["strike"]))
    except ValueError:
        return None
vals={k:steps_above(k) for k in B}
got={k:x for k,x in vals.items() if x is not None}
print("  cases where both an institutional call order and a separate bought")
print("  outright call exist in the SAME expiry: %d of %d" % (len(got),len(B)))
print()
from collections import Counter
print("  distribution of STRIKE STEPS (candidate minus institution):")
for s,n in sorted(Counter(got.values()).items()):
    u=sum(1 for k,x in got.items() if x==s and k in UP)
    print("    %+3d steps  %3d cases   UP %d" % (s,n,u))
print()
up=[x for k,x in got.items() if k in UP]; nu=[x for k,x in got.items() if k not in UP]
print("  median steps:  UP %+.1f (n=%d)   non-UP %+.1f (n=%d)" % (
  st.median(up) if up else 0,len(up),st.median(nu) if nu else 0,len(nu)))
print()
# the specific claim: a bought call 1-2 strikes ABOVE the institutional strike
def auc(a,b):
    w=0.0
    for x in a:
        for y in b: w += 1.0 if x>y else (0.5 if x==y else 0.0)
    return w/(len(a)*len(b))
def fire(lo,hi,lab):
    fr=[k for k,x in got.items() if lo<=x<=hi]
    if not fr: print("  %-40s 0 fires" % lab); return
    h=len([k for k in fr if k in UP])
    base=len(UP)/len(B)
    L=[1 if k in UP else 0 for k in B]
    random.seed(67)
    p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
    print("  %-40s %2d fires  %d UP  %3.0f%%  %.2fx  p %.3f" % (
      lab,len(fr),h,100*h/len(fr),(h/len(fr))/base,p))
print("  %-40s %s" % ("construction","fires  UP  prec  lift  p"))
fire(1,2,"bought call 1-2 strikes above size")
fire(1,3,"1-3 strikes above")
fire(1,99,"any strike above")
fire(-99,0,"at or below the institutional strike")
