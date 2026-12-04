"""DO THE DOWN CASES CARRY A PUT-SIDE SIGNATURE WE HAVE NEVER MEASURED?

The user, 2026-11-10: "Let's look at negatives one by one. DOWN10 first. Do they
have DOWN features that we haven't bothered with yet".

We have 3,141 SIGNED put orders and have only ever looked at calls, because the
construction is UP-only. So the cheapest unmeasured thing is the mirror of what
we already compute for calls: the largest BOUGHT put in the case, against the
largest BOUGHT call. Bought means lean > 0 - the aggressor lifted the offer.

ONE NUMBER PER CASE. No averaging across contracts: aggregation across
contract-days is what destroyed earlier readings. Reported case by case, within
the EARNINGS cell only, because scheduled and unscheduled are never mixed.
"""
import csv, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
rows=[]
for k,rs in B.items():
    bought=[r for r in rs if f(r["lean"],-9) is not None and f(r["lean"],-9)>0]
    bp=[r for r in bought if r["side"]=="P"]
    bc=[r for r in bought if r["side"]=="C"]
    # the single biggest bought order each side, by premium
    mp=max(bp,key=lambda x:f(x["premium"],0)) if bp else None
    mc=max(bc,key=lambda x:f(x["premium"],0)) if bc else None
    pp=sum(f(r["premium"],0) for r in bp); cc=sum(f(r["premium"],0) for r in bc)
    # how far OTM was the biggest bought put? a hedge sits near the money,
    # speculation reaches
    rows.append(dict(sym=k[0],anchor=k[1],seg=C[k]["segment"],gap=f(C[k]["gap"]),
        n_signed=len(bought), n_bp=len(bp),
        big_put=f(mp["premium"],0) if mp else 0.0,
        big_call=f(mc["premium"],0) if mc else 0.0,
        put_otm=f(mp["otm_at_trade"]) if mp else None,
        put_mult=f(mp["multiple"]) if mp else None,
        bought_put_prem=pp, bought_call_prem=cc,
        put_share=(pp/(pp+cc)) if (pp+cc)>0 else None))
ORD={"DOWN10":0,"DN_SOME":1,"FLAT":2,"UP_SOME":3,"UP10":4}
print("  EARNINGS CELL, %d cases — the biggest BOUGHT put vs the biggest BOUGHT call" % len(rows))
print("  %-6s %-11s %-8s %7s %6s %11s %11s %7s %8s %7s" % (
  "sym","anchor","band","gap%","n_bot","big BOT put","big BOT call","put$sh","put OTM%","put mult"))
print("  "+"-"*104)
for r in sorted(rows,key=lambda x:(ORD[x["seg"]],x["gap"])):
    print("  %-6s %-11s %-8s %7.1f %6d %11s %11s %7s %8s %7s" % (
      r["sym"],r["anchor"],r["seg"],r["gap"],r["n_signed"],
      "%.0f"%r["big_put"],"%.0f"%r["big_call"],
      ("%.2f"%r["put_share"]) if r["put_share"] is not None else "-",
      ("%.1f"%r["put_otm"]) if r["put_otm"] is not None else "-",
      ("%.2fx"%r["put_mult"]) if r["put_mult"] is not None else "-"))
print()
print("  MEDIAN BY BAND (one case one vote)")
print("  %-9s %6s %12s %12s %9s %9s" % ("band","cases","big BOT put","big BOT call","put $share","put OTM%"))
by=defaultdict(list)
for r in rows: by[r["seg"]].append(r)
for b in ("DOWN10","DN_SOME","FLAT","UP_SOME","UP10"):
    v=by[b]
    if not v: continue
    ps=[x["put_share"] for x in v if x["put_share"] is not None]
    po=[x["put_otm"] for x in v if x["put_otm"] is not None]
    print("  %-9s %6d %12s %12s %9s %9s" % (b,len(v),
      "%.0f"%st.median([x["big_put"] for x in v]),
      "%.0f"%st.median([x["big_call"] for x in v]),
      ("%.2f"%st.median(ps)) if ps else "-",
      ("%.1f"%st.median(po)) if po else "-"))
