"""UNUSUAL SIZE AT AN UNUSUAL STRIKE.

The user, 2026-11-10: "I was very doubtful about this measure. Unusual size at
unusual strike = maybe".

Size alone is the broken clause: 68% of cases have a 1-lot median order, so
">= 20x the case median" is really ">= 20 lots". The conjunction is a different
claim - a big order at a strike NOBODY ELSE is trading is hard to explain as a
hedge, a covered call or a spread leg, because those all sit where the open
interest already is.

PRE-COMMITTED, so this stays an assessment and not a sweep:
  unusual strike = orphan_pct >= 8  (the threshold already in the playground;
                   nearest OTHER traded strike on that side that session is
                   >= 8% of spot away)
  unusual size   = >= 20 lots absolute (what clause b actually is), AND
                   separately >= the case's own p90 order size, which is a
                   denominator that is not pinned at 1
  bought         = lean > 0
EARNINGS cell only. One row per case. Permutation test on the difference.
"""
import csv, random, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
def p90(v):
    v=sorted(v); return v[int(0.90*(len(v)-1))] if v else 0
VARIANTS={}
for name,sizetest in (("size>=20 lots",lambda r,med,q: f(r["lots"],0)>=20),
                      ("size>=case p90",lambda r,med,q: f(r["lots"],0)>=max(q,5))):
    for orph in (False,True):
        key="%s%s" % (name," AT orphan strike" if orph else " (any strike)")
        res={}
        for k,rs in B.items():
            q=p90([f(r["lots"],0) for r in rs]); med=st.median([f(r["lots"],0) for r in rs])
            hit=False
            for r in rs:
                if r["side"]!="C": continue
                if f(r["lean"],-9) is None or f(r["lean"],-9)<=0: continue
                if not sizetest(r,med,q): continue
                if orph and not (f(r["orphan_pct"],0) or 0)>=8.0: continue
                hit=True; break
            res[k]=hit
        VARIANTS[key]=res
UP={k for k,r in C.items() if r["segment"] in ("UP10","UP_SOME")}
ALL=set(B)
base=len(UP&ALL)/len(ALL)
print("  EARNINGS cell: %d cases with tape, base rate UP>=+3%% = %.0f%%" % (len(ALL),100*base))
print()
print("  %-38s %6s %5s %10s %7s %7s" % ("construction","fires","UP","precision","lift","perm p"))
print("  "+"-"*82)
random.seed(17)
for key,res in VARIANTS.items():
    fires=[k for k,v in res.items() if v]
    if not fires:
        print("  %-38s %6d %5s %10s %7s %7s" % (key,0,"-","-","-","-")); continue
    hits=len([k for k in fires if k in UP])
    pr=hits/len(fires)
    lab=[1 if k in UP else 0 for k in ALL]
    n=len(fires)
    cnt=0
    for _ in range(6000):
        if sum(random.sample(lab,n))>=hits: cnt+=1
    print("  %-38s %6d %5d %9.0f%% %6.2fx %7.3f" % (key,len(fires),hits,100*pr,pr/base,cnt/6000))
