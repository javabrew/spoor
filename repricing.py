"""DID THE CONTRACT GET MORE EXPENSIVE SINCE THE BUILD? Repricing as confirmation.

The user, 2026-11-10: "On promising trades, we would be typically late, it
should be more expensive for us to enter, maybe just this will help".

The idea: being late is unavoidable, so turn its cost into the signal. If the
specific contract that saw the build has REPRICED UPWARD since - beyond what
the stock's own move explains - then others are paying up for it, and that is
confirmation the build meant something.

Isolating the option's own repricing from the underlying is the whole problem: a
call rises when the stock rises. Three ways, pre-committed:
  A  the contract's IMPLIED VOL change from the trigger session to the last
     pre-anchor session (the cleanest - IV strips out the stock's move)
  B  the contract's price ratio, divided by the stock's price ratio over the
     same window (relative appreciation)
  C  the contract's raw price ratio (the naive version, for contrast - it
     should look best and mean least, because it contains the stock's move)

TRIGGER = earliest far-OTM (>=10%) call contract taking an OI build of >=20.
Clean arms only. Planted harness. Max-stat over the three.
"""
import csv, random, bisect, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
REC=defaultdict(dict); MON={}; GAP={}; SPOT=defaultdict(dict)
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"]); sbi=int(sb)
    REC[(k,r["contract"])][sbi]=(f(r["open_interest"]),f(r["close"]),f(r["imp_volatility"]))
    MON[(k,r["contract"])]=m-1.0
    sp=f(r["spot"])
    if sp and sp>0: SPOT[k][sbi]=sp
by=defaultdict(list)
for (k,c),v in REC.items(): by[k].append((c,v))
A={}; B={}; Cc={}
for k,items in by.items():
    trig=None
    for c,v in items:
        if MON[(k,c)]<0.10: continue
        ss=sorted(v, reverse=True)
        for i in range(len(ss)-1):
            e=v[ss[i]][0]; l=v[ss[i+1]][0]
            if e is None or l is None or e<=0: continue
            if l-e>=20:
                if trig is None or ss[i]>trig[1]: trig=(c,ss[i])
                break
    if trig is None: continue
    c,sb_t=trig; v=REC[(k,c)]
    after=[s for s in v if s<sb_t]
    if not after: continue
    sb_l=min(after)
    oi_t,px_t,iv_t=v[sb_t]; oi_l,px_l,iv_l=v[sb_l]
    if iv_t and iv_l and iv_t>0: A[k]=iv_l-iv_t
    s_t=SPOT[k].get(sb_t); s_l=SPOT[k].get(sb_l)
    if px_t and px_l and px_t>0:
        Cc[k]=px_l/px_t
        if s_t and s_l and s_t>0: B[k]=(px_l/px_t)/(s_l/s_t)
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R=4000,seed=227):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<20 or len(w)<20: print("  %-50s too few (%d/%d)"%(lab,len(u),len(w))); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-50s AUC %.4f  p %.4f  (n %d/%d)" % (lab,a,hi/R,len(u),len(w)))
    return a
anyk=list(Cc)
print("  cases with a far-OTM trigger and a priced path after it: %d" % len(anyk))
print()
print("  HARNESS")
one({k:(1.0 if k in UP else 0.0) for k in anyk},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in anyk},"PLANTED null")
print()
r=[one(A,"A  the contract's own IV change since the build"),
   one(B,"B  price ratio / stock ratio (relative repricing)"),
   one(Cc,"C  raw price ratio (contains the stock's move)")]
best=max(abs(x-0.5) for x in r)
L=[1 if k in UP else 0 for k in anyk]
random.seed(229); worse=0
for _ in range(1200):
    sh=random.sample(L,len(L)); u={k:sh[i] for i,k in enumerate(anyk)}
    m=0.0
    for V in (A,B,Cc):
        kk=[k for k in V]
        a=[V[k] for k in kk if u.get(k)]; b=[V[k] for k in kk if not u.get(k)]
        if len(a)>19 and len(b)>19: m=max(m,abs(auc(a,b)-0.5))
    if m>=best: worse+=1
print()
print("  MAX-STAT over the three: best |AUC-0.5| = %.4f, p %.4f" % (best,worse/1200))
