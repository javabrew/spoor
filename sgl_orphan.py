"""SINGLE-LEG SIZE IN AN ORPHAN STRIKE — then what happened next.

Reading the unusual-trade tables trade by trade (the user: "oh, somebody bought
200 here when such and such conditions, let's see what happens next"), one thing
separated: nearly every UNUSUAL trade is a PKG - a multi-leg package. HAS's
3,000-lot virgin 105P at $2.58M, XYZ's three 5,906-lot legs at one timestamp,
ORCL's 560x560 straddle. Their standalone payoffs (0.2-0.6x) are meaningless
because the other leg made it up.

The exception was AXGN: 1862 + 2062 + 222 lots of 35C, SINGLE-LEG by OPRA code,
in a strike with nothing else active within 13%, $2.4M in one session, and the
stock gapped +31.3%.

So the candidate signature, all of it visible at the trade:
    SINGLE LEG      an OPRA code that is not multi-leg and not a cross/auction
    ORPHAN          no other strike active that session within ORPH% of spot
    REAL SIZE       >= MINPREM
and then: what happened next.

No averaging. Every qualifying trade is listed with its own outcome.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("unusual.py").read().split("print(\"  %d orders >= $%s before their anchor\"")[0])
ORPH=float(sys.argv[2]) if len(sys.argv)>2 else 8.0
S=[r for r in rows if r["leg"]=="sgl" and r["orphan"] is not None and r["orphan"]>=ORPH]
print("  SINGLE-LEG + ORPHAN (>= %.0f%% to the nearest other active strike) + >= $%s"
      % (ORPH,f"{MINPREM:,.0f}"))
print("  %d trades, %d cases" % (len(S),len({(r['sym'],r['anch']) for r in S})))
print()
print("  %-6s%-12s%-11s%-6s%6s%2s%6s%7s%11s%6s%7s%8s%8s"
      % ("sym","anchor","session","time","strike","s","%OTM","lots","premium","orph","payoff","gap","made$"))
for r in sorted(S,key=lambda r:-r["prem"]):
    made=(r["prem"]*(r["mult"]-1)) if r["mult"] is not None else None
    print("  %-6s%-12s%-11s%-6s%6g%2s%6s%7.0f%11s%6s%7s%8s%8s"
          % (r["sym"],r["anch"],r["date"],r["ts"][11:16],r["strike"],r["side"],
             ("%+.0f%%"%r["otm"]) if r["otm"] is not None else "?",r["lots"],
             f"{r['prem']:,.0f}","%.0f%%"%r["orphan"],
             ("%.1fx"%r["mult"]) if r["mult"] is not None else "-",
             ("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",
             f"{made:,.0f}" if made is not None else "-"))
print()
print("  WHAT HAPPENED NEXT, per case — one line per (stock, event)")
byc=defaultdict(list)
for r in S: byc[(r["sym"],r["anch"])].append(r)
print("  %-6s%-12s%8s%8s%12s%12s%9s" % ("sym","anchor","gap","trades","staked $","made $","mult"))
tp=ts_=0.0; wins=0
for c,lst in sorted(byc.items(),key=lambda t:-(t[1][0]["gap"] if t[1][0]["gap"] is not None else -999)):
    st_=sum(r["prem"] for r in lst)
    md=sum(r["prem"]*(r["mult"]-1) for r in lst if r["mult"] is not None)
    g=lst[0]["gap"]
    if any(r["mult"] is not None for r in lst):
        tp+=md; ts_+=st_
        if md>0: wins+=1
    print("  %-6s%-12s%8s%8d%12s%12s%8s"
          % (c[0],c[1],("%+.1f%%"%g) if g is not None else "?",len(lst),
             f"{st_:,.0f}",f"{md:,.0f}",("%.1fx"%(1+md/st_)) if st_ else "-"))
print("  %-6s%-12s%8s%8d%12s%12s%8s" % ("TOTAL","","",len(S),f"{ts_:,.0f}",f"{tp:,.0f}",
      ("%.2fx"%(1+tp/ts_)) if ts_ else "-"))
print()
print("  cases where this signature MADE money: %d of %d" % (wins,len(byc)))
print()
print("  AND THE CONTROL: the SAME size and orphan test on PACKAGES")
P=[r for r in rows if r["leg"]=="PKG" and r["orphan"] is not None and r["orphan"]>=ORPH]
pm=[r["prem"]*(r["mult"]-1) for r in P if r["mult"] is not None]
ps=[r["prem"] for r in P if r["mult"] is not None]
print("    PKG: %d trades, %d cases, staked $%s, made $%s = %.2fx"
      % (len(P),len({(r['sym'],r['anch']) for r in P}),f"{sum(ps):,.0f}",f"{sum(pm):,.0f}",
         1+sum(pm)/sum(ps) if ps else 0))
X=[r for r in rows if r["leg"]=="xing" and r["orphan"] is not None and r["orphan"]>=ORPH]
xm=[r["prem"]*(r["mult"]-1) for r in X if r["mult"] is not None]
xs=[r["prem"] for r in X if r["mult"] is not None]
print("    cross/auction: %d trades, staked $%s, made $%s = %.2fx"
      % (len(X),f"{sum(xs):,.0f}",f"{sum(xm):,.0f}",1+sum(xm)/sum(xs) if xs else 0))
U=[r for r in rows if r["leg"]=="?" and r["orphan"] is not None and r["orphan"]>=ORPH]
um=[r["prem"]*(r["mult"]-1) for r in U if r["mult"] is not None]
us=[r["prem"] for r in U if r["mult"] is not None]
print("    UNKNOWN code: %d trades, staked $%s, made $%s = %.2fx"
      % (len(U),f"{sum(us):,.0f}",f"{sum(um):,.0f}",1+sum(um)/sum(us) if us else 0))
