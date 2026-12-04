"""CASE BY CASE, TRADE BY TRADE. No averaging, no cross-case statistics.

The user, 2026-11-08: "Case by case and trade by trade not averaging blindly."
and "We need to look at the entire tape and look for spoors."

One block per case. Inside it, the case's own largest INDIVIDUAL ORDERS in TIME
ORDER, each with its contract, clip, premium, price, leg-type code and quote
lean where one exists. Below that, the session path of whichever contract
carries the biggest order, so the approach to the anchor is visible as trades
rather than as a statistic.

Nothing is filtered by premium, moneyness or side. Anchor-session prints are
dropped (feedback-drop-anchor-day-rows). Outcome printed in the header so the
read can be checked afterwards, never used to choose what to show.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
# broad_gaps.json carries the RESOLVED gap for the forward-collected cases.
# Loading only the sealed pools left 15 cases printing "?" when the outcome was
# on disk, and every count conditioned on the gap was wrong (feedback-validate-
# inputs-first). Sealed pools are read LAST so their value wins on conflict.
POOLS=["broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
       "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
CX={"f","g","i","j","o","h","p"}; NOAGG={"c","a"}
NTOP=int(sys.argv[1]) if len(sys.argv)>1 else 10
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in POOLS:
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None:
                GAP[(c["sym"],c["anchor"])]=f(c.get("gap"))
    except Exception: pass
LEAN={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r.get("lean") not in (None,""):
            LEAN[(r["sym"],r["date"],r["ts"],r["expiry"],"%g"%f(r["strike"]),r["side"])]=f(r["lean"])
except FileNotFoundError: pass

o=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"otm":None,"px":0.0,"n":0})
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if iso(r["date"])>=r["anchor"]: continue
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=o[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["n"]+=1
        d["cond"].add(r.get("cond","")); d["px"]=f(r["price"])
        ot=f(r.get("otm_at_trade"),-999)
        if ot!=-999: d["otm"]=ot
bycase=defaultdict(list)
for k,v in o.items(): bycase[(k[0],k[1])].append(dict(v,key=k))

for case in sorted(bycase, key=lambda c:(c[0])):
    sym,anch=case; ords=bycase[case]
    g=GAP.get(case)
    tot=sum(x["prem"] for x in ords)
    sess=sorted({x["key"][2] for x in ords})
    print("="*104)
    print("CASE %-6s anchor %s   gap %-8s   %d orders, $%s total, %d sessions %s..%s"
          % (sym,anch,("%+.1f%%"%g) if g is not None else "?",
             len(ords), f"{tot:,.0f}", len(sess), iso(sess[0]) if sess else "-",
             iso(sess[-1]) if sess else "-"))
    top=sorted(ords,key=lambda x:-x["prem"])[:NTOP]
    tkeys={x["key"] for x in top}
    print("  ITS %d LARGEST ORDERS, IN TIME ORDER" % len(top))
    print("  %-11s%-6s%-12s%8s%3s%7s%8s%8s%12s%7s%7s"
          % ("session","time","expiry","strike","sd","%OTM","lots","price","premium","code","lean"))
    for x in sorted(top,key=lambda z:(z["key"][2],z["key"][3])):
        s,a,date,ts,exp,strike,side=x["key"]
        cd=",".join(sorted(c for c in x["cond"] if c)) or "''"
        tag="pkg" if (x["cond"] & CX) else ("xing" if (x["cond"] & NOAGG) else "")
        ln=LEAN.get((sym,date,ts,exp,"%g"%strike,side))
        print("  %-11s%-6s%-12s%8g%3s%7s%8.0f%8.2f%12s%7s%7s %s"
              % (iso(date),ts[11:16],iso(exp),strike,side,
                 ("%+.0f%%"%x["otm"]) if x["otm"] is not None else "?",
                 x["size"],x["px"],f"{x['prem']:,.0f}",cd,
                 ("%+.2f"%ln) if ln is not None else "", tag))
    # session path of the contract carrying the single biggest order
    big=max(ords,key=lambda x:x["prem"])
    bk=(big["key"][4],big["key"][5],big["key"][6])
    path=defaultdict(lambda:[0,0.0,0.0,0.0])
    for x in ords:
        if (x["key"][4],x["key"][5],x["key"][6])==bk:
            p=path[x["key"][2]]
            p[0]+=1; p[1]+=x["size"]; p[2]+=x["prem"]; p[3]=max(p[3],x["size"])
    print("  APPROACH IN THAT CONTRACT  %s %g%s" % (iso(bk[0]),bk[1],bk[2]))
    print("    %-11s%8s%9s%14s%10s" % ("session","orders","lots","premium","top clip"))
    for d in sorted(path):
        p=path[d]
        print("    %-11s%8d%9.0f%14s%10.0f" % (iso(d),p[0],p[1],f"{p[2]:,.0f}",p[3]))
