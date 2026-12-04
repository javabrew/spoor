"""EVERY TRADE IN ONE NAME, with everything we know about it.

The user, 2026-11-08: "If I were you, I would go trade by trade within a name
with all the data we now have and try to identify specific directional spoor
trades with high probability." And: "It has no opinion about which way. That
makes little sense. Informed knows what he is doing."

The second remark resolves the first. An informed trader IS directional. What is
directionless is the AGGREGATE - because informed trades are a handful among
thousands of hedges, spread legs, market-making prints and wrong-way
speculation. Averaging them produces 0.504 no matter how right the informed are.
So the instrument has to be a READING of individual trades, not a statistic.

Per ORDER: timestamp, contract, moneyness AT THAT TRADE, clip, premium, price
against the contract's day range, the OPRA leg-type code, the quote lean where
one exists, the contract's OI build, and what the trade eventually made.

Usage: python3.12 dossier.py SYM ANCHOR [MINPREM]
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
SYM=sys.argv[1] if len(sys.argv)>1 else "HRI"
ANC=sys.argv[2] if len(sys.argv)>2 else "2026-10-27"
MINPREM=float(sys.argv[3]) if len(sys.argv)>3 else 2000.0
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP=None
for p in ("broad_gaps.json","PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
          "TEST328_sealed.json","HOLDOUT_sealed.json","earn5m_draw.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("sym")==SYM and c.get("anchor")==ANC and c.get("gap") is not None:
                GAP=f(c["gap"])
    except Exception: pass
CLOSE=defaultdict(dict); VOL=defaultdict(dict); OI=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        if r["sym"]!=SYM: continue
        k=(iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        c=f(r.get("close"),-1)
        if c>0: CLOSE[k][d]=c
        v=f(r.get("volume"),-1)
        if v>=0: VOL[k][d]=v
        o_=f(r.get("open_interest"),-1)
        if o_>0: OI[k][d]=o_
LEAN={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r["sym"]==SYM and r.get("lean") not in (None,""):
            LEAN[(r["date"],r["ts"],r["expiry"],"%g"%f(r["strike"]),r["side"])]=(f(r["lean"]),r.get("aggr",""))
except FileNotFoundError: pass
orders=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"px":0.0,"otm":None,"n":0,"spot":0.0,"exch":set()})
rng=defaultdict(lambda: [1e18,-1e18])
for t in ("ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if r["sym"]!=SYM or r["anchor"]!=ANC: continue
        k=(r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=orders[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["n"]+=1
        d["cond"].add(r.get("cond","")); d["px"]=f(r["price"]); d["exch"].add(r.get("exch",""))
        sp=f(r.get("spot_at_trade"))
        if sp>0: d["spot"]=sp
        ot=f(r.get("otm_at_trade"),-999)
        if ot!=-999: d["otm"]=ot
        rk=(r["date"],r["expiry"],f(r["strike"]),r["side"])
        p=f(r["price"]); rng[rk][0]=min(rng[rk][0],p); rng[rk][1]=max(rng[rk][1],p)
print("  %s anchor %s   gap %s   %d orders in the tape"
      % (SYM,ANC,("%+.1f%%"%GAP) if GAP is not None else "?",len(orders)))
sel={k:v for k,v in orders.items() if iso(k[0])<ANC and v["prem"]>=MINPREM}
print("  showing %d orders >= $%s, before the anchor session\n" % (len(sel),f"{MINPREM:,.0f}"))
print("  %-11s%-6s%-12s%6s%2s%6s%7s%10s%7s%6s%6s%5s%7s%8s%7s"
      % ("session","time","expiry","strike","s","%OTM","lots","premium","price","inday","dOI","leg","lean","payoff","made$"))
tot=defaultdict(float)
for k in sorted(sel,key=lambda k:(k[0],k[1])):
    v=sel[k]; date,ts,exp,strike,side=k
    ck=(iso(exp),strike,side); d0=iso(date)
    lo,hi=rng[(date,exp,strike,side)]
    inday="-" if hi<=lo else "%.0f%%" % (100*(v["px"]-lo)/(hi-lo))
    ser=OI.get(ck,{}); nx=sorted(x for x in ser if x>d0)
    doi=(ser[nx[0]]-ser[d0]) if (d0 in ser and nx) else None
    cd={x for x in v["cond"] if x}
    leg="PKG" if (cd & MULTI) else ("xing" if (cd & NOAGG) else ("sgl" if cd else "?"))
    ln=LEAN.get((date,ts,exp,"%g"%strike,side))
    cl=CLOSE.get(ck,{})
    on=[x for x in cl if x>=ANC]
    mult=(cl[min(on)]/v["px"]) if (on and v["px"]>0) else None
    made=(v["prem"]*(mult-1)) if mult is not None else None
    if made is not None: tot[leg]+=made
    print("  %-11s%-6s%-12s%6g%2s%6s%7.0f%10s%7.2f%6s%6s%5s%7s%8s%7s"
          % (d0,ts[11:16],iso(exp),strike,side,
             ("%+.0f%%"%v["otm"]) if v["otm"] is not None else "?",
             v["size"],f"{v['prem']:,.0f}",v["px"],inday,
             ("%+.0f"%doi) if doi is not None else "-",leg,
             ("%+.2f"%ln[0]) if ln else "",
             ("%.1fx"%mult) if mult is not None else "-",
             f"{made:,.0f}" if made is not None else "-"))
print("\n  P&L BY LEG TYPE (payoff is hindsight; it labels the trades)")
for leg,v in sorted(tot.items(),key=lambda t:-t[1]):
    print("    %-6s %14s" % (leg,f"{v:,.0f}"))
