"""DOES FAR-OTM CALL VOLUME ACCELERATE FASTER THAN NEAR-MONEY INTO THE EVENT?

The user, 2026-11-10: "There are many more institutional call buying, so make
sure we measure correctly" and "may be farther OTM grow at faster rate?"

Both points bear on the same defect. The LEVEL of far-OTM volume is set by
institutional mass, so a small informed addition cannot move it - which is why
the four level metrics came back AUC 0.49-0.52. A GROWTH RATIO divides the
baseline out: each case is compared only with itself, and the far band is
compared only with its own near band, so a busy name and a quiet name are on
the same scale.

    far   = call contract-days at >= 10% OTM
    near  = call contract-days at 0-10% OTM
    LATE  = sessions_before 1-3     (the run-up)
    EARLY = sessions_before 6-20    (that case's own baseline)

    growth_far  = LATE_far  / EARLY_far
    growth_near = LATE_near / EARLY_near
    signal      = growth_far / growth_near      <- the differential

PRE-COMMITTED, three metrics, max-stat across them:
  A  growth_far / growth_near
  B  far share of volume LATE minus far share EARLY
  C  growth_far alone (to see whether any differential is just overall ramp)
Harness carries a planted positive and a planted null.
"""
import csv, random, bisect
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
W=defaultdict(float)     # (case, band, window) -> volume
GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C": continue
    sb=f(r["sessions_before"])
    v=f(r["volume"]); m=f(r["moneyness"])
    if sb is None or not v or v<=0 or m is None or m<=0: continue
    if 1<=sb<=3: win="LATE"
    elif 6<=sb<=20: win="EARLY"
    else: continue
    otm=m-1.0
    if otm>=0.10: band="far"
    elif otm>=0.0: band="near"
    else: continue                       # ITM excluded: not leverage buying
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    W[(k,band,win)]+=v
cases=[]
for k in GAP:
    ef=W[(k,"far","EARLY")]; en=W[(k,"near","EARLY")]
    lf=W[(k,"far","LATE")];  ln=W[(k,"near","LATE")]
    if ef<=0 or en<=0 or (lf+ln)<=0: continue        # need a baseline in both bands
    cases.append((k,ef,en,lf,ln))
UP={k for k,_,_,_,_ in cases if GAP[k] is not None and GAP[k]>=3}
ks=[k for k,_,_,_,_ in cases]
print("  %d cases with volume in BOTH bands in the early window" % len(cases))
print("  base rate UP>=+3%% = %.1f%%" % (100*len(UP)/len(ks)))
A={}; B={}; Cc={}
for k,ef,en,lf,ln in cases:
    gf=lf/ef; gn=ln/en
    A[k]=gf/gn if gn>0 else None
    B[k]=(lf/(lf+ln))-(ef/(ef+en))
    Cc[k]=gf
A={k:v for k,v in A.items() if v is not None}
def auc(up,nu):
    up=sorted(up); tot=0.0
    for b in nu:
        lo=bisect.bisect_left(up,b); hi=bisect.bisect_right(up,b)
        tot+=(len(up)-hi)+0.5*(hi-lo)
    return tot/(len(up)*len(nu))
def test(V,lab,R=4000,seed=103):
    kk=[k for k in V]
    up=[V[k] for k in kk if k in UP]; nu=[V[k] for k in kk if k not in UP]
    a=auc(up,nu); pool=up+nu; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(up)],sh[len(up):])>=a: hi+=1
    print("  %-48s AUC %.4f  p %.4f  (n %d/%d)" % (lab,a,hi/R,len(up),len(nu)))
    return a
print()
print("  HARNESS")
test({k:(1.0 if k in UP else 0.0) for k in ks},"PLANTED positive")
test({k:random.Random(hash(k)%99991).gauss(0,1) for k in ks},"PLANTED null")
print()
print("  THE THREE PRE-COMMITTED METRICS")
r=[test(A,"A  growth_far / growth_near  (the differential)"),
   test(B,"B  far share LATE minus far share EARLY"),
   test(Cc,"C  growth_far alone")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in ks]
random.seed(107); worse=0
for _ in range(1500):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(ks)}
    m=0.0
    for V in (A,B,Cc):
        kk=[k for k in V]
        up=[V[k] for k in kk if u[k]]; nu=[V[k] for k in kk if not u[k]]
        if up and nu: m=max(m,abs(auc(up,nu)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the three: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1500))
