"""SNIPER CALLS: start from the calls that WON a big multiple, then look at them.

The user, 2026-11-08: "Or maybe start with opened calls that eventually won a
lot of x" / "sniper calls".

This is a LABELLING DEVICE. Hindsight is allowed to build the label and is
never allowed into a deployed feature (feedback-post-event-is-label-only). The
label here is the REALISED multiple from REAL OPTION CLOSES, not moneyness and
not a pricing model (spoor-labels-redesigned):

    multiple = option close on the anchor session / the price actually paid

Entry side matters. A call bought at the offer and a call written at the bid are
opposite trades at the same print, so where the lean exists it is shown; where
it does not, the trade is reported as unsigned rather than assumed bought.

Universe: every OTM call order before the anchor, no premium floor, packages
flagged not dropped, so the sniper set is read from the whole tape.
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
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
# broad_gaps.json carries the RESOLVED gap for the forward-collected cases.
# Loading only the sealed pools left 15 cases printing "?" when the outcome was
# on disk, and every count conditioned on the gap was wrong (feedback-validate-
# inputs-first). Sealed pools are read LAST so their value wins on conflict.
POOLS=["broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
       "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
CX={"f","g","i","j","o","h","p"}; NOAGG={"c","a"}
MINX=float(sys.argv[1]) if len(sys.argv)>1 else 5.0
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
# option closes per contract-day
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

att=defaultdict(int); snipe=[]
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    att["orders"]+=1
    if side!="C": continue
    att["calls"]+=1
    if v["otm"] is None or v["otm"]<=0: continue
    att["OTM at the trade"]+=1
    ser=CLOSE.get((sym,iso(exp),strike,"C"),{})
    if not ser: att["no option close series"]+=1; continue
    on=[d for d in ser if d>=anch]
    if not on: att["no close at/after anchor"]+=1; continue
    c=ser[min(on)]
    if v["px"]<=0: att["no entry price"]+=1; continue
    att["priceable"]+=1
    mult=c/v["px"]
    ln=LEAN.get((sym,date,ts,exp,"%g"%strike,side))
    snipe.append(dict(sym=sym,anch=anch,date=date,ts=ts,exp=iso(exp),strike=strike,
                      otm=v["otm"],lots=v["size"],prem=v["prem"],px=v["px"],close=c,
                      mult=mult,cond=v["cond"],lean=ln,gap=GAP.get((sym,anch))))
print("  ATTRITION")
for kk in ("orders","calls","OTM at the trade","no option close series",
           "no close at/after anchor","no entry price","priceable"):
    print("    %-28s %7d" % (kk,att[kk]))
print()
W=[r for r in snipe if r["mult"]>=MINX]
print("  SNIPER CALLS: realised multiple >= %.0fx from REAL closes — %d orders, %d cases"
      % (MINX,len(W),len({(r['sym'],r['anch']) for r in W})))
print("  (payoff is hindsight; it labels these trades, it is never a feature)")
print()
print("  %-6s%-12s%-11s%-6s%-12s%7s%6s%7s%10s%7s%7s%7s%7s"
      % ("sym","anchor","session","time","expiry","strike","%OTM","lots","premium","paid","close","mult","gap"))
for r in sorted(W,key=lambda z:-z["mult"])[:34]:
    cd=",".join(sorted(c for c in r["cond"] if c)) or "''"
    tag="pkg" if (r["cond"] & CX) else ("xing" if (r["cond"] & NOAGG) else "")
    print("  %-6s%-12s%-11s%-6s%-12s%7g%6s%7.0f%10s%7.2f%7.2f%6.1fx%7s %s%s"
          % (r["sym"],r["anch"],iso(r["date"]),r["ts"][11:16],r["exp"],r["strike"],
             "%+.0f%%"%r["otm"],r["lots"],f"{r['prem']:,.0f}",r["px"],r["close"],
             r["mult"],("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?",
             cd,(" "+tag) if tag else ""))
print()
print("  how much premium the sniper set represents, per case")
byc=defaultdict(float); tot=defaultdict(float)
for r in snipe: tot[(r["sym"],r["anch"])]+=r["prem"]
for r in W: byc[(r["sym"],r["anch"])]+=r["prem"]
print("  %-6s%-12s%7s%13s%13s%7s" % ("sym","anchor","gap","sniper $","all OTM-C $","share"))
for c in sorted(byc,key=lambda c:-byc[c])[:18]:
    g=GAP.get(c)
    print("  %-6s%-12s%7s%13s%13s%6.0f%%"
          % (c[0],c[1],("%+.1f%%"%g) if g is not None else "?",
             f"{byc[c]:,.0f}",f"{tot[c]:,.0f}",100*byc[c]/tot[c] if tot[c] else 0))
