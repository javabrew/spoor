"""BAND SWEEP WITH A PERMUTED CEILING for the far-OTM call share.

The 10-25% band was chosen AFTER seeing BRZE's winner at +15% OTM. Every chain
has a sweet spot (feedback-sweet-spot-is-guaranteed), and the bar is never 0 -
it is the MAX-STATISTIC a label shuffle reaches over the SAME search
(feedback-ceiling-test-first, search-noise-floor: shuffled labels hit 2.05 SE a
quarter of the time).

So: sweep every band, record the best UP10-minus-FLAT difference in the median
share, then shuffle the UP10/FLAT labels and repeat the WHOLE sweep. p is how
often a shuffle's best band beats the real best band.

Activity-matched arm, because that is the comparison that survived.
"""
import csv, json, pathlib, random, statistics as st
from collections import defaultdict
exec(open("farsize.py").read().split('FAR_LO,FAR_HI=')[0])
def seg(g):
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
# per case: premium by moneyness bucket, calls only, outright
BUCK=defaultdict(lambda: defaultdict(float)); ALLC=defaultdict(float); ALLO=defaultdict(float)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if GAP.get((sym,anch)) is None: continue
    c=(sym,anch); ALLO[c]+=v["prem"]
    if side!="C" or v["otm"] is None or v["otm"]<=0: continue
    ALLC[c]+=v["prem"]
    if v["cond"] & CX: continue
    BUCK[c][int(min(v["otm"],60)//5)*5]+=v["prem"]     # 5-point buckets
cases=[c for c in ALLC if ALLC[c]>0]
LAB={c:seg(GAP[c]) for c in cases}
up=[c for c in cases if LAB[c]=="UP10"]
q=st.median([ALLO[c] for c in up])
fl=[c for c in cases if LAB[c]=="FLAT" and ALLO[c]>=0.5*q]
print("  %d UP10 vs %d activity-matched FLAT cases" % (len(up),len(fl)))
BANDS=[(lo,hi) for lo in range(0,41,5) for hi in range(lo+5,61,5)]
print("  sweeping %d bands (5-point grid, 0-60%% OTM)" % len(BANDS))
def share(c,lo,hi):
    s=sum(BUCK[c][b] for b in BUCK[c] if lo<=b<hi)
    return s/ALLC[c] if ALLC[c]>0 else 0.0
def best(A,B):
    bd,bb=-9,None
    for lo,hi in BANDS:
        d=st.median([share(c,lo,hi) for c in A])-st.median([share(c,lo,hi) for c in B])
        if d>bd: bd,bb=d,(lo,hi)
    return bd,bb
d0,b0=best(up,fl)
print("  BEST REAL BAND: %d-%d%% OTM, difference %+.1f pts" % (b0[0],b0[1],100*d0))
print()
print("  the 10 best bands, to see whether this is a plateau or a spike")
sc=sorted(((st.median([share(c,lo,hi) for c in up])-st.median([share(c,lo,hi) for c in fl]),lo,hi)
           for lo,hi in BANDS),reverse=True)
for d,lo,hi in sc[:10]:
    print("    %2d-%2d%%  %+6.1f pts" % (lo,hi,100*d))
print()
rnd=random.Random(2026); allc=up+fl; nmax=[]
for i in range(400):
    rnd.shuffle(allc)
    d,_=best(allc[:len(up)],allc[len(up):])
    nmax.append(d)
nmax.sort()
p=(sum(1 for x in nmax if x>=d0)+1)/(len(nmax)+1)
print("  PERMUTED CEILING over the SAME sweep, 400 label shuffles")
print("    null best-band difference:  median %+.1f pts   75th %+.1f   95th %+.1f   max %+.1f"
      % (100*st.median(nmax),100*nmax[int(.75*len(nmax))],100*nmax[int(.95*len(nmax))],100*nmax[-1]))
print("    real best band %+.1f pts  ->  p = %.3f" % (100*d0,p))
print()
d10,_=(st.median([share(c,10,25) for c in up])-st.median([share(c,10,25) for c in fl])),None
pre=(sum(1 for x in nmax if x>=d10)+1)/(len(nmax)+1)
print("    the PRE-SPECIFIED 10-25%% band alone: %+.1f pts -> p = %.3f against the same ceiling"
      % (100*d10,pre))
