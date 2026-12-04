"""Is the rebreak lift CRT, or is it the rebreak mechanic itself?

The rebreak reads 44.9-54.5% against a 40% null. But requiring
break -> pullback -> rebreak means part of the adverse excursion happens
while you are FLAT. That could lift the hit rate at ANY level, with no help
from the three-candle pattern.

CONTROL: take each real CRT setup's GEOMETRY - the same entry offset, the same
target distance, the same stop - and anchor it at a RANDOM session time in the
same symbol. Then run the identical rebreak state machine. Distances match the
real setups exactly; only the pattern is removed.

If random-rebreak also lands near 45%, CRT contributes nothing.
"""
import csv, random, statistics as st
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
ET=ZoneInfo("America/New_York"); RR=1.5; SESSION=(9*60+30,12*60)
MINS={"15m":15,"30m":30,"1h":60}
random.seed(17)
bars=defaultdict(list)
for r in csv.DictReader(open("data/bars_intraday.csv")):
    try: o,h,l,c=float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"])
    except (ValueError,TypeError): continue
    bars[(r["sym"],r["period"])].append((datetime.fromisoformat(r["ts"]).astimezone(ET),o,h,l,c))
for k in bars: bars[k].sort()

def find(sym,period):
    out=[];ser=bars[(sym,period)]
    for i in range(1,len(ser)-1):
        (t1,o1,h1,l1,c1)=ser[i-1];(t2,o2,h2,l2,c2)=ser[i];(t3,o3,h3,l3,c3)=ser[i+1]
        if t1.date()!=t3.date(): continue
        m=t3.hour*60+t3.minute
        if not (SESSION[0]<=m<=SESSION[1]): continue
        if l2<l1 and l1<=c2<=h1 and h1>h2: out.append((t3,sym,period,+1,o3,h2,h1))
        elif h2>h1 and l1<=c2<=h1 and l1<l2: out.append((t3,sym,period,-1,o3,l2,l1))
    return out

def sim(sym,t3,period,d,entry,target,wait=2):
    stop=entry-d*abs(target-entry)/RR
    ser=bars[(sym,"5m")]; dl=t3+timedelta(minutes=MINS[period]*wait)
    state=0
    for (t,o,h,l,c) in ser:
        if t<t3: continue
        thru=(h>=entry) if d>0 else (l<=entry)
        back=(l<entry)  if d>0 else (h>entry)
        if state<3 and t>dl: return 0,False
        if state==0:
            if thru: state=1
            continue
        if state==1:
            if back: state=2
            continue
        if state==2:
            if thru: state=3
            else: continue
        ht=(h>=target) if d>0 else (l<=target)
        hs=(l<=stop)   if d>0 else (h>=stop)
        if ht and hs: return -1,True
        if ht: return 1,False
        if hs: return -1,False
    return 0,False

def band(res,lbl):
    done=[x for x in res if x[0]!=0]
    if len(done)<20: print(f"  {lbl:<34} n={len(done)}  too few"); return
    lo=sum(1 for r,a in done if r>0)/len(done); hi=sum(1 for r,a in done if r>0 or a)/len(done)
    bs=sorted(st.mean([1 if random.choice(done)[0]>0 else 0 for _ in done]) for _ in range(1500))
    print(f"  {lbl:<34} n={len(done):>4}   win {lo:>5.1%} - {hi:>5.1%}   CI(lo) [{bs[37]:.1%},{bs[1462]:.1%}]")

real=[]
for sym in ("SPY","QQQ","IWM"):
    for p in ("15m","30m","1h"): real+=find(sym,p)
real=[x for x in real if bars[(x[1],"5m")] and x[0]>=bars[(x[1],"5m")][0][0]]
R=[sim(x[1],x[0],x[2],x[3],x[5],x[6]) for x in real]

# control: same geometry, random anchor
C=[]
for (t3,sym,period,d,o3,entry,target) in real:
    ser=bars[(sym,period)]
    cand=[s for s in ser if SESSION[0]<=s[0].hour*60+s[0].minute<=SESSION[1]
          and bars[(sym,"5m")] and s[0]>=bars[(sym,"5m")][0][0]]
    if not cand: continue
    for _ in range(3):                     # 3 random anchors per real setup
        t,o,h,l,c=random.choice(cand)
        e=o+(entry-o3); tg=o+(target-o3)   # identical offsets from the open
        if d>0 and not (e>o and tg>e): continue
        if d<0 and not (e<o and tg<e): continue
        C.append(sim(sym,t,period,d,e,tg))

print(f"NULL = 40.0%   (identical barrier geometry in every row)\n")
band(R,"CRT rebreak  (real patterns)")
band(C,"CONTROL      (same geometry, random anchor)")

print("\nBOOTSTRAP OF THE DIFFERENCE  (my own rule: CI the gap, don't eyeball it)")
dr=[x for x in R if x[0]!=0]; dc=[x for x in C if x[0]!=0]
bs=[]
for _ in range(4000):
    a=[1 if random.choice(dr)[0]>0 else 0 for _ in dr]
    b=[1 if random.choice(dc)[0]>0 else 0 for _ in dc]
    bs.append(st.mean(a)-st.mean(b))
bs.sort()
lo,hi=bs[100],bs[3899]
print(f"  CRT rebreak minus control: {st.mean(bs):+.1%}   CI [{lo:+.1%}, {hi:+.1%}]")
print(f"  P(CRT > control) = {sum(1 for x in bs if x>0)/len(bs):.2f}")
print(f"  verdict: {'DISTINGUISHABLE' if lo>0 or hi<0 else 'NOT distinguishable from the control'}")
w=sum(1 for x in dr if x[0]>0)/len(dr)
print(f"\n  expectancy at the measured {w:.1%} win rate: {w*RR-(1-w):+.3f}R per trade, before costs")
print(f"  at the control's {sum(1 for x in dc if x[0]>0)/len(dc):.1%}: "
      f"{(sum(1 for x in dc if x[0]>0)/len(dc))*RR-(1-sum(1 for x in dc if x[0]>0)/len(dc)):+.3f}R")
