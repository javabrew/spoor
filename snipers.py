"""SNIPERS = the largest MULTIPLE that had real VOLUME behind it.

The user, 2026-11-08: "Snipers make the most $ (largest x with some volume)"

Ranking by dollar PROFIT picks near-the-money size (ORCL's 2,000-lot +4% calls).
Ranking by MULTIPLE alone picks penny options ($0.01 on 3 lots = 90x on $3).
The sniper is the intersection: a big multiple with enough size that someone
meant it.

Every row carries the PRE-ANCHOR DRIFT, because the multiple spans entry to the
post-event close and therefore collects whatever the stock did before the gap.
A 16x on a name that had already run 8% is not a sniper, it is a trend follower.
The DRIFT COLUMN IS THE TEST OF WHETHER THE EVENT PAID.

Leg type from the exchange's codes; a coded multi-leg row is a spread leg whose
other side lost, so its standalone multiple is fiction and it is marked.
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
exec(open("dollar_winner.py").read().split("W=[]")[0])
MINLOTS=int(sys.argv[1]) if len(sys.argv)>1 else 25
SPOT=defaultdict(dict)
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
W=[]
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or v["otm"] is None or v["otm"]<=0 or v["px"]<=0: continue
    ser=CLOSE.get((sym,iso(exp),strike,"C"),{})
    if anch not in ser: continue                       # price ON the anchor close
    sp=SPOT.get((sym,anch),{}); d0=iso(date)
    drift=None
    if d0 in sp:
        last=max(sp)
        if last>d0: drift=100.0*(sp[last]/sp[d0]-1.0)
    cd={x for x in v["cond"] if x}
    mult=ser[anch]/v["px"]
    W.append(dict(sym=sym,anch=anch,date=date,ts=ts,exp=iso(exp),strike=strike,otm=v["otm"],
                  lots=v["size"],prem=v["prem"],px=v["px"],close=ser[anch],mult=mult,
                  profit=v["prem"]*(mult-1.0),drift=drift,gap=GAP.get((sym,anch)),
                  multi=bool(cd & MULTI),cond=",".join(sorted(cd)) or "''",
                  lean=LEAN.get((sym,date,ts,exp,"%g"%strike,side))))
print("  %d OTM call orders priced on the anchor close" % len(W))
print()
for FLOOR in (25,100,250):
    S=[r for r in W if r["lots"]>=FLOOR and not r["multi"]]
    print("  SNIPERS at >= %d lots, outright: top 12 by MULTIPLE  (%d qualify, %d cases)"
          % (FLOOR,len(S),len({(r['sym'],r['anch']) for r in S})))
    print("  %-6s%-12s%-11s%7s%6s%7s%10s%7s%7s%6s%11s%8s%7s%6s"
          % ("sym","anchor","session","strike","%OTM","lots","paid $","price","close","mult","PROFIT $","drift","gap","code"))
    for r in sorted(S,key=lambda z:-z["mult"])[:12]:
        print("  %-6s%-12s%-11s%7g%6s%7.0f%10s%7.2f%7.2f%5.1fx%11s%7s%7s%6s"
              % (r["sym"],r["anch"],iso(r["date"]),r["strike"],"%+.0f%%"%r["otm"],r["lots"],
                 f"{r['prem']:,.0f}",r["px"],r["close"],r["mult"],f"{r['profit']:,.0f}",
                 ("%+.1f%%"%r["drift"]) if r["drift"] is not None else "?",
                 ("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",r["cond"]))
    print()
print("  DID THE EVENT PAY, OR HAD THE STOCK ALREADY RUN?  snipers >= 100 lots, mult >= 4x")
S=[r for r in W if r["lots"]>=100 and not r["multi"] and r["mult"]>=4.0 and r["drift"] is not None]
print("    %d sniper orders, %d cases" % (len(S),len({(r['sym'],r['anch']) for r in S})))
if S:
    print("    median pre-anchor drift %+.2f%%   median gap %+.1f%%"
          % (st.median([r["drift"] for r in S]),st.median([r["gap"] for r in S if r["gap"] is not None])))
    nd=[r for r in S if abs(r["drift"])<=2.0]
    print("    of those, with the stock NOT already run (|drift| <= 2%%): %d orders, %d cases"
          % (len(nd),len({(r['sym'],r['anch']) for r in nd})))
    print("    %-6s%-12s%-11s%7s%6s%7s%11s%6s%8s%7s%8s" % ("sym","anchor","session","strike","%OTM","lots","paid $","mult","drift","gap","T-"))
    for r in sorted(nd,key=lambda z:-z["mult"]):
        sess=sorted({iso(x["date"]) for x in W if (x["sym"],x["anch"])==(r["sym"],r["anch"])})
        tn=len([d for d in sess if d>=iso(r["date"])])
        print("    %-6s%-12s%-11s%7g%6s%7.0f%11s%5.1fx%8s%7s%8d"
              % (r["sym"],r["anch"],iso(r["date"]),r["strike"],"%+.0f%%"%r["otm"],r["lots"],
                 f"{r['prem']:,.0f}",r["mult"],"%+.1f%%"%r["drift"],
                 ("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",tn))
