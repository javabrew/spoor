"""IS THE INFORMED BUYER FURTHER OTM THAN EVERYONE ELSE IN THE SAME NAME?

The user, 2026-11-10: "out of the moneyness of Spoor informant people, maybe a
factor. That our people are more out of the money call-buying than others."

Absolute OTM bands already failed (0.62x-0.89x). This is a different measure:
the biggest BOUGHT call's moneyness RELATIVE TO THE CASE'S OWN call flow. A
hedger or an overwriter sits where the open interest is; someone buying
leverage reaches past it.

HARNESS IS VERIFIED BEFORE IT IS BELIEVED. A planted feature that leaks the
label must come back significant. If it does not, the harness is broken and
nothing it says about a real feature means anything. My own rule, ignored all
day: plant a perfect predictor or report nothing.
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
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
UP={k for k in B if C[k]["segment"] in ("UP10","UP_SOME")}

def feature(k):
    """the biggest BOUGHT call's OTM minus the median OTM of all call flow here"""
    v=B[k]
    cl=[r for r in v if r["side"]=="C" and f(r["otm_at_trade"]) is not None]
    if not cl: return None
    bought=[r for r in cl if (f(r["lean"],-9) or -9)>0]
    if not bought: return None
    big=max(bought,key=lambda x:f(x["lots"],0))
    med=st.median([f(r["otm_at_trade"]) for r in cl])
    return f(big["otm_at_trade"])-med

def auc(up,nu):
    """P(a random UP scores above a random non-UP). Rank-based, ties at 0.5.
    A median difference cannot reach small p at n=19 vs 34 - the planted
    positive proved that, returning p=0.055 where it should return ~0."""
    w=0.0
    for a in up:
        for b in nu:
            w += 1.0 if a>b else (0.5 if a==b else 0.0)
    return w/(len(up)*len(nu))

def test(vals,lab,seed=53):
    ks=[k for k,x in vals.items() if x is not None]
    up=[vals[k] for k in ks if k in UP]; nu=[vals[k] for k in ks if k not in UP]
    if len(up)<3 or len(nu)<3: print("  %-44s too few" % lab); return
    a=auc(up,nu)
    pool=up+nu; random.seed(seed)
    hi=0
    for _ in range(8000):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(up)],sh[len(up):])>=a: hi+=1
    print("  %-44s AUC %.3f   p %.4f   (n %d UP / %d non-UP)"
          % (lab,a,hi/8000,len(up),len(nu)))

# ---- 1. VERIFY THE HARNESS with a feature that leaks the label -------------
plant={k:(10.0 if k in UP else 0.0) for k in B}
test(plant,"PLANTED positive (leaks the label)")
noise={k:random.Random(hash(k)%9999).gauss(0,1) for k in B}
test(noise,"PLANTED null (pure noise)")
print()
# ---- 2. the real feature --------------------------------------------------
test({k:feature(k) for k in B},"biggest bought call: OTM minus case median")
# variants of the same idea
def pct(k):
    v=B[k]; cl=[r for r in v if r["side"]=="C" and f(r["otm_at_trade"]) is not None]
    bought=[r for r in cl if (f(r["lean"],-9) or -9)>0]
    if not cl or not bought: return None
    big=max(bought,key=lambda x:f(x["lots"],0)); o=f(big["otm_at_trade"])
    return sum(1 for r in cl if f(r["otm_at_trade"])<o)/len(cl)
test({k:pct(k) for k in B},"...as a PERCENTILE of the case's call flow")
def wmean(k):
    v=B[k]; cl=[r for r in v if r["side"]=="C" and f(r["otm_at_trade"]) is not None]
    bought=[r for r in cl if (f(r["lean"],-9) or -9)>0]
    if not cl or not bought: return None
    w=sum(f(r["lots"],0) for r in bought)
    if w<=0: return None
    bo=sum(f(r["otm_at_trade"])*f(r["lots"],0) for r in bought)/w
    med=st.median([f(r["otm_at_trade"]) for r in cl])
    return bo-med
test({k:wmean(k) for k in B},"ALL bought calls, lot-weighted, minus median")
