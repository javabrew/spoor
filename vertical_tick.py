"""OPENING OR CLOSING, FROM THE TAPE ALONE — not from daily dOI.

The user, 2026-11-10: "dOI is daily. We need to see on tick data".

Correct, and it invalidates the earlier classification. dOI is the NET change
over a whole session. If other orders traded that contract the same day, the
daily figure cannot say whether THIS vertical opened or closed - it mixes every
trade in that contract.

The tape settles it with no OI at all:

    FIRST TOUCH   if a leg has NO earlier print in the whole collected tape,
                  that leg cannot be closing anything. Nothing exists to close.
    PRIOR SIZE    if there were earlier prints, their total size bounds what
                  could be closed. An order bigger than everything that came
                  before must be opening at least the excess.

Both are per-ORDER facts, which is what the daily OI can never give.
"""
import csv
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
EARN={(r["sym"],r["anchor"]) for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
# every order per contract, in time order - the contract's own print history
HIST=defaultdict(list)
for r in R:
    HIST[(r["sym"],r["anchor"],r["expiry"],r["strike"],r["side"])].append(r)
for k in HIST: HIST[k].sort(key=lambda r:(r["date"],r["ts"]))
I=defaultdict(list)
for r in R: I[(r["sym"],r["anchor"],r["ts"])].append(r)
def prior(r):
    """total lots printed in this contract BEFORE this order"""
    k=(r["sym"],r["anchor"],r["expiry"],r["strike"],r["side"])
    tot=0.0; n=0
    for x in HIST[k]:
        if (x["date"],x["ts"])<(r["date"],r["ts"]):
            tot+=f(x["lots"],0); n+=1
    return n,tot
rows=[]
for key,v in I.items():
    for i in range(len(v)):
        for j in range(i+1,len(v)):
            a,b=v[i],v[j]
            if a["side"]!="C" or b["side"]!="C" or a["expiry"]!=b["expiry"]: continue
            if a["strike"]==b["strike"]: continue
            sa,sb=f(a["lots"],0),f(b["lots"],0)
            if sa<20 or sb<20 or abs(sa-sb)/max(sa,sb)>0.05: continue
            if not (({c for c in a["cond"].split(",") if c}|{c for c in b["cond"].split(",") if c}) & MULTI): continue
            oa,ob=f(a["otm_at_trade"]),f(b["otm_at_trade"])
            if oa is None or ob is None or min(oa,ob)<5.0: continue
            lo,hi=(a,b) if f(a["strike"])<f(b["strike"]) else (b,a)
            nl,tl=prior(lo); nh,th=prior(hi)
            rows.append((lo,hi,nl,tl,nh,th))
print("  FAR-OTM CALL VERTICALS (>=5%% OTM both legs, >=20 lots, exchange-flagged)")
print("  %d pairs over %d cases" % (len(rows),len({(r[0]['sym'],r[0]['anchor']) for r in rows})))
print()
from collections import Counter
cls=Counter()
for lo,hi,nl,tl,nh,th in rows:
    both_first = (nl==0 and nh==0)
    exceeds = (f(lo["lots"],0)>tl and f(hi["lots"],0)>th)
    if both_first: cls["BOTH LEGS FIRST TOUCH - must be opening"]+=1
    elif exceeds:  cls["bigger than all prior prints - opening at least partly"]+=1
    else:          cls["prior prints could cover it - UNDECIDABLE from the tape"]+=1
for k,n in cls.most_common():
    print("    %-54s %5d  (%3.0f%%)" % (k,n,100*n/len(rows)))
print()
print("  THE DEFINITELY-OPENING ONES, case by case")
print("  %-6s %-11s %-8s %7s %10s %12s %8s %-7s" % ("sym","anchor","band","gap","strikes","lots","\$prem","cell"))
seen=set(); up=0
for lo,hi,nl,tl,nh,th in sorted(rows,key=lambda r:-f(C[(r[0]['sym'],r[0]['anchor'])]['gap'],0)):
    if not (nl==0 and nh==0): continue
    k=(lo["sym"],lo["anchor"])
    if k in seen: continue
    seen.add(k)
    seg=C[k]["segment"]
    if seg in ("UP10","UP_SOME"): up+=1
    print("  %-6s %-11s %-8s %7s %10s %12s %8.0f %-7s" % (
      lo["sym"],lo["anchor"],seg,C[k]["gap"],
      "%s/%s"%(lo["strike"].rstrip('0').rstrip('.'),hi["strike"].rstrip('0').rstrip('.')),
      "%.0f"%f(lo["lots"],0), f(lo["premium"],0)+f(hi["premium"],0),
      "earn" if k in EARN else "unsched"))
print()
print("  %d cases contain a first-touch far-OTM call vertical; %d went UP>=3%% (%.0f%%)"
      % (len(seen),up,100*up/len(seen) if seen else 0))
