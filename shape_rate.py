"""DOES THE WINNING SHAPE APPEAR IN FLATS AT THE SAME RATE?

The user, 2026-11-08: "The flats will not see any of good results. but are
similar trades are there in proportion of all trades"

Exactly the right framing. A flat case CANNOT produce a 4x winner - that is
arithmetic, which is why the roster-vs-flat outcome comparison was circular.
But a flat case CAN produce a trade that LOOKS identical at entry. If the shape
occurs as the same FRACTION of trades in flats as in winners, it is worthless.
If it is rarer in flats, that ratio is the lift.

THE SHAPE, entry-visible only - nothing from the outcome, no anchor date, no
next-session OI (feedback-post-event-is-label-only). Taken from what the 14
roster trades had in common:
    an OTM CALL, 1% to 15% OTM measured against spot AT THAT TRADE
    OUTRIGHT, by the exchange's own condition code
    >= 100 contracts
    >= $20,000 premium

Counted as a PROPORTION of each case's own orders, so a busy case cannot win on
volume - this is the control that six activity confounds in this project
required (iv-is-the-benchmark, spoor-trace-is-busyness).

Unit of observation is the CASE (feedback-one-stock-per-event); CIs are
case-level bootstraps.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
MINLOTS=int(sys.argv[1]) if len(sys.argv)>1 else 100
MINPREM=float(sys.argv[2]) if len(sys.argv)>2 else 20000.0
OTM_LO,OTM_HI=1.0,15.0
def segof(g):
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
C=defaultdict(lambda:{"all":0,"allC":0,"shape":0,"shapeprem":0.0,"allprem":0.0})
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if GAP.get((sym,anch)) is None: continue
    c=(sym,anch); C[c]["all"]+=1; C[c]["allprem"]+=v["prem"]
    if side!="C" or v["otm"] is None or v["otm"]<=0: continue
    C[c]["allC"]+=1
    if {x for x in v["cond"] if x} & MULTI: continue
    if not (OTM_LO<=v["otm"]<=OTM_HI): continue
    if v["size"]<MINLOTS or v["prem"]<MINPREM: continue
    C[c]["shape"]+=1; C[c]["shapeprem"]+=v["prem"]
R=[dict(case=c,gap=GAP[c],seg=segof(GAP[c]),n=v["shape"],
        rate_all=v["shape"]/v["all"] if v["all"] else 0,
        rate_C=v["shape"]/v["allC"] if v["allC"] else 0,
        premsh=v["shapeprem"]/v["allprem"] if v["allprem"] else 0,
        allord=v["all"],allC=v["allC"])
   for c,v in C.items() if v["allC"]>0]
print("  SHAPE = outright OTM call, %g-%g%% OTM at the trade, >=%d lots, >=$%s"
      % (OTM_LO,OTM_HI,MINLOTS,f"{MINPREM:,.0f}"))
print("  %d cases" % len(R))
print()
print("  %-10s%7s%9s%14s%17s%16s%13s"
      % ("segment","cases","% with","med orders","shape as %% of","shape as %% of","shape %% of"))
print("  %-10s%7s%9s%14s%17s%16s%13s"
      % ("","","any",">=1 shape","ALL orders","OTM-call orders","premium"))
for s2 in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    s=[r for r in R if r["seg"]==s2]
    if not s: continue
    has=[r for r in s if r["n"]>0]
    print("  %-10s%7d%8.0f%%%14.0f%16.2f%%%15.2f%%%12.1f%%"
          % (s2,len(s),100*len(has)/len(s),
             st.median([r["n"] for r in has]) if has else 0,
             100*st.mean([r["rate_all"] for r in s]),
             100*st.mean([r["rate_C"] for r in s]),
             100*st.mean([r["premsh"] for r in s])))
up=[r for r in R if r["seg"]=="UP10"]; fl=[r for r in R if r["seg"]=="FLAT"]
dn=[r for r in R if r["seg"] in ("DN_SOME","DOWN10")]
rnd=random.Random(5150)
def ci(a,b,key,fn=st.mean):
    d=fn([r[key] for r in a])-fn([r[key] for r in b]); z=[]
    for _ in range(10000):
        x=[rnd.choice(a) for _ in a]; y=[rnd.choice(b) for _ in b]
        z.append(fn([r[key] for r in x])-fn([r[key] for r in y]))
    z.sort(); return d,z[int(.025*len(z))],z[int(.975*len(z))]
print()
print("  THE COMPARISON THE USER ASKED FOR: the RATE, not the result")
for key,lab in (("rate_all","shape as a share of ALL orders"),
                ("rate_C","shape as a share of OTM-CALL orders"),
                ("premsh","shape as a share of PREMIUM")):
    print("  %s" % lab)
    for nm,a,b in (("UP10 vs FLAT",up,fl),("UP10 vs DOWN",up,dn),("DOWN vs FLAT",dn,fl)):
        d,lo,hi=ci(a,b,key)
        print("    %-16s %+7.3f pts   95%% CI [%+.3f, %+.3f]%s"
              % (nm,100*d,100*lo,100*hi,"  <- off zero" if (lo>0 or hi<0) else ""))
print()
print("  AND AS A LIFT: how much more often per order")
for key,lab in (("rate_all","of all orders"),("rate_C","of OTM-call orders")):
    a=st.mean([r[key] for r in up]); b=st.mean([r[key] for r in fl])
    print("    %-22s UP10 %.3f%%  FLAT %.3f%%  lift %.2fx"
          % (lab,100*a,100*b,(a/b) if b>0 else float("inf")))
print()
print("  HOW OFTEN DOES THE SHAPE FIRE AT ALL, and what does it cost in recall")
for s2 in ("UP10","FLAT"):
    s=[r for r in R if r["seg"]==s2]
    print("    %-6s cases with >=1 shape order: %d of %d (%.0f%%)"
          % (s2,sum(1 for r in s if r["n"]>0),len(s),100*sum(1 for r in s if r["n"]>0)/len(s)))
