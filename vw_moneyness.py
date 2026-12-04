"""IS CALL VOLUME CENTRED FURTHER OTM IN THE UP CASES?

The user, 2026-11-10: "The UPs where share of farther OTM calls is bigger
proportionally to volume or some metrics you concoct".

So the measure is where the MASS of call volume sits in moneyness, not whether
a particular strike traded. On panel_sched.csv: 2,209 cases, pre-anchor
sessions only, daily volume - no tick data, no leans.

moneyness in this panel is strike/spot, so (moneyness - 1) is the OTM fraction.

PRE-COMMITTED to four metrics, scored with a max-stat correction across them so
the best of four is not read as if it were the only one tried:
  A  volume-weighted mean OTM fraction
  B  share of call volume at >= 10% OTM
  C  share of call volume at >= 20% OTM
  D  A, but normalised by the case's own unweighted mean OTM (so a name whose
     whole chain is far OTM does not score high for that reason alone)
Harness carries a planted positive and a planted null.
"""
import csv, random, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
num=defaultdict(float); den=defaultdict(float)
far10=defaultdict(float); far20=defaultdict(float)
msum=defaultdict(float); mcnt=defaultdict(float)
GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C": continue
    sb=f(r["sessions_before"])
    if sb is None or sb<1: continue
    v=f(r["volume"])
    if not v or v<=0: continue
    m=f(r["moneyness"])
    if m is None or m<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    otm=m-1.0
    num[k]+=otm*v; den[k]+=v
    if otm>=0.10: far10[k]+=v
    if otm>=0.20: far20[k]+=v
    msum[k]+=otm; mcnt[k]+=1
cases=[k for k in den if den[k]>0 and mcnt[k]>=5]
UP={k for k in cases if GAP[k] is not None and GAP[k]>=3}
print("  %d cases with >=5 call contract-days of volume; base UP>=+3%% = %.1f%%"
      % (len(cases),100*len(UP)/len(cases)))
A={k:num[k]/den[k] for k in cases}
Bm={k:far10[k]/den[k] for k in cases}
Cm={k:far20[k]/den[k] for k in cases}
Dm={k:(num[k]/den[k])-(msum[k]/mcnt[k]) for k in cases}
def auc(up,nu):
    up=sorted(up); import bisect
    tot=0.0
    for b in nu:
        lo=bisect.bisect_left(up,b); hi=bisect.bisect_right(up,b)
        tot += (len(up)-hi) + 0.5*(hi-lo)
    return tot/(len(up)*len(nu))
def test(vals,lab,seed=97,R=4000):
    up=[vals[k] for k in cases if k in UP]; nu=[vals[k] for k in cases if k not in UP]
    a=auc(up,nu); pool=up+nu; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(up)],sh[len(up):])>=a: hi+=1
    print("  %-46s AUC %.4f   p %.4f" % (lab,a,hi/R))
    return a
print()
print("  HARNESS")
test({k:(1.0 if k in UP else 0.0) for k in cases},"PLANTED positive")
test({k:random.Random(hash(k)%99991).gauss(0,1) for k in cases},"PLANTED null")
print()
print("  THE FOUR PRE-COMMITTED METRICS")
res=[]
res.append(test(A,"A  volume-weighted mean OTM fraction"))
res.append(test(Bm,"B  share of call volume >=10% OTM"))
res.append(test(Cm,"C  share of call volume >=20% OTM"))
res.append(test(Dm,"D  A minus the case's unweighted mean OTM"))
# max-stat across the four
best=max(abs(x-0.5) for x in res)
random.seed(101); worse=0
L=[1 if k in UP else 0 for k in cases]
for _ in range(2000):
    sh=random.sample(L,len(L))
    u={k:sh[i] for i,k in enumerate(cases)}
    m=0.0
    for V in (A,Bm,Cm,Dm):
        up=[V[k] for k in cases if u[k]]; nu=[V[k] for k in cases if not u[k]]
        m=max(m,abs(auc(up,nu)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the four metrics: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/2000))
