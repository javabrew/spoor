"""SCORE BOTH FROZEN SPECS ON SCHED_PLAY80, NOW WITH P&L.

The OI/close pull raised coverage from 16 of 55 cases to 171 of 172, so every
fire can finally be priced from a REAL option close rather than left blank.

POOL: SCHED_PLAY80 only - calendar-drawn, clean tapes, hard exclusions applied,
disjoint from SCHED_TEST156 (asserted), so no seal is touched.

SAMPLING STATUS, stated because it differs by spec:
  FROZEN_sweep       PARTLY IN-SAMPLE. Its derivation fired on HRI, which is a
                     PLAY80 case. Reported with and without HRI.
  FROZEN_orphan_v2   OUT OF SAMPLE here. Its derivation cases were AXGN
                     (TEST156), BRZE and LEU (neither pool), so none of
                     PLAY80's UP10 cases were ever seen.

TRADE MODELLED: buy the contract the rule fired on, at the price that order
actually paid, $5,000 per fire. Exit at that contract's close on the anchor
session. No bid-ask.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
STAKE=5000.0
HARD={(v["sym"],v["anchor"]) for v in json.load(open(H/"EXCLUDE.json")).values()
      if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","SCHED_PLAY80_sealed.json"):
    d=json.load(open(H/p))
    for c in (d if isinstance(d,list) else []):
        if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
POOL={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_PLAY80_sealed.json"))}
T156={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_TEST156_sealed.json"))}
assert not (POOL & T156)
CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        c=f(r.get("close"),-1)
        if c>0: CLOSE[(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"])][iso(r["date"])]=c
O=defaultdict(lambda:{"size":0.,"prem":0.,"cond":set(),"exch":set(),"px":0.,"otm":None,"spot":0.})
INST=defaultdict(set); ACT=defaultdict(set); CS=defaultdict(set)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
          "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c not in POOL or c in HARD: continue
        k=(c[0],c[1],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["px"]=f(r["price"])
        d["cond"].add(r.get("cond","")); d["exch"].add(r.get("exch",""))
        sp=f(r.get("spot_at_trade"))
        if sp>0: d["spot"]=sp
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        INST[(c[0],c[1],r["ts"])].add((iso(r["expiry"]),f(r["strike"]),r["side"]))
        ACT[(c[0],c[1],iso(r["date"]),r["side"])].add(f(r["strike"]))
        CS[c].add((r["side"],f(r["strike"])))
cases={c:GAP[c] for c in {(k[0],k[1]) for k in O} if c in GAP}
def sweep(k,v):
    sym,anch,date,ts,exp,strike,side=k
    if date>=anch or len(INST[(sym,anch,ts)])!=1: return False
    if {x for x in v["cond"] if x} & MULTI: return False
    if len([x for x in v["exch"] if x])<4: return False
    return v["prem"]>=100000
def orphan2(k,v):
    sym,anch,date,ts,exp,strike,side=k
    if date>=anch or side!="C": return False
    if v["otm"] is None or v["otm"]<=0: return False
    cd={x for x in v["cond"] if x}
    if (cd & MULTI) or (cd & NOAGG): return False
    if v["prem"]<5000 or v["spot"]<=0: return False
    if len(CS[(sym,anch)])>=15: return False          # clause g: SPARSE chain
    oth=[x for x in ACT[(sym,anch,date,side)] if abs(x-strike)>1e-9]
    return True if not oth else min(abs(x-strike) for x in oth)/v["spot"]*100.0>=8.0
def pnl(k,v):
    sym,anch,date,ts,exp,strike,side=k
    cl=CLOSE.get((sym,exp,strike,side),{})
    on=[x for x in cl if x>=anch]
    if not on or v["px"]<=0: return None
    return STAKE*(cl[min(on)]/v["px"]-1.0)
print("  POOL SCHED_PLAY80: %d cases with clean tape and a gap" % len(cases))
seg=lambda g:"UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
cc=defaultdict(int)
for g in cases.values(): cc[seg(g)]+=1
print("    "+"  ".join("%s %d"%(s,cc[s]) for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10") if cc[s]))
print()
for nm,fn,note in (("FROZEN_sweep",sweep,"partly IN-SAMPLE (HRI)"),
                   ("FROZEN_orphan_v2",orphan2,"OUT OF SAMPLE")):
    fired=defaultdict(list)
    for k,v in O.items():
        if fn(k,v): fired[(k[0],k[1])].append((k,v))
    fc=[c for c in fired if c in cases]
    print("  === %s  (%s) ===" % (nm,note))
    if not fc: print("    no fires\n"); continue
    print("    %-6s%-12s%8s%-9s%7s%3s%7s%11s%7s%7s%11s"
          % ("sym","anchor","gap","arm","strike","sd","%OTM","premium","paid","mult","our P&L"))
    tot=0.0; priced=0; hit=0
    for c in sorted(fc,key=lambda c:-cases[c]):
        k,v=max(fired[c],key=lambda t:t[1]["prem"])
        p=pnl(k,v)
        cl=CLOSE.get((k[0],k[4],k[5],k[6]),{}); on=[x for x in cl if x>=c[1]]
        m=(cl[min(on)]/v["px"]) if (on and v["px"]>0) else None
        if p is not None: tot+=p; priced+=1
        if cases[c]>=10: hit+=1
        print("    %-6s%-12s%+7.1f%%%-9s%7g%3s%7s%11s%7.2f%7s%11s"
              % (c[0],c[1],cases[c],seg(cases[c]),k[5],k[6],
                 ("%+.0f%%"%v["otm"]) if v["otm"] is not None else "?",
                 f"{v['prem']:,.0f}",v["px"],("%.2fx"%m) if m else "-",
                 f"{p:,.0f}" if p is not None else "-"))
    b10=sum(1 for c in cases if cases[c]>=10)/len(cases)
    b3=sum(1 for c in cases if cases[c]>=3)/len(cases)
    h3=sum(1 for c in fc if cases[c]>=3)
    n=len(fc)
    for tn,h,b in (("UP10",hit,b10),("UP>=3%",h3,b3)):
        pv=sum(math.comb(n,i)*b**i*(1-b)**(n-i) for i in range(h,n+1))
        print("    %-8s %d/%d = %.0f%%  base %.0f%%  lift %.2fx  P(>=hits) %.2f"
              % (tn,h,n,100*h/n,100*b,(h/n)/b if b else 0,pv))
    print("    PRICED %d of %d fires;  net $%s on $%s staked  (%+.0f%%)"
          % (priced,n,f"{tot:,.0f}",f"{STAKE*priced:,.0f}",
             100*tot/(STAKE*priced) if priced else 0))
    print()
