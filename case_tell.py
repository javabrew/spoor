"""THE TELL per case: meaningful in SIZE and in STRIKE. Not the largest order.

The user, 2026-11-08: "Largest may not be the tells. Meaningful in size and
strike, yes."

Picking by absolute premium returned deep-ITM calls (a stock substitute, no
leverage, no information) and large institutional puts (hedges). Neither is a
directional tell. So:

  STRIKE must matter: an OTM call in the band where leverage is real.
      ~8% OTM is optimal, half the expected move; past ~16-20% you cannot exit
      when wrong (otm-strike-choice). Band taken as +3% .. +20%.
  SIZE must matter RELATIVE TO THAT CONTRACT: lots on this session divided by
      the contract's own median earlier session. An absolute premium ranks
      liquid names; a contract that normally trades 3 lots and suddenly trades
      300 is the event (spoor-within-case-ramp, chain-share-is-thinness).

Packages excluded by the exchange leg-type flag. Anchor session dropped.
Outcome printed last, used for nothing in the pick.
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
OTM_LO,OTM_HI=3.0,20.0
MINLOTS=int(sys.argv[1]) if len(sys.argv)>1 else 25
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

print("  THE TELL: OTM call %g-%g%%, >= %d lots, ranked by size vs that contract's OWN baseline"
      % (OTM_LO,OTM_HI,MINLOTS))
print("  %-6s%-12s%7s%4s%6s%7s%10s%8s%7s%7s%6s"
      % ("sym","anchor","gap","T-","%OTM","lots","premium","ownx","code","lean","nsess"))
LEAN={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        if r.get("lean") not in (None,""):
            LEAN[(r["sym"],r["date"],r["ts"],r["expiry"],"%g"%f(r["strike"]),r["side"])]=f(r["lean"])
except FileNotFoundError: pass
nofind=[]
for case in sorted(bycase, key=lambda c:-(GAP.get(c) if GAP.get(c) is not None else -999)):
    sym,anch=case; ords=bycase[case]; g=GAP.get(case)
    sess=sorted({x["key"][2] for x in ords})
    cand=[]
    for x in ords:
        s,a,date,ts,exp,strike,side=x["key"]
        if side!="C" or (x["cond"] & CX): continue
        if x["otm"] is None or not (OTM_LO<=x["otm"]<=OTM_HI): continue
        if x["size"]<MINLOTS: continue
        ck=(exp,strike,side)
        path=defaultdict(float)
        for y in ords:
            if (y["key"][4],y["key"][5],y["key"][6])==ck: path[y["key"][2]]+=y["size"]
        earlier=[path[d] for d in sorted(path) if d<date]
        m=st.median(earlier) if earlier else 0.0
        ownx=(path[date]/m) if m>0 else None        # None = contract's first session
        cand.append((ownx,x,ownx is None))
    if not cand: nofind.append((sym,anch,g)); continue
    # RANK BY SIZE within the meaningful strike band. Ranking by own-multiple
    # with first-appearance treated as infinite selected the EARLIEST session in
    # every case - the opposite of an approach to the anchor. ownx is reported as
    # a descriptor, never as the ranking key.
    ownx,b,fresh=max(cand,key=lambda t:t[1]["size"])
    s,a,date,ts,exp,strike,side=b["key"]
    tn=len([d for d in sess if d>=date])
    ln=LEAN.get((sym,date,ts,exp,"%g"%strike,side))
    cd=",".join(sorted(c for c in b["cond"] if c)) or "''"
    print("  %-6s%-12s%7s%4d%6s%7.0f%10s%8s%7s%7s%6d"
          % (sym,anch,("%+.1f%%"%g) if g is not None else "?",tn,
             "%+.0f%%"%b["otm"],b["size"],f"{b['prem']:,.0f}",
             "NEW" if fresh else "%.0fx"%ownx, cd,
             ("%+.2f"%ln) if ln is not None else "", len(sess)))
print("\n  NO QUALIFYING TELL (%d cases): %s"
      % (len(nofind), ", ".join("%s %s"%(s,("%+.1f%%"%x) if x is not None else "?") for s,a,x in nofind)))
