"""THE ROSTER: trades that look informed, and what they made in total.

The user, 2026-11-08: "I just want to see informed make > 500K total, 1 -10 mil
is ok also"

Screen, all of it visible AT THE TRADE except the payoff:
  directional  an OTM option - a call before an UP gap, a put before a DOWN gap
               (OTM judged by spot AT THAT TRADE)
  outright     not a leg of a package, by the exchange's own condition code
  real size    >= MINLOTS contracts, so it is not a lottery ticket
  it worked    realised multiple >= MINX from the REAL option close on the
               anchor session
  the EVENT paid, not a trend: pre-anchor drift within +/-DRIFT, so the stock
               had not already made the move they were holding for

The payoff is hindsight and labels the roster; it is not a feature. Both wings
are shown because informed trading is not call-only.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, json, pathlib, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
MINLOTS=int(sys.argv[1]) if len(sys.argv)>1 else 100
MINX=float(sys.argv[2]) if len(sys.argv)>2 else 3.0
DRIFT=float(sys.argv[3]) if len(sys.argv)>3 else 3.0
SPOT=defaultdict(dict)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
rows=[]
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    g=GAP.get((sym,anch))
    if g is None or v["px"]<=0 or v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    if v["size"]<MINLOTS: continue
    if side=="C" and g<3: continue                 # a call needs an up move
    if side=="P" and g>-3: continue                # a put needs a down move
    ser=CLOSE.get((sym,iso(exp),strike,side),{})
    if anch not in ser: continue
    mult=ser[anch]/v["px"]
    if mult<MINX: continue
    sp=SPOT.get((sym,anch),{}); d0=iso(date)
    if d0 not in sp: continue
    last=max(sp)
    if last<=d0: continue
    dr=100.0*(sp[last]/sp[d0]-1.0)
    if abs(dr)>DRIFT: continue
    sess=sorted(sp)
    rows.append(dict(sym=sym,anch=anch,date=d0,ts=ts,exp=iso(exp),strike=strike,side=side,
                     otm=v["otm"],lots=v["size"],prem=v["prem"],px=v["px"],close=ser[anch],
                     mult=mult,profit=v["prem"]*(mult-1.0),drift=dr,gap=g,
                     tn=len([d for d in sess if d>=d0]),
                     cond=",".join(sorted(x for x in v["cond"] if x)) or "''",
                     lean=LEAN.get((sym,date,ts,exp,"%g"%strike,side))))
print("  SCREEN: OTM %s, outright, >=%d lots, >=%.0fx realised, |pre-anchor drift| <= %.0f%%"
      % ("call before an up gap / put before a down gap",MINLOTS,MINX,DRIFT))
print("  %d trades, %d cases" % (len(rows),len({(r['sym'],r['anch']) for r in rows})))
print()
print("  %-6s%-12s%-11s%4s%-12s%7s%3s%6s%7s%11s%7s%6s%12s%7s%7s"
      % ("sym","anchor","entry","T-","expiry","strike","sd","%OTM","lots","paid $","price","mult","PROFIT $","drift","gap"))
byc=defaultdict(float); stake=defaultdict(float)
for r in sorted(rows,key=lambda z:(-z["profit"])):
    byc[(r["sym"],r["anch"])]+=r["profit"]; stake[(r["sym"],r["anch"])]+=r["prem"]
    print("  %-6s%-12s%-11s%4d%-12s%7g%3s%6s%7.0f%11s%7.2f%5.1fx%12s%7s%7s"
          % (r["sym"],r["anch"],r["date"],r["tn"],r["exp"],r["strike"],r["side"],
             "%+.0f%%"%r["otm"],r["lots"],f"{r['prem']:,.0f}",r["px"],r["mult"],
             f"{r['profit']:,.0f}","%+.1f%%"%r["drift"],"%+.1f%%"%r["gap"]))
print()
print("  BY CASE")
print("  %-6s%-12s%8s%7s%14s%14s%8s" % ("sym","anchor","gap","trades","staked $","PROFIT $","mult"))
for c in sorted(byc,key=lambda c:-byc[c]):
    n=sum(1 for r in rows if (r["sym"],r["anch"])==c)
    print("  %-6s%-12s%+7.1f%%%7d%14s%14s%7.1fx"
          % (c[0],c[1],GAP[c],n,f"{stake[c]:,.0f}",f"{byc[c]:,.0f}",1+byc[c]/stake[c]))
TP=sum(byc.values()); TS=sum(stake.values())
print("  %-6s%-12s%8s%7d%14s%14s%7.1fx" % ("TOTAL","","",len(rows),f"{TS:,.0f}",f"{TP:,.0f}",1+TP/TS if TS else 0))
print()
print("  THEIR TOTAL PROFIT: $%s on $%s staked" % (f"{TP:,.0f}",f"{TS:,.0f}"))
