"""WHICH EARNINGS EVENTS BEAT THEIR OWN IMPLIED MOVE?

The user, 2026-11-09: "Would be wonderful to detect spoors for that too :)"

A BETTER-POSED TARGET THAN DIRECTION:
  - it is MAGNITUDE, which is the one thing the tape has repeatedly been shown
    to carry (direction is 0.504 across 26+ tests)
  - the base rate is favourable: only ~17% of cases beat their implied move
  - the payoff is asymmetric: avoiding ONE BRZE at -36.9% of spot is worth
    seven average short-vol wins

    target = |gap| > implied move on the last pre-anchor session
             i.e. "the option market underpriced this event"

A detector that works EITHER WAY is useful: predicting an exceedance says
don't sell / consider buying; predicting a non-exceedance says sell with size.

Features are all case-level and knowable at the trade. Max-stat ceiling over
the whole set because this is a search. Hard exclusions applied.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
HARD={(v["sym"],v["anchor"]) for v in json.load(open(H/"EXCLUDE.json")).values()
      if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
GAP={}
for p in ("broad_gaps.json","broad_gaps_10pct.json","SCHED_PLAY80_sealed.json","PLAY148_sealed.json",
          "BATCH1_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json","ARM18_sealed.json","earn5m_draw.json"):
    try:
        d=json.load(open(H/p))
        for c in (d if isinstance(d,list) else []):
            if isinstance(c,dict) and c.get("gap") is not None: GAP[(c["sym"],c["anchor"])]=f(c["gap"])
    except Exception: pass
O=defaultdict(lambda:{"px":0.0,"otm":None,"prem":0.0,"size":0.0,"cond":set(),"exch":set()})
SPOT=defaultdict(dict); ACT=defaultdict(set); INST=defaultdict(set)
for t in ("ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
          "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c in HARD or c not in GAP or iso(r["date"])>=r["anchor"]: continue
        k=(c[0],c[1],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["prem"]+=f(r["prem"]); d["size"]+=f(r["size"]); d["px"]=f(r["price"])
        d["cond"].add(r.get("cond","")); d["exch"].add(r.get("exch",""))
        o_=f(r.get("otm_at_trade"),-999)
        if o_!=-999: d["otm"]=o_
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[c][iso(r["date"])]=sp
        ACT[(c[0],c[1],iso(r["date"]),r["side"])].add(f(r["strike"]))
        INST[(c[0],c[1],r["ts"])].add((iso(r["expiry"]),f(r["strike"]),r["side"]))
# implied move per (case, session) from the near-ATM straddle
ATM=defaultdict(dict)
for k,v in O.items():
    if v["otm"] is None or v["px"]<=0: continue
    key=((k[0],k[1]),k[2]); am=abs(v["otm"]); cur=ATM[key].get(k[6-1])
    s=k[6]
    cur=ATM[key].get(s)
    if cur is None or am<cur[0]: ATM[key][s]=(am,v["px"])
IMP=defaultdict(dict)
for (case,date),sd in ATM.items():
    if "C" not in sd or "P" not in sd: continue
    amC,pxC=sd["C"]; amP,pxP=sd["P"]
    if max(amC,amP)>4.0: continue
    sp=SPOT.get(case,{}).get(date)
    if sp: IMP[case][date]=(pxC+pxP)/sp*100.0
rows=[]
bycase=defaultdict(list)
for k,v in O.items(): bycase[(k[0],k[1])].append((k,v))
for case,lst in bycase.items():
    if case not in IMP or not IMP[case]: continue
    ds=sorted(IMP[case]); last=ds[-1]
    imp=IMP[case][last]
    if imp<=0: continue
    g=GAP[case]
    sess=sorted({k[2] for k,_ in lst})
    half=len(sess)//2
    early=sum(v["prem"] for k,v in lst if k[2] in sess[:half]) or 1.0
    late=sum(v["prem"] for k,v in lst if k[2] in sess[half:])
    out=[(k,v) for k,v in lst if not ({x for x in v["cond"] if x} & MULTI)]
    tp=sum(v["prem"] for k,v in lst) or 1.0
    puts=sum(v["prem"] for k,v in lst if k[6]=="P")
    clips=[v["size"] for k,v in out if v["size"]>0]
    sweeps=sum(1 for k,v in out if len([x for x in v["exch"] if x])>=4
               and len(INST[(k[0],k[1],k[3])])==1 and v["prem"]>=100000)
    nstr=len({(k[6],k[5]) for k,_ in lst})
    F=dict(
      implied_move=imp,
      option_premium=tp,
      ramp_late_over_early=late/early,
      biggest_order=max((v["prem"] for k,v in lst),default=0.0),
      biggest_share_of_case=max((v["prem"] for k,v in lst),default=0.0)/tp,
      put_premium_share=puts/tp,
      median_clip=st.median(clips) if clips else 0.0,
      max_clip=max(clips) if clips else 0.0,
      n_strikes=nstr,
      n_orders=len(lst),
      sweep_count=sweeps,
      premium_per_strike=tp/max(nstr,1),
      implied_times_premium=imp*math.log1p(tp),
    )
    rows.append(dict(case=case,gap=g,imp=imp,ratio=abs(g)/imp,
                     exceeded=1 if abs(g)>imp else 0,F=F))
base=sum(r["exceeded"] for r in rows)/len(rows)
print("  %d cases with an implied move on the last pre-anchor session" % len(rows))
print("    exceeded their own implied move: %d (%.0f%%)  <- the target's base rate"
      % (sum(r["exceeded"] for r in rows),100*base))
print("    median |gap|/implied = %.2f" % st.median([r["ratio"] for r in rows]))
print()
KEYS=sorted(rows[0]["F"])
def auc(S,key):
    a=[r["F"][key] for r in S if r["exceeded"]]; b=[r["F"][key] for r in S if not r["exceeded"]]
    if len(a)<6 or len(b)<6: return None
    n=t=0
    for x in a:
        for y in b: t+=1; n+= 1 if x>y else (0.5 if x==y else 0)
    return n/t
print("  AUC vs 'beat its own implied move'  (>0.5 = higher value means MORE likely")
print("  to exceed; <0.5 = higher value means the market priced it RIGHT or high)")
res=[]
for k in KEYS:
    v=auc(rows,k)
    if v is None: continue
    res.append((abs(v-0.5),v,k))
    print("    %-30s %.3f" % (k,v))
res.sort(reverse=True); b=res[0]
print()
print("  best: %s at AUC %.3f" % (b[2],b[1]))
rnd=random.Random(20261109); nm=[]
for _ in range(2000):
    lab=[r["exceeded"] for r in rows]; rnd.shuffle(lab)
    S=[dict(r,exceeded=l) for r,l in zip(rows,lab)]
    bb=0.0
    for k in KEYS:
        v=auc(S,k)
        if v is not None: bb=max(bb,abs(v-0.5))
    nm.append(bb)
nm.sort()
p=(sum(1 for x in nm if x>=b[0])+1)/(len(nm)+1)
print("  MAX-STAT over %d features, labels shuffled, %d draws" % (len(KEYS),len(nm)))
print("    null best |AUC-0.5|: median %.3f  95th %.3f  max %.3f"
      % (st.median(nm),nm[int(.95*len(nm))],nm[-1]))
print("    real %.3f  ->  p = %.3f" % (b[0],p))
