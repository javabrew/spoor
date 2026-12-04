"""FAR-OTM CALL VERTICALS AT QUIET (not dead) STRIKES — panel, 20 sessions.

The user, 2026-11-10: "Check the panel first but you don't need completely
dormant".

So instead of requiring a virgin strike, require the day's volume to be LARGE
RELATIVE TO THAT STRIKE'S OWN PRIOR HISTORY. If a strike has traded 30
contracts in three weeks and then prints 200, most of that 200 must be new -
there is not enough prior position to close. That is looser than dormancy and
uses the panel's 20 sessions of history, which the 6-session tick window cannot
give.

    VERTICAL SIGNATURE   two far-OTM call strikes, same expiry, same session,
                         volumes matched within 10%, each >= 20 contracts,
                         within 3 strike steps
    QUIET                each leg's volume that day >= RATIO x its own prior
                         cumulative volume in the window
    CONTROL              the same detector with the volume match DELIBERATELY
                         BROKEN (50-100% apart). It should fire about as often
                         and carry no vertical structure. Earlier this control
                         scored HIGHER than the real thing, which is how the
                         daily volume-matching turned out to be coincidence.

Clean arms only (UP vs DOWN inside EARN_GAP_*). Planted harness. Max-stat.
"""
import csv, random
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
VOL=defaultdict(float); MON={}; GAP={}; GRID=defaultdict(set)
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"]); v=f(r["volume"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0 or not v or v<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"]); s=f(r["strike"])
    VOL[(k,int(sb),r["expiry"],s)]+=v
    MON[(k,r["expiry"],s)]=m-1.0
    GRID[(k[0],r["expiry"])].add(s)
G={k:sorted(v) for k,v in GRID.items()}
# prior cumulative volume per (case, expiry, strike) BEFORE each session
hist=defaultdict(dict)
for (k,sb,exp,s),v in VOL.items(): hist[(k,exp,s)][sb]=v
def prior(k,exp,s,sb):
    d=hist.get((k,exp,s),{})
    return sum(v for b,v in d.items() if b>sb)      # larger sb = earlier
bysess=defaultdict(list)
for (k,sb,exp,s),v in VOL.items(): bysess[(k,sb,exp)].append((s,v))
def detect(ratio,tol_lo,tol_hi,farmin=0.10,minlots=20,maxsteps=3):
    fire=defaultdict(int)
    for (k,sb,exp),items in bysess.items():
        g=G.get((k[0],exp))
        if not g or len(items)<2: continue
        it=[(s,v) for s,v in items if v>=minlots and MON.get((k,exp,s),-1)>=farmin]
        for i in range(len(it)):
            for j in range(i+1,len(it)):
                s1,v1=it[i]; s2,v2=it[j]
                if s1==s2: continue
                try: st_=abs(g.index(s1)-g.index(s2))
                except ValueError: continue
                if st_==0 or st_>maxsteps: continue
                d=abs(v1-v2)/max(v1,v2)
                if not (tol_lo<=d<=tol_hi): continue
                p1=prior(k,exp,s1,sb); p2=prior(k,exp,s2,sb)
                if v1 < ratio*max(p1,1.0): continue       # QUIET, not dead
                if v2 < ratio*max(p2,1.0): continue
                fire[k]+=1
    return fire
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
allk=set(k for (k,_,_) in bysess)
base=len([k for k in allk if k in UP])/len(allk)
L=[1 if k in UP else 0 for k in allk]
print("  clean arms: %d cases, base UP>=+3%% = %.1f%%" % (len(allk),100*base))
print()
def score(fire,lab,seed=251):
    fr=[k for k in allk if fire.get(k,0)>0]
    if len(fr)<12:
        print("  %-46s %4d fires (too few to score)"%(lab,len(fr))); return None
    h=len([k for k in fr if k in UP]); random.seed(seed)
    p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
    print("  %-46s %4d fires %4d UP %3.0f%% %5.2fx p %.4f" % (
      lab,len(fr),h,100*h/len(fr),(h/len(fr))/base,p))
    return (h/len(fr))/base
print("  %-46s %4s %5s %4s %5s %7s" % ("construction","fires","UP","prec","lift","perm p"))
print("  "+"-"*84)
res=[]
for ratio in (0.5,1.0,2.0,5.0):
    r=score(detect(ratio,0.00,0.10),"quiet: day >= %.1fx its own prior volume" % ratio)
    if r is not None: res.append(r)
print()
for ratio in (1.0,2.0):
    score(detect(ratio,0.50,1.00),"CONTROL, broken match, ratio %.1f" % ratio)
