"""A THIN SPOOR: A SMALL POSITION AT A STRIKE THAT WAS DEAD.

The user, 2026-11-10: "spoor is very thin".

Every measure tonight had the near-money mass in the denominator, or a
threshold sized for institutions. My own 'awakening' test demanded a far strike
reach OI >= 50. If the spoor is 12 contracts at a strike showing zero, none of
that can see it.

So: NO denominator, NO share. Count the EVENTS - a far-OTM strike whose open
interest was essentially zero and which now holds a small position. Thin bands,
deliberately:

    dead      prior OI <= 2
    thin      the new position is in [lo, hi] contracts, small by design
    far       >= 10% OTM

Counted per case. Clean arms only (UP vs DOWN inside EARN_GAP_*), because
EARN_QUIET makes activity a label proxy. Planted harness, max-stat over the
bands tried.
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
    if sb is None or not (1<=sb<=20) or m is None or m<=0 or oi is None or oi<0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    OI[(k,r["contract"])][int(sb)]=oi; MON[(k,r["contract"])]=m-1.0
by=defaultdict(list)
for (k,c),s in OI.items(): by[k].append((c,s))
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
def count(lo,hi,far=0.10,dead=2.0):
    out={}
    for k,items in by.items():
        n=0
        for c,s in items:
            if MON.get((k,c),0.0) < far: continue
            ss=sorted(s)
            if len(ss)<2: continue
            early=s[ss[-1]]; late=s[ss[0]]
            if early>dead: continue                 # must have been DEAD
            gain=late-early
            if lo<=gain<=hi: n+=1
        out[k]=float(n)
    return out
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R=4000,seed=197):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<20 or len(w)<20: print("  %-44s too few"%lab); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-44s AUC %.4f  p %.4f" % (lab,a,hi/R))
    return a
anyk=list(by)
print("  clean arms: %d cases, %d UP / %d DOWN" % (len(anyk),len([k for k in anyk if k in UP]),len([k for k in anyk if k not in UP])))
print()
print("  HARNESS")
one({k:(1.0 if k in UP else 0.0) for k in anyk},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in anyk},"PLANTED null")
print()
print("  DEAD FAR STRIKE TAKES ON A SMALL POSITION — count per case")
bands=[(1,10),(5,25),(10,50),(1,50),(25,100)]
res=[]; store=[]
for lo,hi in bands:
    V=count(lo,hi)
    nz=sum(1 for x in V.values() if x>0)
    r=one(V,"gain %3d-%3d contracts (fires in %4d cases)" % (lo,hi,nz))
    res.append(r); store.append(V)
best=max(abs(x-0.5) for x in res)
L=[1 if k in UP else 0 for k in anyk]
random.seed(199); worse=0
for _ in range(1200):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(anyk)}
    m=0.0
    for V in store:
        kk=[k for k in V]
        a=[V[k] for k in kk if u.get(k)]; b=[V[k] for k in kk if not u.get(k)]
        if len(a)>19 and len(b)>19: m=max(m,abs(auc(a,b)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the %d bands: best |AUC-0.5| = %.4f, p %.4f" % (len(bands),best,worse/1200))
