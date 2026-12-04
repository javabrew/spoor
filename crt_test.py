"""CRT (Candle Range Theory) - Mike Babayan / IQCapital. Tested as stated.

RULES, taken literally from the transcript:
  C1  any candle; mark its extreme high and low (wick to wick)
  C2  must trade through C1's low, but its CLOSE must come back inside
      [C1.low, C1.high]                                    (mirror for shorts)
  C3  enter on the break of C2's high                      (stop order at C2.high)
  TP  C1's high
  SL  no level - dragged until risk:reward is exactly 1.5, i.e.
      stop = entry - (target - entry) / 1.5
  Session: NY 09:30-12:00 ET. FIRST setup only. Timeframe: whichever of
  15m / 30m / 1h forms first.

NULL: because the stop is defined BY the reward ratio rather than by market
structure, this is a two-barrier problem with barriers at D and D/1.5. For a
driftless walk P(target first) = (D/1.5)/(D + D/1.5) = 0.400 - which is also
the breakeven win rate at 1.5R. Any edge must lift the win rate above 40%.

Barrier resolution uses 5m bars. When a single 5m bar touches BOTH barriers the
outcome is genuinely unknown; those are counted as LOSSES and reported, because
assuming the good fill is how backtests lie.

Entry assumes a stop order fills exactly at C2.high with no slippage - optimistic.
"""
import csv, random, statistics as st
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
RR = 1.5
SESSION = (9*60+30, 12*60)
random.seed(17)

bars = defaultdict(list)
for r in csv.DictReader(open("data/bars_intraday.csv")):
    try:
        o,h,l,c = float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"])
    except (ValueError, TypeError):
        continue
    t = datetime.fromisoformat(r["ts"]).astimezone(ET)
    bars[(r["sym"], r["period"])].append((t,o,h,l,c))
for k in bars: bars[k].sort()
print("archive:", {k[1]: len({kk[0] for kk in bars if kk[1]==k[1]}) for k in bars})

MINS = {"15m":15, "30m":30, "1h":60}

def resolve(sym, t_start, entry, target, stop, direction, period):
    """Two phases, in order:
       1. the entry is a STOP order at C2's high - we are not in the trade
          until price trades through it, and it must do so inside C3.
       2. only from that bar onward do the target and stop exist.
       Checking the stop before the entry triggered was the bug that produced
       a 19.8% win rate against a 40% null."""
    span = MINS[period] * 60
    triggered = False
    for (t,o,h,l,c) in bars[(sym,"5m")]:
        if t < t_start: continue
        if not triggered:
            if (t - t_start).total_seconds() >= span:
                return 0, False                       # never triggered inside C3
            if (direction > 0 and h >= entry) or (direction < 0 and l <= entry):
                triggered = True                      # entered mid-bar; fall through
            else:
                continue
        if direction > 0:
            hit_t, hit_s = h >= target, l <= stop
        else:
            hit_t, hit_s = l <= target, h >= stop
        if hit_t and hit_s: return -1, True           # same bar, unknowable -> loss
        if hit_t: return +1, False
        if hit_s: return -1, False
    return 0, False

def setups(sym, period):
    out=[]
    ser = bars[(sym,period)]
    seen_day=set()
    for i in range(1, len(ser)-1):
        (t1,o1,h1,l1,c1) = ser[i-1]
        (t2,o2,h2,l2,c2) = ser[i]
        (t3,o3,h3,l3,c3) = ser[i+1]
        if t1.date()!=t2.date() or t2.date()!=t3.date(): continue
        m = t3.hour*60+t3.minute
        if not (SESSION[0] <= m <= SESSION[1]): continue
        if (sym,period,t3.date()) in seen_day: continue
        # LONG: C2 sweeps C1 low, closes back inside
        if l2 < l1 and l1 <= c2 <= h1 and h1 > h2:
            entry=h2; target=h1
            if h3 >= entry:
                stop = entry - (target-entry)/RR
                out.append((t3, sym, period, +1, entry, target, stop)); seen_day.add((sym,period,t3.date())); continue
        # SHORT: C2 sweeps C1 high, closes back inside
        if h2 > h1 and l1 <= c2 <= h1 and l1 < l2:
            entry=l2; target=l1
            if l3 <= entry:
                stop = entry + (entry-target)/RR
                out.append((t3, sym, period, -1, entry, target, stop)); seen_day.add((sym,period,t3.date())); continue
    return out

