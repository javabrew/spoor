"""FAR-OTM POSITION BUILD, SWEPT OVER THE 'FAR' THRESHOLD — CLEAN ARMS ONLY.

The user, 2026-11-10: "far starts at 5% maybe" / "or 10", and "some ratio of
positions farther OTM vs closer to ATM possibly growth".

Scored UP vs DOWN WITHIN THE GAPPED ARMS ONLY. The EARN_QUIET arm is excluded
because it carries 1.85x less call volume than the gapped arms, so including it
lets any activity-correlated metric predict the label by construction - which
is what produced p=0.0033 on the full panel and p=0.063 here.

Both arms are big movers, so activity is matched by design and the only
question left is DIRECTION.

Swept: far threshold 5 / 10 / 15 / 20%. Two metrics:
  C  largest far dOI divided by that contract's own prior OI
  R  far OI / near OI at T-1, divided by the same ratio early (the GROWTH of
     the far-vs-near position ratio - the user's "possibly growth")
Eight combinations, ONE max-stat over all eight. Harness planted.
"""
import csv, random, bisect
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
OI=defaultdict(dict); MON={}; GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"]); oi=f(r["open_interest"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0 or oi is None or oi<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    OI[(k,r["contract"])][int(sb)]=oi; MON[(k,r["contract"])]=m-1.0
by=defaultdict(list)
for (k,c),s in OI.items(): by[k].append((c,s))
def build(thr):
    C={}; R={}
    for k,items in by.items():
        best=0.0; nd=0; lf=ln=ef=en=0.0
        for c,s in items:
            ss=sorted(s)
            if len(ss)<2: continue
            nd+=1
            late=s[ss[0]]; early=s[ss[-1]]; d=late-early
            far = MON[(k,c)]>=thr
            if far:
                if early>0: best=max(best,d/early)
                lf+=late; ef+=early
            elif MON[(k,c)]>=0.0:
                ln+=late; en+=early
        if nd<2: continue
        C[k]=best
        if en>0 and ln>0 and ef>=0:
            r_late=lf/ln; r_early=(ef/en) if en>0 else None
            if r_early and r_early>0: R[k]=r_late/r_early
    return C,R
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
UPall={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
def one(V,lab,R=4000,seed=167):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UPall]; w=[V[k] for k in kk if k not in UPall]
    if len(u)<20 or len(w)<20: print("  %-44s too few"%lab); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-44s AUC %.4f  p %.4f  (n %d UP / %d DOWN)" % (lab,a,hi/R,len(u),len(w)))
    return a
anyk=list(by)
print("  gapped arms only: %d cases" % len(anyk))
print()
print("  HARNESS")
one({k:(1.0 if k in UPall else 0.0) for k in anyk},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in anyk},"PLANTED null")
print()
res=[]; store=[]
for thr in (0.05,0.10,0.15,0.20):
    C,R=build(thr)
    res.append(one(C,"C  far>=%2.0f%%  largest far dOI / prior OI" % (100*thr)))
    store.append(C)
    res.append(one(R,"R  far>=%2.0f%%  growth of far/near OI ratio" % (100*thr)))
    store.append(R)
best=max(abs(x-0.5) for x in res)
L=[1 if k in UPall else 0 for k in anyk]
random.seed(173); worse=0
for _ in range(1200):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(anyk)}
    m=0.0
    for V in store:
        kk=[k for k in V]
        a=[V[k] for k in kk if u.get(k)]; b=[V[k] for k in kk if not u.get(k)]
        if len(a)>19 and len(b)>19: m=max(m,abs(auc(a,b)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over all 8: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1200))
