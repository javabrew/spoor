"""IS THE SPOOR MORE VISIBLE FAR OTM? Concentration, isolation, and IV paid.

The user, 2026-11-10: "spoor presence in farther OTM may be more pronounced in
some way you could measure".

Size out there is dead (15 constructions). What has NOT been measured is the
SHAPE of the far build and the PRICE paid for it:

  CONCENTRATION  one far strike lighting up is one actor; the whole wing rising
                 together is the crowd. Max single-strike share of the far dOI.
  ISOLATION      a far strike that builds while its NEIGHBOURS do not.
  IV PAID        did far-OTM implied vol rise MORE than near-money IV into the
                 event? Someone lifting thin far offers pays up, and that shows
                 in IV, not in volume.

Clean arms only (UP vs DOWN inside EARN_GAP_*), because EARN_QUIET makes
activity a label proxy. Planted harness. Max-stat over the three.

This is roughly the 18th construction tried today; the session-wide
multiple-testing burden is already large and is stated with the result.
"""
import csv, random, bisect, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
OI=defaultdict(dict); IV=defaultdict(dict); MON={}; GAP={}
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"]); c=r["contract"]
    MON[(k,c)]=m-1.0
    oi=f(r["open_interest"])
    if oi is not None and oi>0: OI[(k,c)][int(sb)]=oi
    iv=f(r["imp_volatility"])
    if iv is not None and iv>0: IV[(k,c)][int(sb)]=iv
by=defaultdict(list)
for (k,c) in set(list(OI)+list(IV)): by[k].append(c)
FAR=0.10
A={}; B={}; Cc={}
for k,cons in by.items():
    fd=[]; nb=0
    ivf_l=[]; ivf_e=[]; ivn_l=[]; ivn_e=[]
    for c in cons:
        far = MON.get((k,c),0.0)>=FAR
        s=OI.get((k,c),{})
        if len(s)>=2:
            ss=sorted(s); d=s[ss[0]]-s[ss[-1]]
            if far and d>0: fd.append(d)
            if (not far) and MON.get((k,c),0)>=0 and d>0: nb+=1
        v=IV.get((k,c),{})
        if len(v)>=2:
            vs=sorted(v)
            late=v[vs[0]]; early=v[vs[-1]]
            if far: ivf_l.append(late); ivf_e.append(early)
            elif MON.get((k,c),0)>=0: ivn_l.append(late); ivn_e.append(early)
    if fd and sum(fd)>0:
        A[k]=max(fd)/sum(fd)                      # concentration of the far build
        B[k]=float(len(fd))                       # breadth of the far build
    if ivf_l and ivf_e and ivn_l and ivn_e:
        df=st.mean(ivf_l)-st.mean(ivf_e)
        dn=st.mean(ivn_l)-st.mean(ivn_e)
        Cc[k]=df-dn                               # far IV rise minus near IV rise
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
def auc(u,v):
    u=sorted(u); t=0.0
    for b in v:
        lo=bisect.bisect_left(u,b); hi=bisect.bisect_right(u,b)
        t+=(len(u)-hi)+0.5*(hi-lo)
    return t/(len(u)*len(v))
def one(V,lab,R=4000,seed=179):
    kk=[k for k in V]
    u=[V[k] for k in kk if k in UP]; w=[V[k] for k in kk if k not in UP]
    if len(u)<20 or len(w)<20: print("  %-46s too few (%d/%d)"%(lab,len(u),len(w))); return 0.5
    a=auc(u,w); pool=u+w; random.seed(seed); hi=0
    for _ in range(R):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(u)],sh[len(u):])>=a: hi+=1
    print("  %-46s AUC %.4f  p %.4f  (n %d UP / %d DOWN)" % (lab,a,hi/R,len(u),len(w)))
    return a
anyk=list(by)
print("  clean arms: %d cases" % len(anyk))
print()
print("  HARNESS")
one({k:(1.0 if k in UP else 0.0) for k in anyk},"PLANTED positive")
one({k:random.Random(hash(k)%99991).gauss(0,1) for k in anyk},"PLANTED null")
print()
res=[one(A,"A  concentration of the far OI build (max/sum)"),
     one(B,"B  breadth: how many far strikes built"),
     one(Cc,"C  far IV rise MINUS near-money IV rise")]
best=max(abs(x-0.5) for x in res)
L=[1 if k in UP else 0 for k in anyk]
random.seed(181); worse=0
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
