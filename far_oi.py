"""NOT VOLUME — POSITIONS BUILT AND DORMANCY BROKEN AT FAR STRIKES.

The user, 2026-11-10: "volume may be veery thin at far OTM, we are not about
volume here".

Correct, and it invalidates the four volume constructions as a test of the
idea. At 15-25% OTM the sequence is 1-1-3-5-12 contracts: any SHARE-OF-VOLUME
measure is swamped by the near-money mass, so a real far-OTM build cannot move
it. What matters there is not how much traded but THAT A POSITION WAS CREATED
where none existed.

Two measures that do not depend on volume share:
  OI BUILD   dOI = OI(next session) - OI(this session) at far strikes. A
             position, not churn.
  AWAKENING  a far strike whose open interest was ~0 and is no longer. The
             dormant strike coming alive, counted per case.

OI <= 0 IS MISSING DATA, NOT ZERO. 22% of rows carry it and taking it literally
invents enormous builds. Such rows are dropped, never read as a build.

PRE-COMMITTED, four metrics, max-stat across them:
  A  far-OTM dOI summed, as a share of ALL call dOI
  B  count of far strikes that woke up (prior OI < 10, later OI >= 50)
  C  largest single far-OTM dOI, divided by that contract's prior OI
  D  far-OTM dOI summed, divided by the case's own total call OI at T-10
Harness: planted positive and planted null.
"""
import csv, random, bisect, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
OI=defaultdict(dict)       # (case, contract) -> {sessions_before: oi}
MON={}                     # (case, contract) -> otm fraction (latest seen)
GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"]); oi=f(r["open_interest"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0: continue
    if oi is None or oi<=0: continue          # OI<=0 is MISSING, never zero
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    c=r["contract"]
    OI[(k,c)][int(sb)]=oi
    MON[(k,c)]=m-1.0
# build dOI per contract: OI at the LATER session minus OI at the EARLIER one
# (sessions_before counts DOWN toward the anchor, so smaller sb = later)
A={}; B={}; Cc={}; D={}
bycase=defaultdict(list)
for (k,c),ser in OI.items(): bycase[k].append((c,ser))
for k,items in bycase.items():
    tot_d=0.0; far_d=0.0; wake=0; best=0.0; base_oi=0.0
    for c,ser in items:
        ss=sorted(ser)                         # ascending sb = late -> early
        if len(ss)<2: continue
        late=ser[ss[0]]; early=ser[ss[-1]]
        d=late-early
        tot_d+=max(d,0.0)
        if ss[-1]>=8: base_oi+=early
        if MON[(k,c)]>=0.10:
            if d>0: far_d+=d
            if early<10 and late>=50: wake+=1
            if early>0: best=max(best,d/early)
    if tot_d<=0: continue
    A[k]=far_d/tot_d
    B[k]=float(wake)
    Cc[k]=best
    D[k]=far_d/base_oi if base_oi>0 else None
D={k:v for k,v in D.items() if v is not None}
ks=list(A)
UP={k for k in ks if GAP[k] is not None and GAP[k]>=3}
print("  %d cases with a computable call OI build; base UP>=+3%% = %.1f%%" % (len(ks),100*len(UP)/len(ks)))
print("  far strikes that woke up: median %d per case, max %d" % (st.median(B.values()) if B else 0,max(B.values()) if B else 0))
def auc(up,nu):
    up=sorted(up); t=0.0
    for b in nu:
        lo=bisect.bisect_left(up,b); hi=bisect.bisect_right(up,b)
        t+=(len(up)-hi)+0.5*(hi-lo)
    return t/(len(up)*len(nu))
def test(V,lab,R=4000,seed=131):
    kk=[k for k in V]
    up=[V[k] for k in kk if k in UP]; nu=[V[k] for k in kk if k not in UP]
    if len(up)<5 or len(nu)<5: print("  %-48s too few"%lab); return 0.5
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
print("  THE FOUR PRE-COMMITTED METRICS")
r=[test(A,"A  far-OTM dOI as a share of all call dOI"),
   test(B,"B  count of far strikes that WOKE UP"),
   test(Cc,"C  largest far dOI / that contract's prior OI"),
   test(D,"D  far dOI / the case's own call OI at T-10+")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in ks]
random.seed(137); worse=0
for _ in range(1500):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(ks)}
    m=0.0
    for V in (A,B,Cc,D):
        kk=[k for k in V]
        up=[V[k] for k in kk if u.get(k)]; nu=[V[k] for k in kk if not u.get(k)]
        if len(up)>4 and len(nu)>4: m=max(m,abs(auc(up,nu)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the four: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1500))
