"""STRIP THE SPREADS BY CODE, THEN LOOK AT WHAT REMAINS.

The user, 2026-11-08: "Filter out the ones that are spreads, and mutilegged by
codes that you have look at what remains"

Leg type comes from the exchange's own OPRA/Cboe condition codes, not a
heuristic (opra-condition-codes-give-leg-type):

  MULTI-LEG, options only        f  complex book/COA   g  complex auction
                                 i  multi-leg FLOOR    j  complex
                                 h  pre-arranged option-only spread
  MULTI-LEG, options + STOCK     o  stock/option package cross
                                 p  institutional BLOCK tied-hedge
  SINGLE LEG, no aggressor       a  single-leg auction   c  customer cross
  SINGLE LEG                     S b e k n v l m and others
  BLANK                          UNKNOWN leg type - the user, 2026-11-08:
                                 "I'd say unknown." NOT assumed single.

So three tiers are reported, not two: coded-multileg OUT, then what remains
split into KNOWN single-leg and UNKNOWN. A spread can print with blank codes on
both legs, so among the remainder the old same-instant size-matched
co-occurrence test is run as a DESCRIPTOR of how much unflagged structure is
still in there.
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
MULTI   = {"f","g","i","j","o","h","p"}     # exchange says multi-leg / tied
NOAGG   = {"a","c"}                          # single leg, no aggressor exists
SINGLE  = {"S","b","e","k","n","v","l","m","s","B","E","R","T"}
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

def tier(v):
    c={x for x in v["cond"] if x}
    if c & MULTI: return "MULTI (coded)"
    if not c:     return "UNKNOWN (blank)"
    if c & NOAGG and not (c & SINGLE): return "SINGLE no-aggressor"
    return "SINGLE coded"
T=defaultdict(lambda:[0,0.0])
for v in o.values():
    t=tier(v); T[t][0]+=1; T[t][1]+=v["prem"]
tot=sum(x[0] for x in T.values()); totp=sum(x[1] for x in T.values())
print("  ALL %d ORDERS BY LEG TYPE, from the exchange's codes" % tot)
print("    %-22s%9s%8s%16s%8s" % ("tier","orders","share","premium","share"))
for t in ("MULTI (coded)","SINGLE coded","SINGLE no-aggressor","UNKNOWN (blank)"):
    n,pm=T[t]
    print("    %-22s%9d%7.1f%%%16s%7.1f%%" % (t,n,100*n/tot,f"{pm:,.0f}",100*pm/totp))

keep={k:v for k,v in o.items() if not ({x for x in v["cond"] if x} & MULTI)}
print("\n  AFTER REMOVING CODED MULTI-LEG: %d orders, $%s"
      % (len(keep), f"{sum(v['prem'] for v in keep.values()):,.0f}"))

# unflagged structure among the remainder: same instant, different contract, sizes within 10%
byinst=defaultdict(list)
for k,v in keep.items(): byinst[(k[0],k[1],k[2],k[3])].append((k,v))
susp=0; suspp=0.0
for inst,lst in byinst.items():
    if len(lst)<2: continue
    for i,(k1,v1) in enumerate(lst):
        for k2,v2 in lst[i+1:]:
            if (k1[4],k1[5],k1[6])==(k2[4],k2[5],k2[6]): continue
            if v1["size"]>0 and abs(v1["size"]-v2["size"])/max(v1["size"],v2["size"])<=0.10:
                susp+=2; suspp+=v1["prem"]+v2["prem"]; break
print("  of those, SAME-INSTANT SIZE-MATCHED with another contract (likely unflagged")
print("  spread legs, descriptor only): %d orders, $%s  (%.1f%% of the remainder)"
      % (susp, f"{suspp:,.0f}", 100*susp/max(len(keep),1)))

print("\n  WHAT REMAINS, PER CASE: outright OTM calls only, biggest first")
print("  %-6s%-12s%7s%5s%7s%7s%11s%7s%8s%7s"
      % ("sym","anchor","gap","T-","%OTM","lots","premium","paid","tier","nord"))
bycase=defaultdict(list)
for k,v in keep.items():
    if k[6]!="C" or v["otm"] is None or v["otm"]<=0: continue
    bycase[(k[0],k[1])].append((k,v))
rows=[]
for case in sorted(bycase, key=lambda c:-(GAP.get(c) if GAP.get(c) is not None else -999)):
    sym,anch=case; lst=bycase[case]
    sess=sorted({k[2] for k,_ in lst})
    k,v=max(lst,key=lambda t:t[1]["prem"])
    tn=len([d for d in sess if d>=k[2]])
    g=GAP.get(case)
    rows.append(dict(sym=sym,anch=anch,gap=g,otm=v["otm"],prem=v["prem"],lots=v["size"]))
    print("  %-6s%-12s%7s%5d%7s%7.0f%11s%7.2f%8s%7d"
          % (sym,anch,("%+.1f%%"%g) if g is not None else "?",tn,
             "%+.0f%%"%v["otm"],v["size"],f"{v['prem']:,.0f}",v["px"],
             tier(v).split()[0][:7],len(lst)))
