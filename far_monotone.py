"""MONOTONE ESCALATION IN THE THIN FAR STRIKES, NOISE NEAR THE MONEY.

The user, 2026-11-10: "closer to price go 10-12-8-15-6-4 and farther ITM
(thinner) but go 1-1-3-5-12 contracts".

So the claim is about SHAPE, not level or ratio. Near the money the sequence is
noise; far out, thin and rising monotonically into the event. A two-window
growth ratio throws that away - 1-1-3-5-12 and 1-12-1-1-5 give the same ratio.
This measures the TREND of the per-session series, and the DIFFERENCE between
the far trend and the near trend, so a case where everything rises together
scores zero.

    far   >= 10% OTM calls      near  0-10% OTM calls
    series = total volume per session, sessions_before 1..10, ordered so that
             later in the series = closer to the anchor
    trend  = Kendall tau against time (so +1 is perfectly monotone rising)

PRE-COMMITTED, three metrics, max-stat across them:
  A  tau_far                          far-OTM volume rises into the event
  B  tau_far - tau_near               it rises FASTER than near-money
  C  strictly-rising step fraction in the far series
Harness carries a planted positive and a planted null.
"""
import csv, random, bisect
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
S=defaultdict(float)      # (case, band, session) -> volume
GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C": continue
    sb=f(r["sessions_before"]); v=f(r["volume"]); m=f(r["moneyness"])
    if sb is None or not (1<=sb<=10) or not v or v<=0 or m is None or m<=0: continue
    otm=m-1.0
    if otm>=0.10: band="far"
    elif otm>=0.0: band="near"
    else: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    S[(k,band,int(sb))]+=v
def tau(seq):
    """Kendall tau of value against position; seq is ordered EARLY -> LATE."""
    n=len(seq)
    if n<4: return None
    c=d=0
    for i in range(n):
        for j in range(i+1,n):
            if seq[j]>seq[i]: c+=1
            elif seq[j]<seq[i]: d+=1
    tot=c+d
    return (c-d)/tot if tot else 0.0
def rising(seq):
    if len(seq)<4: return None
    up=sum(1 for i in range(len(seq)-1) if seq[i+1]>seq[i])
    return up/(len(seq)-1)
A={}; B={}; Cc={}
for k in GAP:
    # sessions 10..1 = early..late
    far=[S.get((k,"far",s),0.0) for s in range(10,0,-1)]
    near=[S.get((k,"near",s),0.0) for s in range(10,0,-1)]
    if sum(1 for x in far if x>0)<4: continue
    if sum(1 for x in near if x>0)<4: continue
    tf=tau(far); tn=tau(near); rf=rising(far)
    if tf is None or tn is None: continue
    A[k]=tf; B[k]=tf-tn; Cc[k]=rf
ks=list(A)
UP={k for k in ks if GAP[k] is not None and GAP[k]>=3}
print("  %d cases with >=4 active sessions in BOTH bands" % len(ks))
print("  base rate UP>=+3%% = %.1f%%" % (100*len(UP)/len(ks)))
def auc(up,nu):
    up=sorted(up); tot=0.0
    for b in nu:
        lo=bisect.bisect_left(up,b); hi=bisect.bisect_right(up,b)
        tot+=(len(up)-hi)+0.5*(hi-lo)
    return tot/(len(up)*len(nu))
def test(V,lab,R=4000,seed=109):
    kk=[k for k in V if V[k] is not None]
    up=[V[k] for k in kk if k in UP]; nu=[V[k] for k in kk if k not in UP]
    a=auc(up,nu); pool=up+nu; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(up)],sh[len(up):])>=a: hi+=1
    print("  %-46s AUC %.4f  p %.4f" % (lab,a,hi/R))
    return a
print()
print("  HARNESS")
test({k:(1.0 if k in UP else 0.0) for k in ks},"PLANTED positive")
test({k:random.Random(hash(k)%99991).gauss(0,1) for k in ks},"PLANTED null")
print()
print("  THE THREE PRE-COMMITTED METRICS")
r=[test(A,"A  tau_far  (far-OTM volume rises into event)"),
   test(B,"B  tau_far - tau_near  (the differential)"),
   test(Cc,"C  rising-step fraction, far series")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in ks]
random.seed(113); worse=0
for _ in range(1500):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(ks)}
    m=0.0
    for V in (A,B,Cc):
        kk=[k for k in V if V[k] is not None]
        up=[V[k] for k in kk if u[k]]; nu=[V[k] for k in kk if not u[k]]
        if up and nu: m=max(m,abs(auc(up,nu)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the three: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1500))
print()
# what the shape actually looks like, UP vs not - the user's own example
import statistics as st
for lab,grp in (("UP cases",[k for k in ks if k in UP]),("non-UP",[k for k in ks if k not in UP])):
    far=[0.0]*10; near=[0.0]*10; n=0
    for k in grp:
        ff=[S.get((k,"far",s),0.0) for s in range(10,0,-1)]
        nn=[S.get((k,"near",s),0.0) for s in range(10,0,-1)]
        sf=sum(ff); sn=sum(nn)
        if sf<=0 or sn<=0: continue
        for i in range(10):
            far[i]+=ff[i]/sf; near[i]+=nn[i]/sn
        n+=1
    print("  %-9s mean share of each band's volume by session (T-10 -> T-1), n=%d" % (lab,n))
    print("    far  %s" % " ".join("%4.2f"%(x/n) for x in far))
    print("    near %s" % " ".join("%4.2f"%(x/n) for x in near))
