"""CRT, both entry variants, with the specification choices tested rather than assumed.

Babayan calls the REBREAK his higher-win-rate entry and the direct break the
weaker one. The first test only ran the direct break, which was testing the
version its author says is inferior.

  direct   enter the first time C3 trades through C2's high
  rebreak  wait for that break, require a pullback back through the level,
           enter on the SECOND cross

Entry price, target and stop are IDENTICAL in both. So the random-walk null is
40.0% for both, and the rebreak can only help by filtering which setups to take.

Specification choices are switched, not assumed:
  C2 definition   close inside C1's range   vs   whole body inside
  rebreak window  how long to wait for the second cross
  deep pullback   if the pullback passes where the stop would sit, keep or skip
  range          tight vs wide setups (he says rebreak is for tight ranges)

Ambiguity: when one 5m bar touches both barriers the outcome is unknowable.
Reported as a BAND - all-losses to all-wins - never as a point estimate.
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

def atr(sym, t, n=20):
    ser=bars[(sym,"5m")]; prev=[x for x in ser if x[0]<t][-n:]
    return st.mean(h-l for _,_,h,l,_ in prev) if len(prev)>=5 else None

def find(sym, period, body_strict):
    out=[]; ser=bars[(sym,period)]
    for i in range(1,len(ser)-1):
        (t1,o1,h1,l1,c1)=ser[i-1]; (t2,o2,h2,l2,c2)=ser[i]; (t3,o3,h3,l3,c3)=ser[i+1]
        if t1.date()!=t3.date(): continue
        m=t3.hour*60+t3.minute
        if not (SESSION[0]<=m<=SESSION[1]): continue
        inside = (l1<=min(o2,c2) and max(o2,c2)<=h1) if body_strict else (l1<=c2<=h1)
        if l2<l1 and inside and h1>h2:
            out.append((t3,sym,period,+1,h2,h1))
        elif h2>h1 and inside and l1<l2:
            out.append((t3,sym,period,-1,l2,l1))
    return out

def simulate(sym,t3,period,d,entry,target,mode,wait_mult,keep_deep):
    """returns (result, ambiguous, entered) ; result +1/-1/0(unresolved)"""
    stop = entry - d*abs(target-entry)/RR
    ser=bars[(sym,"5m")]
    deadline = t3 + timedelta(minutes=MINS[period]*wait_mult)
    state=0            # 0 waiting first break, 1 waiting pullback, 2 waiting rebreak, 3 in trade
    if mode=="direct": need=0
    deep=False
    for (t,o,h,l,c) in ser:
        if t<t3: continue
        if state<3 and t>deadline: return 0,False,False
        thru  = (h>=entry) if d>0 else (l<=entry)
        back  = (l< entry) if d>0 else (h> entry)
        if mode=="direct":
            if state==0:
                if thru: state=3
                else: continue
        else:
            if state==0:
                if thru: state=1
                continue
            if state==1:
                if back:
                    state=2
                    if (d>0 and l<=stop) or (d<0 and h>=stop): deep=True
                continue
            if state==2:
                if thru: state=3
                else:
                    if (d>0 and l<=stop) or (d<0 and h>=stop): deep=True
                    continue
        if deep and not keep_deep: return 0,False,False
        ht = (h>=target) if d>0 else (l<=target)
        hs = (l<=stop)   if d>0 else (h>=stop)
        if ht and hs: return -1,True,True
        if ht: return +1,False,True
        if hs: return -1,False,True
    return 0,False,(state==3)

def band(res,lbl):
    done=[x for x in res if x[0]!=0]
    if len(done)<15: print(f"  {lbl:<46} n={len(done):>4}   too few"); return
    lo=sum(1 for r,a in done if r>0)/len(done)
    hi=sum(1 for r,a in done if r>0 or a)/len(done)
    bs=sorted(st.mean([1 if random.choice(done)[0]>0 else 0 for _ in done]) for _ in range(1500))
    amb=sum(1 for r,a in done if a)/len(done)
    mark="  <-- ABOVE 40%" if lo>0.40 else ""
    print(f"  {lbl:<46} n={len(done):>4}   win {lo:>5.1%} - {hi:>5.1%}"
          f"   CI(lo) [{bs[37]:.1%},{bs[1462]:.1%}]  amb {amb:>3.0%}{mark}")

print("NULL = 40.0% for every row below (identical barrier geometry)\n")
for body_strict in (False,True):
    tag = "C2 whole body inside" if body_strict else "C2 close inside"
    pats=[]
    for sym in ("SPY","QQQ","IWM"):
        for period in ("15m","30m","1h"): pats+=find(sym,period,body_strict)
    pats.sort()
    pats=[p for p in pats if bars[(p[1],"5m")] and p[0]>=bars[(p[1],"5m")][0][0]]
    print(f"{tag}:  {len(pats)} patterns")
    for mode in ("direct","rebreak"):
        for wait in ((1,) if mode=="direct" else (1,2,3)):
            res=[]
            for (t3,sym,period,d,entry,target) in pats:
                r,a,ent=simulate(sym,t3,period,d,entry,target,mode,wait,True)
                if ent: res.append((r,a))
            band(res,f"  {mode:<8} wait {wait}x candle")
    # tight vs wide, rebreak only - his stated use case
    print("   rebreak, split by range tightness (his stated use case):")
    for lbl,test in (("tight (R < 1.0x ATR20)",lambda x: x<1.0),("wide  (R >= 1.0x ATR20)",lambda x: x>=1.0)):
        res=[]
        for (t3,sym,period,d,entry,target) in pats:
            a20=atr(sym,t3)
            if not a20: continue
            if not test(abs(target-entry)/a20): continue
            r,amb,ent=simulate(sym,t3,period,d,entry,target,"rebreak",2,True)
            if ent: res.append((r,amb))
        band(res,f"     {lbl}")
    print()
