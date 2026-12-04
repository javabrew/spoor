"""LOOK at the UP10 cases, trade by trade. No statistics.

The user, 2026-11-10: "What AUC??? We are not measuring anything yet."

Right - there is no definition of a spoor yet, so there is nothing to score.
This just prints what the interesting CHOICES look like in the cases that went
up, ranked by reach rather than by size, with what each trade actually paid.
"""
import csv, math
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C and r["side"]=="C"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
# how many sessions before the anchor, and how isolated the strike is
ACT=defaultdict(set)
for r in R: ACT[(r["sym"],r["anchor"],r["expiry"],r["strike"])].add(r["date"])
up10=[k for k,v in C.items() if v["segment"]=="UP10" and k in B]
up10.sort(key=lambda k:-f(C[k]["gap"],0))
for k in up10:
    v=B[k]
    spot=[f(r["spot_at_trade"]) for r in v if f(r["spot_at_trade"])]
    print("="*112)
    print("%s  %s   gap %+.1f%%   spot %.2f -> last pre-anchor %.2f   %d call orders over %d sessions"
          % (k[0],k[1],f(C[k]["gap"]),spot[0] if spot else 0,spot[-1] if spot else 0,
             len(v),len({r["date"] for r in v})))
    # rank by REACH: strike distance in implied moves, the choice variable
    rows=[]
    for r in v:
        o=f(r["otm_at_trade"]); d=f(r["dte"]); px=f(r["price"],0)
        if o is None or not d: continue
        # crude implied move from the ATM-ish premium of this case
        rows.append((o,r))
    rows.sort(key=lambda t:-t[0])
    print("  %-11s %-11s %7s %6s %7s %8s %6s %-6s %-9s %6s %7s" % (
      "date","expiry","strike","OTM%","lots","$prem","lean","cond","structure","days","payoff"))
    shown=0
    for o,r in rows:
        if shown>=6: break
        cd={c for c in r["cond"].split(",") if c}
        struct = "PACKAGE" if cd & MULTI else ("auction" if cd & {"a","c"} else "outright")
        nd=len(ACT[(r["sym"],r["anchor"],r["expiry"],r["strike"])])
        mu=f(r["multiple"])
        print("  %-11s %-11s %7s %6.1f %7s %8.0f %6s %-6s %-9s %6d %7s" % (
          r["date"],r["expiry"],r["strike"].rstrip("0").rstrip("."),o,
          "%.0f"%f(r["lots"],0),f(r["premium"],0),(r["lean"] or "-"),
          (",".join(sorted(cd)) or "blank"),struct,nd,
          ("%.2fx"%mu) if mu is not None else "-"))
        shown+=1
    # and the single best payoff in the case, whatever its reach
    priced=[r for r in v if f(r["multiple"]) is not None]
    if priced:
        best=max(priced,key=lambda r:f(r["multiple"]))
        print("  best-paying call order in the case: %s %s%s  %.0f lots  $%.0f  ->  %.2fx"
              % (best["date"],best["strike"].rstrip("0").rstrip("."),"C",
                 f(best["lots"],0),f(best["premium"],0),f(best["multiple"])))
