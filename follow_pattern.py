"""DIRECTION FROM THE FOLLOW-ON FLOW, NOT THE ORIGINAL ORDER.

The user, 2026-11-10: "we may even derive direction from the followers pattern".

The original order signs only sometimes, and one order is one observation. But
the flow AT THAT SAME CONTRACT in the sessions AFTER it is many observations,
and the panel carries bid_volume / ask_volume per contract-day. So:

    TRIGGER   the earliest session where a far-OTM (>=10%) call contract takes
              a positive OI build of at least 20 contracts
    FOLLOW    every subsequent PRE-ANCHOR session at that same contract
    SIGNAL    ask_volume / (ask_volume + bid_volume) over the follow window -
              are the followers LIFTING offers or hitting bids?

Nothing here needs tick data. Clean arms only (UP vs DOWN inside EARN_GAP_*),
because EARN_QUIET makes activity a label proxy. Planted harness, max-stat over
the metrics tried.
"""
import csv, random, bisect, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
REC=defaultdict(dict)   # (case,contract) -> sb -> (oi, ask, bid, vol)
MON={}; GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    REC[(k,r["contract"])][int(sb)]=(f(r["open_interest"]),f(r["ask_volume"]),
                                     f(r["bid_volume"]),f(r["volume"]))
    MON[(k,r["contract"])]=m-1.0
# coverage check first
tot=sum(len(v) for v in REC.values())
signed=sum(1 for v in REC.values() for d in v.values() if d[1] is not None and d[2] is not None and (d[1] or 0)+(d[2] or 0)>0)
print("  contract-days: %d, of which SIGNED (ask+bid>0): %d (%.0f%%)" % (tot,signed,100*signed/tot))
by=defaultdict(list)
for (k,c),v in REC.items(): by[k].append((c,v))
A={}; B={}; N={}
for k,items in by.items():
    trig=None
    for c,v in items:
        if MON[(k,c)]<0.10: continue
        ss=sorted(v, reverse=True)          # earliest first (largest sb)
        for i in range(len(ss)-1):
            e=v[ss[i]][0]; l=v[ss[i+1]][0]
            if e is None or l is None or e<=0: continue
            if l-e>=20:
                if trig is None or ss[i]>trig[1]: trig=(c,ss[i])
                break
    if trig is None: continue
    c,sb_t=trig
    v=REC[(k,c)]
    ask=bid=0.0; n=0
    for sb,(oi,a,b,vol) in v.items():
        if sb>=sb_t: continue               # strictly AFTER the trigger
        if a is None or b is None: continue
        ask+=a or 0.0; bid+=b or 0.0; n+=1
    if n<1 or (ask+bid)<=0: continue
    A[k]=ask/(ask+bid)
    N[k]=float(n)
    # and the original session's own signing, for comparison
    d0=v.get(sb_t)
    if d0 and d0[1] is not None and d0[2] is not None and (d0[1] or 0)+(d0[2] or 0)>0:
        B[k]=(d0[1] or 0)/((d0[1] or 0)+(d0[2] or 0))
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R=4000,seed=211):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<20 or len(w)<20: print("  %-46s too few (%d/%d)"%(lab,len(u),len(w))); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-46s AUC %.4f  p %.4f  (n %d UP / %d DOWN)" % (lab,a,hi/R,len(u),len(w)))
    return a
print("  cases with a far-OTM trigger build and signed follow-on flow: %d" % len(A))
print()
print("  HARNESS")
anyk=list(A)
one({k:(1.0 if k in UP else 0.0) for k in anyk},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in anyk},"PLANTED null")
print()
r=[one(A,"FOLLOW-ON ask share at the triggered contract"),
   one(B,"the TRIGGER session's own ask share"),
   one(N,"how many follow-on sessions (control: activity)")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in anyk]
random.seed(223); worse=0
for _ in range(1200):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(anyk)}
    m=0.0
    for V in (A,B,N):
        kk=[k for k in V]
        a=[V[k] for k in kk if u.get(k)]; b=[V[k] for k in kk if not u.get(k)]
        if len(a)>19 and len(b)>19: m=max(m,abs(auc(a,b)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the three: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1200))
