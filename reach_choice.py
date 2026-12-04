"""CHOICE, NOT VOLUME. How far out did anyone go, measured in implied moves.

The user, 2026-11-10: "we are not looking for VOLUME to identify spoors".

So every measure here is PRESENCE or SELECTION. No volume weighting, no size
threshold, no share of anything. The question is only WHICH CONTRACTS WERE
CHOSEN - a trader who knows reveals it by where they go, not by how much they
buy, and a 2-lot informed trade makes exactly the same choice as a 200-lot one.

REACH = (strike/spot - 1) / implied move, where implied move = IV * sqrt(dte/365).
That expresses strike distance in the units the market itself prices, so a
volatile name and a quiet one are comparable. [[reach-w-frozen]] has this at
AUC 0.304 as a frozen feature; this is the per-case MAXIMUM, which is new.

  A  max reach any call strike was touched at (pure choice, no volume)
  B  count of distinct call strikes touched beyond 1.0 implied move
  C  max reach, restricted to strikes touched on ONLY ONE session (isolated
     choice - nobody else came back to it)

Clean arms only. Planted harness. Max-stat over the three.
"""
import csv, random, bisect, math
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
TOUCH=defaultdict(set)      # (case,expiry,strike) -> sessions touched
REACH={}; GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); v=f(r["volume"])
    if sb is None or not (1<=sb<=20): continue
    if not v or v<=0: continue                      # touched at all, that is all
    m=f(r["moneyness"]); iv=f(r["imp_volatility"]); dte=f(r["dte"])
    if m is None or m<=0 or not iv or iv<=0 or not dte or dte<=0: continue
    im=iv*math.sqrt(dte/365.0)
    if im<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    key=(k,r["expiry"],f(r["strike"]))
    TOUCH[key].add(int(sb))
    REACH[key]=(m-1.0)/im
A={}; B={}; Cc={}
tmp=defaultdict(list)
for key,days in TOUCH.items(): tmp[key[0]].append((REACH[key],len(days)))
for k,v in tmp.items():
    if len(v)<5: continue
    A[k]=max(x[0] for x in v)
    B[k]=float(sum(1 for x in v if x[0]>=1.0))
    iso=[x[0] for x in v if x[1]==1]
    if iso: Cc[k]=max(iso)
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
ks=list(A)
print("  %d cases with >=5 touched call strikes; base UP>=+3%% = %.1f%%"
      % (len(ks),100*len([k for k in ks if k in UP])/len(ks)))
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R=4000,seed=257):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<20 or len(w)<20: print("  %-50s too few"%lab); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-50s AUC %.4f  p %.4f  (n %d/%d)" % (lab,a,hi/R,len(u),len(w)))
    return a
print()
print("  HARNESS")
one({k:(1.0 if k in UP else 0.0) for k in ks},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in ks},"PLANTED null")
print()
r=[one(A,"A  max reach touched (implied moves)"),
   one(B,"B  count of strikes beyond 1.0 implied move"),
   one(Cc,"C  max reach among SINGLE-SESSION strikes")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in ks]
random.seed(263); worse=0
for _ in range(1200):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(ks)}
    m=0.0
    for V in (A,B,Cc):
        kk=[k for k in V]
        a=[V[k] for k in kk if u.get(k)]; b=[V[k] for k in kk if not u.get(k)]
        if len(a)>19 and len(b)>19: m=max(m,abs(auc(a,b)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the three: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1200))
