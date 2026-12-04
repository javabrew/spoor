"""WHERE IS THE PRINCIPAL CALL BUILD, AND DOES ITS LOCATION PREDICT UP?

The user, 2026-11-10: "They stock is at 29. Call purchase at 30 is less likely
to be a spoor than 32.5."

So the claim is about LOCATION, not magnitude. 30/29 = 3.4% OTM; 32.5/29 =
12.1%. Everything tested so far measured HOW MUCH far-OTM activity there was
(15 constructions, all flat). This bins each case by WHERE its largest call OI
build sits and asks P(UP) per bin.

One case, one observation: the strike with the largest positive dOI on the call
side, expressed as % OTM at that contract's own spot.

Clean arms only (UP vs DOWN inside EARN_GAP_*). Tested for a monotone TREND
across bins, not by picking the best bin - the hypothesis is directional, so a
trend test is the honest statistic and costs no multiplicity.
"""
import csv, random, bisect, statistics as st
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
LOC={}
for k,items in by.items():
    best=None; bd=0.0
    for c,s in items:
        ss=sorted(s)
        if len(ss)<2: continue
        d=s[ss[0]]-s[ss[-1]]
        if d>bd: bd=d; best=c
    if best is not None and bd>0:
        LOC[k]=100.0*MON[(k,best)]
UP={k for k in LOC if GAP[k] is not None and GAP[k]>=3}
ks=list(LOC)
print("  %d cases with a positive call OI build; %d UP / %d DOWN" % (len(ks),len(UP),len(ks)-len(UP)))
print()
BINS=[(-99,0,"ITM"),(0,5,"0-5% OTM"),(5,10,"5-10%"),(10,15,"10-15%"),(15,25,"15-25%"),(25,999,"25%+")]
print("  P(UP) BY WHERE THE LARGEST CALL BUILD SITS")
print("  %-12s %7s %7s %9s %14s" % ("band","cases","UP","P(UP)","95% CI"))
rows=[]
for lo,hi,lab in BINS:
    g=[k for k in ks if lo<=LOC[k]<hi]
    if len(g)<15: 
        print("  %-12s %7d   (too few)" % (lab,len(g))); continue
    u=sum(1 for k in g if k in UP); p=u/len(g)
    se=(p*(1-p)/len(g))**0.5
    print("  %-12s %7d %7d %8.1f%% %7.1f-%4.1f%%" % (lab,len(g),u,100*p,100*(p-1.96*se),100*(p+1.96*se)))
    rows.append((lab,len(g),p))
print()
# TREND: Spearman of (location) against (UP indicator), permuted
x=[LOC[k] for k in ks]; y=[1 if k in UP else 0 for k in ks]
def spear(a,b):
    ra={v:i for i,v in enumerate(sorted(range(len(a)),key=lambda i:a[i]))}
    A=[ra[i] for i in range(len(a))]
    n=len(a); ma=sum(A)/n; mb=sum(b)/n
    num=sum((A[i]-ma)*(b[i]-mb) for i in range(n))
    da=sum((A[i]-ma)**2 for i in range(n))**0.5
    db=sum((b[i]-mb)**2 for i in range(n))**0.5
    return num/(da*db) if da and db else 0.0
obs=spear(x,y); random.seed(191)
hi=sum(1 for _ in range(6000) if spear(x,random.sample(y,len(y)))>=obs)
print("  TREND (further OTM -> more likely UP): rho %+.4f  p %.4f" % (obs,hi/6000))
print()
print("  and the plain comparison, near vs far build location:")
near=[k for k in ks if 0<=LOC[k]<5]; far=[k for k in ks if LOC[k]>=10]
if len(near)>15 and len(far)>15:
    pn=sum(1 for k in near if k in UP)/len(near); pf=sum(1 for k in far if k in UP)/len(far)
    print("    build at 0-5%% OTM : P(UP) %.1f%% (n=%d)" % (100*pn,len(near)))
    print("    build at >=10%% OTM: P(UP) %.1f%% (n=%d)" % (100*pf,len(far)))
    pool=[1 if k in UP else 0 for k in near+far]; random.seed(193)
    d=pf-pn
    c=sum(1 for _ in range(6000) if (lambda s: sum(s[len(near):])/len(far)-sum(s[:len(near)])/len(near))(random.sample(pool,len(pool)))>=d)
    print("    difference %+.1f pts, p %.4f" % (100*d,c/6000))
