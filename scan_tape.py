"""FULL-TAPE SPOOR SCAN. Every contract. No pre-filtering.

The user, 2026-11-08: "We need to look at the entire tape and look for spoors,
how many times I told you that."

Every prior pass narrowed first - $5k premium floor, OTM only, calls only,
outright only, OI-opening only - and then measured whatever survived. That
discards the tape before looking at it. This script does the opposite: it builds
the per-session order sequence for EVERY contract that prints at all, scores the
shape, and only then reports what the shape correlates with.

UNIT: a contract = (sym, anchor, expiry, strike, side). Its sessions are the
sessions it printed on, anchor day EXCLUDED (feedback-drop-anchor-day-rows).

SHAPE, two measures, both relative to the contract's OWN earlier sessions
because a liquid name's contract prints hundreds of orders every session and a
LEVEL measures liquidity (chain-share-is-thinness, spoor-trace-is-busyness):
  RUN   longest tail of consecutive printing sessions each >= G x the previous
        (the user's 2-56-235-467 construction, now on ORDERS not daily bars)
  LIFT  last session's premium / median premium of its earlier sessions

The run-length GRADIENT is printed from the start. escalating-volume-trace was
retired because a cell at run 4 looked good while run 3 was below 1 - a spike at
one parameter with small n is noise, and the gradient is the only guard.

Outcome is attached LAST and used for nothing in the scoring.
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
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv",
       "p3_ticks.csv","p4_ticks.csv"]
# broad_gaps.json carries the RESOLVED gap for the forward-collected cases.
# Loading only the sealed pools left 15 cases printing "?" when the outcome was
# on disk, and every count conditioned on the gap was wrong (feedback-validate-
# inputs-first). Sealed pools are read LAST so their value wins on conflict.
POOLS=["broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
       "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
       "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"]
CX={"f","g","i","j","o","h","p"}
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

# ---- every print -> ORDERS -> contract x session.  NO FILTERS. ----
o=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"otm":None})
nprint=0; nskip_anchor=0
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        nprint+=1
        if iso(r["date"])>=r["anchor"]: nskip_anchor+=1; continue
        k=(r["sym"],r["anchor"],r["expiry"],f(r["strike"]),r["side"],r["date"],r["ts"])
        d=o[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["cond"].add(r.get("cond",""))
        ot=f(r.get("otm_at_trade"),-999)
        if ot!=-999: d["otm"]=ot
C=defaultdict(lambda: defaultdict(list))
for k,v in o.items():
    C[(k[0],k[1],k[2],k[3],k[4])][k[5]].append(v)
print("  FULL TAPE, NOTHING FILTERED")
print("    prints read                    %8d" % nprint)
print("    anchor-session prints dropped  %8d" % nskip_anchor)
print("    ORDERS                         %8d" % len(o))
print("    CONTRACTS                      %8d" % len(C))
print("    CASES                          %8d" % len({(c[0],c[1]) for c in C}))

G=float(sys.argv[1]) if len(sys.argv)>1 else 1.5
rec=[]
for (sym,anch,exp,strike,side),sess in C.items():
    ds=sorted(sess)
    pm=[sum(v["prem"] for v in sess[d]) for d in ds]
    no=[len(sess[d]) for d in ds]
    lots=[sum(v["size"] for v in sess[d]) for d in ds]
    clip=[max((v["size"] for v in sess[d]), default=0) for d in ds]
    cx=any(v["cond"] & CX for d in ds for v in sess[d])
    # RUN: longest tail of consecutive sessions each >= G x previous
    run=1
    for i in range(len(pm)-1,0,-1):
        if pm[i-1]>0 and pm[i] >= G*pm[i-1]: run+=1
        else: break
    lift=(pm[-1]/st.median(pm[:-1])) if len(pm)>1 and st.median(pm[:-1])>0 else None
    rec.append(dict(sym=sym,anch=anch,exp=iso(exp),strike=strike,side=side,
                    nsess=len(ds),run=run,lift=lift,tot=sum(pm),
                    last=pm[-1],lastlots=lots[-1],lastord=no[-1],maxclip=max(clip),
                    otm=next((sess[d][0]["otm"] for d in reversed(ds)
                              if sess[d] and sess[d][0]["otm"] is not None), None),
                    cx=cx, gap=GAP.get((sym,anch)), pm=pm, no=no, lots=lots))
print("\n  RUN-LENGTH GRADIENT at growth %.1fx  — the guard that retired the last attempt" % G)
print("    %-10s%9s%11s%14s%12s%10s" % ("run >=","contracts","cases","median $last","med lift","P(up>=3%)"))
for L in (2,3,4,5,6):
    s=[r for r in rec if r["run"]>=L]
    if not s: continue
    k=[r for r in s if r["gap"] is not None]
    pu=(sum(1 for r in k if r["gap"]>=3.0)/len(k)) if k else float("nan")
    lf=[r["lift"] for r in s if r["lift"] is not None]
    print("    %-10d%9d%11d%14s%12s%9.0f%%"
          % (L,len(s),len({(r['sym'],r['anch']) for r in s}),
             f"{st.median([r['last'] for r in s]):,.0f}",
             ("%.2fx"%st.median(lf)) if lf else "-", 100*pu))
allk=[r for r in rec if r["gap"] is not None]
base=sum(1 for r in allk if r["gap"]>=3.0)/len(allk) if allk else 0
print("    %-10s%9d%11d%14s%12s%9.0f%%  <- ALL contracts, the base rate"
      % ("(any)",len(rec),len({(r['sym'],r['anch']) for r in rec}),
         f"{st.median([r['last'] for r in rec]):,.0f}","-",100*base))
print("    NB base rate is per-CONTRACT, so busy cases are over-weighted;")
print("        the per-CASE rate is %.0f%% of %d cases"
      % (100*sum(1 for k,g in GAP.items() if g>=3.0 and k in {(r['sym'],r['anch']) for r in rec})
            /max(len({(r['sym'],r['anch']) for r in rec}),1),
         len({(r['sym'],r['anch']) for r in rec})))

print("\n  TOP 25 CONTRACTS IN THE WHOLE TAPE BY ESCALATION  (run, then last-session $)")
print("  outcome in the last column, used for nothing above")
print("  %-6s%-12s%-12s%8s%3s%7s%5s%6s%13s%11s%8s"
      % ("sym","anchor","expiry","strike","sd","%OTM","run","lift","last $","clip","gap"))
top=sorted([r for r in rec if r["nsess"]>=3],
           key=lambda r:(-r["run"],-r["last"]))[:25]
for r in top:
    print("  %-6s%-12s%-12s%8g%3s%7s%5d%6s%13s%11.0f%8s"
          % (r["sym"],r["anch"],r["exp"],r["strike"],r["side"],
             ("%+.0f%%"%r["otm"]) if r["otm"] is not None else "?",
             r["run"], ("%.1fx"%r["lift"]) if r["lift"] else "-",
             f"{r['last']:,.0f}", r["maxclip"],
             ("%+.1f%%"%r["gap"]) if r["gap"] is not None else "?"))
