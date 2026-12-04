"""SCORE FROZEN_sweep.md AND FROZEN_orphan.md ON SCHED_PLAY80, EXACTLY AS WRITTEN.

NOT A TEST. PLAY80 contributed to both derivations (HRI is in the sweep's 16
firing cases and in PLAY80), so this is IN-SAMPLE. A real out-of-sample score
needs TEST156 \\ {AXGN, KNSA} = 154 cases, of which 0 have tape.
What it CAN answer cheaply: does each rule fire on the designated arms, and
where do its fires land.

POOL: SCHED_PLAY80 only - calendar-drawn, tick-resolution, disjoint from
TEST156 (overlap verified 0), so no seal is touched here.
Arms: UP10 (gap >= +10%) vs FLAT (-3% < gap < +3%). UP10 arm is complete 5/5.

The rules are transcribed from the frozen files without modification.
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
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
# gaps from PLAY80 itself + broad_gaps ONLY. NEVER TEST328 (it is PLAY80|TEST156).
GAP={}
for p in ("broad_gaps.json","SCHED_PLAY80_sealed.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
POOL={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_PLAY80_sealed.json"))}
T156={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_TEST156_sealed.json"))}
assert not (POOL & T156), "PLAY80 must be disjoint from the sealed set"
# ORDERS with venue set and the instant's contract count
O=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"exch":set(),"px":0.0,"otm":None,"spot":0.0})
INST=defaultdict(set); ACT=defaultdict(set)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv","p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c not in POOL: continue
        k=(c[0],c[1],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["px"]=f(r["price"])
        d["cond"].add(r.get("cond","")); d["exch"].add(r.get("exch",""))
        sp=f(r.get("spot_at_trade"))
        if sp>0: d["spot"]=sp
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        INST[(c[0],c[1],r["ts"])].add((iso(r["expiry"]),f(r["strike"]),r["side"]))
        ACT[(c[0],c[1],iso(r["date"]),r["side"])].add(f(r["strike"]))
have={(k[0],k[1]) for k in O}
def seg(g): return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
cases={c:GAP[c] for c in POOL if c in GAP and c in have}
arm={c:seg(g) for c,g in cases.items()}
print("  POOL: SCHED_PLAY80, disjoint from TEST156 (asserted)")
print("  %d of %d cases have tape" % (len(cases),len(POOL)))
for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    n=sum(1 for c in arm if arm[c]==s)
    if n: print("    %-9s %2d" % (s,n))
print()
def fires_sweep(k,v):
    """FROZEN_sweep: 1 contract at that instant, not multi-leg, >=4 venues, >=$100k, pre-anchor."""
    sym,anch,date,ts,exp,strike,side=k
    if date>=anch: return False
    if len(INST[(sym,anch,ts)])!=1: return False
    if {x for x in v["cond"] if x} & MULTI: return False
    if len([x for x in v["exch"] if x])<4: return False
    return v["prem"]>=100000
def fires_orphan(k,v):
    """FROZEN_orphan AS AMENDED 2026-11-09: not multi-leg and not cross/auction
       (blank allowed), no other strike same side that session within 8% of
       spot, >=$5k, pre-anchor, AND a CALL that is OTM at the trade (clauses e,f
       - present in the derivation, omitted from the first transcription)."""
    sym,anch,date,ts,exp,strike,side=k
    if date>=anch: return False
    if side!="C": return False                        # e CALL
    if v["otm"] is None or v["otm"]<=0: return False   # f OTM at the trade
    cd={x for x in v["cond"] if x}
    if (cd & MULTI) or (cd & NOAGG): return False
    if v["prem"]<5000 or v["spot"]<=0: return False
    others=[x for x in ACT[(sym,anch,date,side)] if abs(x-strike)>1e-9]
    if not others: return True
    return min(abs(x-strike) for x in others)/v["spot"]*100.0 >= 8.0
for name,fn in (("FROZEN_sweep",fires_sweep),("FROZEN_orphan",fires_orphan)):
    fc=defaultdict(list)
    for k,v in O.items():
        if fn(k,v): fc[(k[0],k[1])].append((k,v))
    fired={c for c in fc if c in cases}
    base=sum(1 for c in cases if cases[c]>=10)/len(cases)
    print("  === %s ===" % name)
    if not fired:
        print("    NO FIRES on %d cases.  (the rule does not trigger here at all)\n" % len(cases))
        continue
    print("    fires on %d of %d cases (%.0f%%)" % (len(fired),len(cases),100*len(fired)/len(cases)))
    print("    %-22s%9s%11s%9s%9s%11s" % ("target","hits","precision","base","lift","P(>=hits)"))
    for tname,thr in (("UP10  (gap >= +10%)",10.0),("UP>=3% (UP10+UP_SOME)",3.0)):
        h=sum(1 for c in fired if cases[c]>=thr)
        b=sum(1 for c in cases if cases[c]>=thr)/len(cases)
        nf=len(fired)
        # one-sided binomial: P(>= h hits | nf fires at the base rate)
        pv=sum(math.comb(nf,i)*b**i*(1-b)**(nf-i) for i in range(h,nf+1))
        print("    %-22s%6d/%-2d%10.0f%%%8.0f%%%8.2fx%10.2f"
              % (tname,h,nf,100*h/nf,100*b,(h/nf)/b if b else 0,pv))
    print("    %-6s%-12s%8s%-10s%7s%8s%7s%6s%11s"
          % ("sym","anchor","gap","arm","strike","sd","%OTM","ven","premium"))
    for c in sorted(fired,key=lambda c:-cases[c]):
        for k,v in sorted(fc[c],key=lambda t:-t[1]["prem"])[:2]:
            print("    %-6s%-12s%+7.1f%%%-10s%7g%8s%7s%6d%11s"
                  % (c[0],c[1],cases[c],arm[c],k[5],k[6],
                     ("%+.0f%%"%v["otm"]) if v["otm"] is not None else "?",
                     len([x for x in v["exch"] if x]),f"{v['prem']:,.0f}"))
    print("    arm breakdown of the fires: " +
          "  ".join("%s %d"%(s,sum(1 for c in fired if arm[c]==s))
                    for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10")
                    if sum(1 for c in fired if arm[c]==s)))
    print()
