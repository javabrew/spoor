"""FAR-OTM CALL VERTICALS ARE SELF-SIGNING. Test them.

The user, 2026-11-10: "who would sell such a spread but MM?"

Decisive point. Selling a 35/40 call spread with the stock at 30 collects a
small credit against a $5 risk - upside-down risk/reward that no speculator
takes. Only a market maker sells it, and a market maker has no view. So for a
FAR-OTM call vertical the CUSTOMER IS THE BUYER by economic necessity, and the
trade is BULLISH whatever the tape shows. Same logic as the deep-OTM put side,
where a $0.10 premium means bought by construction.

That removes the obstacle: no lean, no aggressor, no quote needed. The
STRUCTURE carries the direction.

DETECTION AT DAILY RESOLUTION. A vertical shows as two call strikes with
near-identical volume on the same session. Pre-committed:
    both strikes >= 5% OTM        (so the sold leg is a bad speculative short)
    volumes match within 10%      (the leg-matching signature)
    each leg >= 20 contracts      (not two coincidental 1-lot prints)
    adjacent or near-adjacent     (<= 3 strike steps apart on the traded grid)
Clean arms only (UP vs DOWN inside EARN_GAP_*). Planted harness.

THE CONTROL THAT MATTERS: coincidental volume matches. Two unrelated strikes
can happen to trade 37 contracts each. So the same detector is run with the
match tolerance DELIBERATELY BROKEN (pairs whose volumes differ by 50-100%),
which should fire about as often but carry no vertical structure. If the real
version and the broken version score the same, we are measuring coincidence.
"""
import csv, random, bisect
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
VOL=defaultdict(float); MON={}; GAP={}; GRID=defaultdict(set)
for r in csv.DictReader(open("panel_sched.csv")):
    if r["side"]!="C" or r["grp"]=="EARN_QUIET": continue
    sb=f(r["sessions_before"]); m=f(r["moneyness"]); v=f(r["volume"])
    if sb is None or not (1<=sb<=20) or m is None or m<=0: continue
    if not v or v<=0: continue
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"]); s=f(r["strike"])
    VOL[(k,int(sb),r["expiry"],s)]+=v
    MON[(k,r["expiry"],s)]=m-1.0
    GRID[(k[0],r["expiry"])].add(s)
G={k:sorted(v) for k,v in GRID.items()}
bysess=defaultdict(list)
for (k,sb,exp,s),v in VOL.items(): bysess[(k,sb,exp)].append((s,v))
def detect(tol_lo,tol_hi,farmin=0.05,minlots=20,maxsteps=3):
    fire=defaultdict(int)
    for (k,sb,exp),items in bysess.items():
        g=G.get((k[0],exp))
        if not g or len(items)<2: continue
        items=[(s,v) for s,v in items if v>=minlots and MON.get((k,exp,s),-1)>=farmin]
        for i in range(len(items)):
            for j in range(i+1,len(items)):
                s1,v1=items[i]; s2,v2=items[j]
                if s1==s2: continue
                try: st_=abs(g.index(s1)-g.index(s2))
                except ValueError: continue
                if st_>maxsteps or st_==0: continue
                d=abs(v1-v2)/max(v1,v2)
                if tol_lo<=d<=tol_hi: fire[k]+=1
    return fire
UP={k for k in GAP if GAP[k] is not None and GAP[k]>=3}
allk=set(k for (k,_,_) in bysess)
base=len([k for k in allk if k in UP])/len(allk)
L=[1 if k in UP else 0 for k in allk]
print("  clean arms: %d cases, base UP>=+3%% = %.1f%%" % (len(allk),100*base))
print()
def score(fire,lab,seed=239):
    fr=[k for k in allk if fire.get(k,0)>0]
    if len(fr)<15: print("  %-44s %4d fires (too few)"%(lab,len(fr))); return
    h=len([k for k in fr if k in UP]); random.seed(seed)
    p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
    print("  %-44s %4d fires  %3d UP  %3.0f%%  %5.2fx  p %.4f" % (
      lab,len(fr),h,100*h/len(fr),(h/len(fr))/base,p))
print("  %-44s %4s %6s %5s %6s %8s" % ("construction","fires","UP","prec","lift","perm p"))
print("  "+"-"*84)
score(detect(0.00,0.10),"MATCHED volumes (vertical signature)")
score(detect(0.50,1.00),"BROKEN match 50-100% apart (CONTROL)")
print()
for fm in (0.05,0.10,0.15):
    score(detect(0.00,0.10,farmin=fm),"matched, both legs >=%2.0f%% OTM" % (100*fm))
