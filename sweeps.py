"""SWEEPS — the one indicator on the standard list we have never tested.

The venue is on every print (20 exchanges, 125,559 prints) and no script has
ever counted venues per instant. Memory DEFINES a sweep
(order-reconstruction-method: "an order whose prints hit >= 3 venues at that
instant") but no test exists.

THE DISTINCTION THAT MATTERS, and the standard framing misses it:
  SWEEP      ONE contract, ONE instant, prints on MANY venues. The buyer is
             taking every offer across the NBBO because they want size NOW.
  PACKAGE    MANY contracts at one instant. That is a spread, not urgency, and
             it is what dominated every unusual-trade table today.
Both look like "a big simultaneous print". Only the first is impatience.
So venues are counted WITHIN a single contract, and the OPRA leg-type code is
carried alongside so a flagged multi-leg sweep can be separated.

Scored as a RARE MARK: fire rate, precision, the pool's base rate beside it,
and a max-statistic ceiling because thresholds are being searched.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
MULTI={"f","g","i","j","o","h","p"}
# EXCLUDE.json: cases with no ticks at all or a truncated tape (CLEANING.md)
import json as _j
HARD_EXCLUDE={(v["sym"],v["anchor"]) for v in _j.load(open(
    _os.path.join(SPOOR_HOME, "EXCLUDE.json"))).values()
    if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}; NOAGG={"a","c"}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","earn5m_draw.json","sched_draw.json",
          "PLAY148_sealed.json","SCHED_PLAY80_sealed.json","BATCH1_sealed.json",
          "TEST328_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
OI=defaultdict(dict); CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        k=(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        o_=f(r.get("open_interest"),-1)
        if o_>0: OI[k][d]=o_
        c=f(r.get("close"),-1)
        if c>0: CLOSE[k][d]=c
# ORDERS, carrying the set of venues
O=defaultdict(lambda: {"size":0.0,"prem":0.0,"cond":set(),"exch":set(),"n":0,
                       "px":0.0,"otm":None})
INSTANT=defaultdict(set)      # (sym,anchor,ts) -> set of contracts, to spot packages
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv","p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if (r["sym"],r["anchor"]) in HARD_EXCLUDE: continue
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],f(r["strike"]),r["side"])
        d=O[k]; d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"]); d["n"]+=1
        d["cond"].add(r.get("cond","")); d["exch"].add(r.get("exch","")); d["px"]=f(r["price"])
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        INSTANT[(r["sym"],r["anchor"],r["ts"])].add((r["expiry"],f(r["strike"]),r["side"]))
print("  %d orders from %d prints" % (len(O),sum(v["n"] for v in O.values())))
print("  venues per order: " + "  ".join(
    "%d:%d" % (k,v) for k,v in sorted(__import__("collections").Counter(
        len(v["exch"]) for v in O.values()).items())[:9]))
rows=[]
for k,v in O.items():
    sym,anch,date,ts,exp,strike,side=k
    g=GAP.get((sym,anch))
    if g is None or iso(date)>=anch: continue
    cd={x for x in v["cond"] if x}
    nv=len([x for x in v["exch"] if x])
    ncon=len(INSTANT[(sym,anch,ts)])
    oi=OI.get((sym,iso(exp),strike,side),{}).get(iso(date))
    cl=CLOSE.get((sym,iso(exp),strike,side),{})
    on=[x for x in cl if x>=anch]
    mult=(cl[min(on)]/v["px"]) if (on and v["px"]>0) else None
    rows.append(dict(sym=sym,anch=anch,date=iso(date),ts=ts,exp=iso(exp),strike=strike,side=side,
                     lots=v["size"],prem=v["prem"],otm=v["otm"],venues=nv,ncon=ncon,
                     voi=(v["size"]/oi) if oi and oi>0 else None,
                     leg="PKG" if (cd&MULTI) else ("xing" if (cd&NOAGG) else ("sgl" if cd else "?")),
                     gap=g,mult=mult))
ALL={(r["sym"],r["anch"]) for r in rows}
base=sum(1 for c in ALL if GAP[c]>=10)/len(ALL)
print("  %d pre-anchor orders, %d cases, baseline P(gap>=+10%%) = %.0f%%"
      % (len(rows),len(ALL),100*base))
print()
print("  SWEEP = one CONTRACT, one instant, many venues.  (ncon=1 excludes packages)")
print("  %-34s%8s%8s%10s%11s%7s%9s"
      % ("definition","orders","cases","fire rate","precision","lift","$ mult"))
defs=[]
for V in (2,3,4,5):
    for P in (5000,25000,100000):
        for only1 in (True,False):
            S=[r for r in rows if r["venues"]>=V and r["prem"]>=P
               and (r["ncon"]==1 if only1 else True) and r["leg"]!="PKG"]
            fc={(r["sym"],r["anch"]) for r in S}
            if len(fc)<4: continue
            prec=sum(1 for c in fc if GAP[c]>=10)/len(fc)
            pm=sum(r["prem"]*(r["mult"]-1) for r in S if r["mult"] is not None)
            ps=sum(r["prem"] for r in S if r["mult"] is not None)
            lab="venues>=%d  >=$%s%s" % (V,f"{P:,.0f}"," 1-contract" if only1 else "")
            defs.append((prec,len(fc),lab,len(S),len(fc)/len(ALL),1+pm/ps if ps else 0))
            print("  %-34s%8d%8d%9.0f%%%10.0f%%%6.2fx%8.2fx"
                  % (lab,len(S),len(fc),100*len(fc)/len(ALL),100*prec,prec/base,1+pm/ps if ps else 0))
RARE=[d for d in defs if d[4]<=0.25]
print()
print("  RARE definitions (fire on <=25%% of cases): %d of %d" % (len(RARE),len(defs)))
if RARE:
    RARE.sort(reverse=True); b=RARE[0]
    print("    best: %s -> precision %.0f%% on %d cases (lift %.2fx, dollars %.2fx)"
          % (b[2],100*b[0],b[1],b[0]/base,b[5]))
    rnd=random.Random(99); cl=sorted(ALL); nullmax=[]
    sets={d[2]:{(r["sym"],r["anch"]) for r in rows
                if r["leg"]!="PKG" and r["prem"]>=int(d[2].split("$")[1].split()[0].replace(",",""))
                and r["venues"]>=int(d[2].split(">=")[1].split()[0])
                and (r["ncon"]==1 if "1-contract" in d[2] else True)} for d in RARE}
    for _ in range(2000):
        lab=[1 if GAP[c]>=10 else 0 for c in cl]; rnd.shuffle(lab); L=dict(zip(cl,lab))
        nullmax.append(max(sum(L[c] for c in s)/len(s) for s in sets.values() if s))
    nullmax.sort()
    p=(sum(1 for x in nullmax if x>=b[0])+1)/(len(nullmax)+1)
    print("    MAX-STAT over the %d rare definitions, labels shuffled by case, 2000 draws" % len(RARE))
    print("      null best precision: median %.0f%%  95th %.0f%%  max %.0f%%"
          % (100*st.median(nullmax),100*nullmax[int(.95*len(nullmax))],100*nullmax[-1]))
    print("      real %.0f%%  ->  p = %.3f" % (100*b[0],p))
print()
print("  AND THE CONTROL THE STANDARD FRAMING MISSES:")
pk=[r for r in rows if r["venues"]>=3 and r["prem"]>=25000 and r["leg"]=="PKG"]
mc=[r for r in rows if r["venues"]>=3 and r["prem"]>=25000 and r["ncon"]>1]
for lab,S in (("multi-venue but FLAGGED multi-leg",pk),("multi-venue but MANY contracts at that instant",mc)):
    fc={(r["sym"],r["anch"]) for r in S}
    if not fc: continue
    print("    %-46s %d cases  precision %.0f%%  lift %.2fx"
          % (lab,len(fc),100*sum(1 for c in fc if GAP[c]>=10)/len(fc),
             (sum(1 for c in fc if GAP[c]>=10)/len(fc))/base))