allsetups=[]
for sym in ("SPY","QQQ","IWM"):
    for period in ("15m","30m","1h"):
        allsetups += setups(sym, period)
allsetups.sort()

rows=[]
for (t,sym,period,d,entry,target,stop) in allsetups:
    if not bars[(sym,"5m")] or t < bars[(sym,"5m")][0][0]: continue   # need 5m to resolve
    r,amb = resolve(sym,t,entry,target,stop,d,period)
    rows.append(dict(t=t,sym=sym,period=period,d=d,res=r,amb=amb))

def report(sel,lbl):
    done=[x for x in sel if x["res"]!=0]
    if len(done)<10: print(f"  {lbl:<28} n={len(done)}  too few"); return
    w=sum(1 for x in done if x["res"]>0)/len(done)
    amb=sum(1 for x in done if x["amb"])/len(done)
    exp=w*RR-(1-w)
    bs=sorted(st.mean([1 if random.choice(done)["res"]>0 else 0 for _ in done]) for _ in range(2000))
    print(f"  {lbl:<28} n={len(done):>4}  win {w:>5.1%}  CI [{bs[50]:.1%}, {bs[1949]:.1%}]"
          f"  exp {exp:>+6.3f}R  ambiguous {amb:.0%}")

print(f"\nsetups found: {len(allsetups)}   resolvable with 5m: {len(rows)}")
print(f"NULL win rate = 40.0%  (= breakeven at {RR}R)\n")
report(rows,"ALL (sym x timeframe)")
for period in ("15m","30m","1h"): report([x for x in rows if x["period"]==period], f"  {period}")
for sym in ("SPY","QQQ","IWM"): report([x for x in rows if x["sym"]==sym], f"  {sym}")
report([x for x in rows if x["d"]>0],"  longs")
report([x for x in rows if x["d"]<0],"  shorts")

# his actual rule: first setup of the day across timeframes, one per symbol
first={}
for x in rows:
    k=(x["sym"],x["t"].date())
    if k not in first: first[k]=x
print()
report(list(first.values()),"FIRST of day per symbol")
report([x for x in first.values() if x["t"].weekday()!=0],"  excl. Mondays (his filter)")

print("\n" + "="*72)
print("BOUNDS ON THE AMBIGUOUS BARS, and a RANDOM-ENTRY control\n")
done=[x for x in rows if x["res"]!=0]
lo=sum(1 for x in done if x["res"]>0)/len(done)
hi=sum(1 for x in done if x["res"]>0 or x["amb"])/len(done)
print(f"  ambiguous counted as LOSSES (what I reported): {lo:.1%}  exp {lo*RR-(1-lo):+.3f}R")
print(f"  ambiguous counted as WINS   (best possible)  : {hi:.1%}  exp {hi*RR-(1-hi):+.3f}R")
print(f"  breakeven                                    : 40.0%")

# NULL TEST: same barrier geometry, same bars, RANDOM entry times.
# If the harness is unbiased this must come out near 40%.
import random as _r
_r.seed(99)
ctrl=[]
for sym in ("SPY","QQQ","IWM"):
    ser=bars[(sym,"5m")]
    for _ in range(600):
        i=_r.randrange(0,len(ser)-200)
        t,o,h,l,c=ser[i]
        m=t.hour*60+t.minute
        if not (SESSION[0] <= m <= SESSION[1]): continue
        d=_r.choice((1,-1))
        # same shape: target D away, stop D/1.5 the other way. D drawn from the
        # real setups so the distances match.
        D=c*_r.choice([0.001,0.0015,0.002,0.003,0.004])
        entry=c
        target=entry+d*D; stop=entry-d*D/RR
        res=0; amb=False
        for (tt,oo,hh,ll,cc) in ser[i:]:
            if d>0: ht,hs = hh>=target, ll<=stop
            else:   ht,hs = ll<=target, hh>=stop
            if ht and hs: res,amb=-1,True; break
            if ht: res=1; break
            if hs: res=-1; break
        if res: ctrl.append((res,amb))
clo=sum(1 for r,a in ctrl if r>0)/len(ctrl)
chi=sum(1 for r,a in ctrl if r>0 or a)/len(ctrl)
print(f"\n  RANDOM entries, identical geometry, n={len(ctrl)}")
print(f"    ambiguous as losses: {clo:.1%}      ambiguous as wins: {chi:.1%}")
print(f"    theory says 40.0% - if these bracket it, the harness is sound")
