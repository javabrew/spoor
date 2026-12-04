"""THE BIGGEST POST-FACTUM WINNER IN DOLLARS, not in multiple.

The user, 2026-11-08: "On OTM calls considering stock at the time, which one is
the biggest post-factum winner in $ ? That is where you look for spoors"

Ranking by MULTIPLE returned penny options: $0.01 paid on 3 lots returning 90x
is $267 of profit and tells us nothing. Ranking by DOLLARS PROFITED needs no
arbitrary premium floor - size enters the measure itself:

    profit = premium paid * (multiple - 1)
    multiple = REAL option close on the anchor session / price actually paid

OTM is judged by spot AT THAT TRADE (otm_at_trade, verified against
100*(strike/spot_at_trade-1) on all 120,619 rows).

This is hindsight and is ONLY a label. Leg type is reported, never assumed:
a coded multi-leg "winner" is a spread leg whose other side lost, so its
standalone profit is fiction.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
POOLS=["broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
       "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in POOLS:
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
CLOSE=defaultdict(dict)
for of in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/of)))
    except FileNotFoundError: continue
    for r in rdr:
        c=f(r.get("close"),-1)
        if c>0: CLOSE[(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"])][iso(r["date"])]=c
LEAN={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r.get("lean") not in (None,""):
            LEAN[(r["sym"],r["date"],r["ts"],r["expiry"],"%g"%f(r["strike"]),r["side"])]=f(r["lean"])
except FileNotFoundError: pass
o=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"otm":None,"px":0.0})
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if iso(r["date"])>=r["anchor"]: continue
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=o[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["cond"].add(r.get("cond",""))
        d["px"]=f(r["price"])
        ot=f(r.get("otm_at_trade"),-999)
        if ot!=-999: d["otm"]=ot
W=[]
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or v["otm"] is None or v["otm"]<=0 or v["px"]<=0: continue
    ser=CLOSE.get((sym,iso(exp),strike,"C"),{})
    on=[d for d in ser if d>=anch]
    if not on: continue
    c=ser[min(on)]; mult=c/v["px"]
    cd={x for x in v["cond"] if x}
    W.append(dict(sym=sym,anch=anch,date=date,ts=ts,exp=iso(exp),strike=strike,otm=v["otm"],
                  lots=v["size"],prem=v["prem"],px=v["px"],close=c,mult=mult,
                  profit=v["prem"]*(mult-1.0),
                  leg="MULTI" if (cd & MULTI) else ("no-aggr" if (cd & NOAGG) else ("single" if cd else "UNKNOWN")),
                  cond=",".join(sorted(cd)) or "''",
                  lean=LEAN.get((sym,date,ts,exp,"%g"%strike,side)),gap=GAP.get((sym,anch))))
print("  %d OTM call orders priceable at the anchor, %d cases" % (len(W),len({(r['sym'],r['anch']) for r in W})))
print()
print("  TOP 30 BY DOLLARS PROFITED  (premium paid x (multiple - 1))")
print("  %-6s%-12s%7s%-11s%-6s%7s%6s%7s%11s%7s%7s%6s%13s%9s"
      % ("sym","anchor","gap","session","time","strike","%OTM","lots","paid $","price","close","mult","PROFIT $","leg"))
for r in sorted(W,key=lambda z:-z["profit"])[:30]:
    print("  %-6s%-12s%7s%-11s%-6s%7g%6s%7.0f%11s%7.2f%7.2f%5.1fx%13s%9s"
          % (r["sym"],r["anch"],("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",
             iso(r["date"]),r["ts"][11:16],r["strike"],"%+.0f%%"%r["otm"],r["lots"],
             f"{r['prem']:,.0f}",r["px"],r["close"],r["mult"],f"{r['profit']:,.0f}",r["leg"]))
print()
print("  THE SAME, RESTRICTED TO NON-MULTILEG (a spread leg's standalone profit is fiction)")
S=[r for r in W if r["leg"]!="MULTI"]
print("  %-6s%-12s%7s%-11s%-6s%7s%6s%7s%11s%7s%6s%13s%9s%7s"
      % ("sym","anchor","gap","session","time","strike","%OTM","lots","paid $","price","mult","PROFIT $","leg","lean"))
for r in sorted(S,key=lambda z:-z["profit"])[:22]:
    print("  %-6s%-12s%7s%-11s%-6s%7g%6s%7.0f%11s%7.2f%5.1fx%13s%9s%7s"
          % (r["sym"],r["anch"],("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",
             iso(r["date"]),r["ts"][11:16],r["strike"],"%+.0f%%"%r["otm"],r["lots"],
             f"{r['prem']:,.0f}",r["px"],r["mult"],f"{r['profit']:,.0f}",r["leg"],
             ("%+.2f"%r["lean"]) if r["lean"] is not None else ""))
print()
print("  WHERE THE PROFIT IS CONCENTRATED")
tot=sum(r["profit"] for r in W if r["profit"]>0)
for n in (1,5,10,25,50):
    top=sorted(W,key=lambda z:-z["profit"])[:n]
    print("    top %-3d orders = $%-14s  %4.1f%% of all positive profit"
          % (n,f"{sum(r['profit'] for r in top):,.0f}",100*sum(r['profit'] for r in top)/tot))
print("    all positive profit            $%s" % f"{tot:,.0f}")
print("    total premium paid on OTM calls $%s" % f"{sum(r['prem'] for r in W):,.0f}")
print("    net across every OTM call order $%s" % f"{sum(r['profit'] for r in W):,.0f}")
