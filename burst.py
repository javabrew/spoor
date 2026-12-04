"""IS THE TELL A BURST OR A BLOCK?  A trade-level property, invisible to any daily measure.

Reading the tape case by case, the UP cases' tells did not look like one big
order. They looked like a RUN OF FILLS in one contract inside a few minutes:
  AGIO  8 fills, 60-217 lots each, 16:03-16:04, all code 'n'
  ALAB  6 fills, 56-135 lots each, all at 14:32
  AXGN  200 orders in one session, clips to 2062
whereas several of the big FLAT/DOWN tells are a SINGLE print or an auction
cross. One actor working an order through the book leaves a run; a negotiated
block leaves one print.

Per case: take the meaningful tell (OTM call 3-20%, >=25 lots, biggest), then
count the other fills in THAT SAME CONTRACT within +/- WINDOW minutes, and
their total lots. Nothing is averaged across cases.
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
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
POOLS=["PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
CX={"f","g","i","j","o","h","p"}; NOAGG={"c","a"}
WIN=int(sys.argv[1]) if len(sys.argv)>1 else 10
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
def T(s): return dt.datetime.fromisoformat(s)
GAP={}
for p in POOLS:
    try:
        for c in json.load(open(H/p)): GAP[(c["sym"],c["anchor"])]=f(c.get("gap"))
    except Exception: pass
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
bycase=defaultdict(list)
for k,v in o.items(): bycase[(k[0],k[1])].append(dict(v,key=k))

print("  BURST vs BLOCK around each case's tell   window +/- %d min, same contract" % WIN)
print("  %-6s%-12s%7s%6s%7s%7s%7s%8s%8s%7s"
      % ("sym","anchor","gap","%OTM","lots","fills","runlot","span_s","share","code"))
rows=[]
for case in sorted(bycase, key=lambda c:-(GAP.get(c) if GAP.get(c) is not None else -999)):
    sym,anch=case; ords=bycase[case]; g=GAP.get(case)
    cand=[x for x in ords if x["key"][6]=="C" and not (x["cond"] & CX)
          and x["otm"] is not None and 3.0<=x["otm"]<=20.0 and x["size"]>=25]
    if not cand: continue
    b=max(cand,key=lambda x:x["size"])
    s,a,date,ts,exp,strike,side=b["key"]; t0=T(ts)
    same=[x for x in ords if (x["key"][4],x["key"][5],x["key"][6])==(exp,strike,side)
          and abs((T(x["key"][3])-t0).total_seconds())<=WIN*60]
    runlot=sum(x["size"] for x in same)
    span=(max(T(x["key"][3]) for x in same)-min(T(x["key"][3]) for x in same)).total_seconds()
    daytot=sum(x["size"] for x in ords
               if (x["key"][4],x["key"][5],x["key"][6])==(exp,strike,side) and x["key"][2]==date)
    cd=",".join(sorted(c for c in b["cond"] if c)) or "''"
    rows.append(dict(sym=sym,anch=anch,gap=g,otm=b["otm"],lots=b["size"],
                     fills=len(same),runlot=runlot,span=span,
                     share=(runlot/daytot) if daytot else 0,cd=cd))
    print("  %-6s%-12s%7s%6s%7.0f%7d%7.0f%8.0f%7.0f%%%7s"
          % (sym,anch,("%+.1f%%"%g) if g is not None else "?","%+.0f%%"%b["otm"],
             b["size"],len(same),runlot,span,100*rows[-1]["share"],cd))
k=[r for r in rows if r["gap"] is not None]
print("\n  READ, not an average: how many FILLS the tell sits inside")
for lab,fn in (("gap >= +10%",lambda r:r["gap"]>=10),("+3..10%",lambda r:3<=r["gap"]<10),
               ("flat -3..+3%",lambda r:-3<r["gap"]<3),("<= -3%",lambda r:r["gap"]<=-3)):
    s=[r for r in k if fn(r)]
    if not s: continue
    print("    %-14s n=%2d   median fills %3.0f   median run lots %6.0f   median span %5.0fs"
          % (lab,len(s),st.median([r["fills"] for r in s]),
             st.median([r["runlot"] for r in s]),st.median([r["span"] for r in s])))
