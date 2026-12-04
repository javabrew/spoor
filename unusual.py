"""FIND THE UNUSUAL TRADE, THEN LOOK AT WHAT HAPPENED NEXT.

The user, 2026-11-08: "Like: oh, somebody bought 200 here when such and such
conditions, let's see what happens next, etc" / "Something unusual..."

Not the BIGGEST trade - the one that does not belong. Size is relative: 200 lots
in a contract that normally trades 2,000 is noise; 200 in one that has never
traded more than 3 is an event. So every order is scored against ITS OWN
CONTRACT and ITS OWN NAME, never against the universe.

UNUSUALNESS, each computed from data available AT THE TRADE:
  vs_contract   lots / that contract's median daily volume on PRIOR sessions
  vs_oi         lots / that contract's open interest the day before
  virgin        the contract had never printed before in this tape
  vs_name       premium / the name's median order premium so far
  orphan        distance in strikes to the nearest OTHER active strike that day
  late          minutes from the close (urgency shows up near the bell)

Then WHAT HAPPENED NEXT, which is hindsight and labels only: the stock over the
following sessions, the option's own realised multiple, and the anchor gap.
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
MULTI={"f","g","i","j","o","h","p"}
# EXCLUDE.json: cases with no ticks at all or a truncated tape (CLEANING.md)
import json as _j
HARD_EXCLUDE={(v["sym"],v["anchor"]) for v in _j.load(open(
    _os.path.join(SPOOR_HOME, "EXCLUDE.json"))).values()
    if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}; NOAGG={"a","c"}
MINPREM=float(sys.argv[1]) if len(sys.argv)>1 else 20000.0
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
def T(s): return dt.datetime.fromisoformat(s)
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
          "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
          "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
CLOSE=defaultdict(dict); OI=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        k=(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        c=f(r.get("close"),-1)
        if c>0: CLOSE[k][d]=c
        o_=f(r.get("open_interest"),-1)
        if o_>0: OI[k][d]=o_
LEAN={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r.get("lean") not in (None,""):
            LEAN[(r["sym"],r["date"],r["ts"],r["expiry"],"%g"%f(r["strike"]),r["side"])]=f(r["lean"])
except FileNotFoundError: pass
orders=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"px":0.0,"otm":None,"spot":0.0})
SPOT=defaultdict(dict)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv","p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=orders[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["cond"].add(r.get("cond",""))
        d["px"]=f(r["price"])
        sp=f(r.get("spot_at_trade"))
        if sp>0: d["spot"]=sp; SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
        ot=f(r.get("otm_at_trade"),-999)
        if ot!=-999: d["otm"]=ot
# per-contract prior daily volume, and per-name running median premium
CVOL=defaultdict(lambda: defaultdict(float))
for k,v in orders.items():
    CVOL[(k[0],k[1],k[4],k[5],k[6])][iso(k[2])]+=v["size"]
NAMEPREM=defaultdict(list)
for k,v in orders.items(): NAMEPREM[(k[0],k[1])].append(v["prem"])
# strikes active per (case, session, side)
ACT=defaultdict(set)
for k,v in orders.items(): ACT[(k[0],k[1],iso(k[2]),k[6])].add(k[5])
rows=[]
for k,v in orders.items():
    sym,anch,date,ts,exp,strike,side=k
    if iso(date)>=anch or v["prem"]<MINPREM: continue
    d0=iso(date)
    cv=CVOL[(sym,anch,exp,strike,side)]
    prior=[cv[d] for d in cv if d<d0]
    med=st.median(prior) if prior else 0.0
    vs_con=(v["size"]/med) if med>0 else None
    virgin=len(prior)==0
    oi=OI.get((sym,iso(exp),strike,side),{}).get(d0)
    vs_oi=(v["size"]/oi) if oi and oi>0 else None
    nm=st.median(NAMEPREM[(sym,anch)]) if NAMEPREM[(sym,anch)] else 0
    vs_name=(v["prem"]/nm) if nm>0 else None
    others=[x for x in ACT[(sym,anch,d0,side)] if abs(x-strike)>1e-9]
    orphan=min((abs(x-strike) for x in others),default=None)
    orph_pct=(100*orphan/v["spot"]) if (orphan is not None and v["spot"]>0) else None
    tm=T(ts); late=(20*60+0)-(tm.hour*60+tm.minute)     # minutes to 20:00 UTC close
    cl=CLOSE.get((sym,iso(exp),strike,side),{})
    on=[x for x in cl if x>=anch]
    mult=(cl[min(on)]/v["px"]) if (on and v["px"]>0) else None
    sp=SPOT.get((sym,anch),{})
    after=None
    if d0 in sp:
        nx=sorted(x for x in sp if x>d0)
        if nx: after=100*(sp[nx[-1]]/sp[d0]-1.0)
    cd={x for x in v["cond"] if x}
    rows.append(dict(sym=sym,anch=anch,date=d0,ts=ts,exp=iso(exp),strike=strike,side=side,
                     lots=v["size"],prem=v["prem"],px=v["px"],otm=v["otm"],
                     vs_con=vs_con,virgin=virgin,vs_oi=vs_oi,vs_name=vs_name,
                     orphan=orph_pct,late=late,mult=mult,after=after,
                     gap=GAP.get((sym,anch)),
                     leg="PKG" if (cd&MULTI) else ("xing" if (cd&NOAGG) else ("sgl" if cd else "?")),
                     lean=LEAN.get((sym,date,ts,exp,"%g"%strike,side))))
print("  %d orders >= $%s before their anchor" % (len(rows),f"{MINPREM:,.0f}"))
def show(title,sel,n=14):
    print("\n  %s" % title)
    print("  %-6s%-12s%-11s%-6s%6s%2s%6s%6s%8s%7s%7s%7s%6s%6s%7s%7s"
          % ("sym","anchor","session","time","strike","s","%OTM","lots","premium","vsCon","vsOI","vsName","orph","leg","stk+","payoff"))
    for r in sel[:n]:
        print("  %-6s%-12s%-11s%-6s%6g%2s%6s%6.0f%8s%7s%7s%7s%6s%6s%7s%7s"
              % (r["sym"],r["anch"],r["date"],r["ts"][11:16],r["strike"],r["side"],
                 ("%+.0f%%"%r["otm"]) if r["otm"] is not None else "?",
                 r["lots"],f"{r['prem']:,.0f}",
                 ("%.0fx"%r["vs_con"]) if r["vs_con"] else ("NEW" if r["virgin"] else "-"),
                 ("%.1fx"%r["vs_oi"]) if r["vs_oi"] else "-",
                 ("%.0fx"%r["vs_name"]) if r["vs_name"] else "-",
                 ("%.0f%%"%r["orphan"]) if r["orphan"] is not None else "-",
                 r["leg"],
                 ("%+.1f%%"%r["after"]) if r["after"] is not None else "-",
                 ("%.1fx"%r["mult"]) if r["mult"] is not None else "-"))
show("MOST UNUSUAL vs THE CONTRACT'S OWN PRIOR VOLUME",
     sorted([r for r in rows if r["vs_con"]],key=lambda r:-r["vs_con"]))
show("BIGGEST vs THE CONTRACT'S OPEN INTEREST (a new position dwarfing what exists)",
     sorted([r for r in rows if r["vs_oi"]],key=lambda r:-r["vs_oi"]))
show("VIRGIN CONTRACTS - never printed before, then this",
     sorted([r for r in rows if r["virgin"]],key=lambda r:-r["prem"]))
show("ORPHAN STRIKES - nothing else active anywhere near",
     sorted([r for r in rows if r["orphan"] is not None and r["orphan"]>=8],key=lambda r:-r["prem"]))
