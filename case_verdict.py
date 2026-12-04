"""One row per case, carrying that case's OWN biggest outright trade.

Not an average: each row is a specific trade in a specific contract, plus how
that contract's premium on that session compares with its OWN earlier sessions.
Packages (exchange leg-type flags) are excluded from the pick because a spread
leg is not a directional act; they are counted so the exclusion is visible.

Columns
  T-n     sessions before the anchor that the trade printed (1 = the eve)
  own     that session's premium in that contract / median of its EARLIER
          sessions in the same contract ('-' = first session it printed)
  peak    T-n of the contract's own busiest session (is the trade AT the peak?)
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
# broad_gaps.json carries the RESOLVED gap for the forward-collected cases.
# Loading only the sealed pools left 15 cases printing "?" when the outcome was
# on disk, and every count conditioned on the gap was wrong (feedback-validate-
# inputs-first). Sealed pools are read LAST so their value wins on conflict.
POOLS=["broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
       "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
CX={"f","g","i","j","o","h","p"}; NOAGG={"c","a"}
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

print("  %-6s%-12s%7s%4s%4s%6s%8s%11s%6s%7s%6s%6s%7s"
      % ("sym","anchor","gap","sd","T-","%OTM","lots","premium","code","own","peak","sess","pkg%"))
rows=[]
for case in sorted(bycase, key=lambda c:-(GAP.get(c) if GAP.get(c) is not None else -999)):
    sym,anch=case; ords=bycase[case]; g=GAP.get(case)
    sess=sorted({x["key"][2] for x in ords})
    npkg=sum(1 for x in ords if x["cond"] & CX)
    out=[x for x in ords if not (x["cond"] & CX)]
    if not out:
        print("  %-6s%-12s%7s  -- every order is a package leg --"
              % (sym,anch,("%+.1f%%"%g) if g is not None else "?")); continue
    b=max(out,key=lambda x:x["prem"])
    s,a,date,ts,exp,strike,side=b["key"]
    tn=len([d for d in sess if d>=date])          # 1 = last session before anchor
    ck=(exp,strike,side)
    path=defaultdict(float)
    for x in ords:
        if (x["key"][4],x["key"][5],x["key"][6])==ck: path[x["key"][2]]+=x["prem"]
    ds=sorted(path); earlier=[path[d] for d in ds if d<date]
    own=(path[date]/st.median(earlier)) if earlier and st.median(earlier)>0 else None
    pk=max(path,key=path.get); pkn=len([d for d in sess if d>=pk])
    cd=",".join(sorted(c for c in b["cond"] if c)) or "''"
    print("  %-6s%-12s%7s%4s%4d%6s%8.0f%11s%6s%7s%6d%6d%6.0f%%"
          % (sym,anch,("%+.1f%%"%g) if g is not None else "?",side,tn,
             ("%+.0f%%"%b["otm"]) if b["otm"] is not None else "?",
             b["size"],f"{b['prem']:,.0f}",cd,
             ("%.0fx"%own) if own else "-", pkn, len(sess), 100*npkg/len(ords)))
