"""CAN THE 14 INFORMED TRADES BE SEPARATED FROM FLAT-CASE TRADES AT ENTRY?

The user, 2026-11-08: "Can you separate these informed from flats"

ARMS
  INFORMED  the 14 roster trades (OTM call, outright, >=100 lots, >=3x on the
            real anchor close, |pre-anchor drift| <= 3%) - 8 cases
  FLAT      every >=100-lot outright OTM call order in a case that gapped
            -3%..+3% - the trades that looked the same and paid nothing

DEPLOYABLE FEATURES ONLY. A feature is deployable if it is knowable AT THE
INSTANT OF THE TRADE. Excluded for that reason, and flagged where shown:
  T-n          we do not know the anchor date at entry
  OI build     next session's open interest
  the payoff   obviously
(feedback-post-event-is-label-only)

THE BAR IS THE PERMUTED CEILING, never 0.5 and never 0. Labels are shuffled
AT CASE LEVEL (cases, not trades, are the unit - feedback-one-stock-per-event)
and the WHOLE feature search is repeated, so p is how often a shuffle's best
feature beats the real best feature. A perfect predictor is planted to prove
the harness can detect one (feedback-ceiling-test-first).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, json, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
def T(s): return dt.datetime.fromisoformat(s)
SPOT=defaultdict(dict); SVOL=defaultdict(lambda: defaultdict(float))
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        sp=f(r.get("spot_at_trade"))
        if sp>0: SPOT[(r["sym"],r["anchor"])][iso(r["date"])]=sp
VOL=defaultdict(dict); OIv=defaultdict(dict)
for of in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/of)))
    except FileNotFoundError: continue
    for r in rdr:
        k=(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        v=f(r.get("volume"),-1)
        if v>=0: VOL[k][d]=v
        oi=f(r.get("open_interest"),-1)
        if oi>0: OIv[k][d]=oi
# case-level context
CASEPREM=defaultdict(float); SESSPREM=defaultdict(float); CONDAY=defaultdict(float)
NFILLS=defaultdict(int)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    CASEPREM[(sym,anch)]+=v["prem"]; SESSPREM[(sym,anch,iso(date))]+=v["prem"]
    CONDAY[(sym,anch,iso(exp),strike,side,iso(date))]+=v["size"]
bycon=defaultdict(list)
for k,v in o.items():
    if k[6]!="C": continue
    bycon[(k[0],k[1],iso(k[4]),k[5])].append((T(k[3]),v["px"],v["size"]))
RUN={}
for key,lst in bycon.items():
    lst.sort(); i=0
    while i<len(lst):
        j=i; p0=lst[i][1]
        while j+1<len(lst) and (lst[j+1][0]-lst[j][0]).total_seconds()<=120 \
              and abs(lst[j+1][1]-p0)<=0.15*max(p0,.01): j+=1
        n=j-i+1
        for x in lst[i:j+1]: RUN[(key,x[0])]=n
        i=j+1

def feats(k,v):
    sym,anch,date,ts,exp,strike,side=k
    d=iso(date); sp=SPOT.get((sym,anch),{})
    spot=sp.get(d) or 0.0
    dte=(dt.date.fromisoformat(iso(exp))-dt.date.fromisoformat(d)).days
    cday=CONDAY.get((sym,anch,iso(exp),strike,side,d),0.0)
    oi=OIv.get((sym,iso(exp),strike,side),{}).get(d)
    tod=T(ts).hour*60+T(ts).minute
    F={}
    F["lots"]=v["size"]; F["premium"]=v["prem"]; F["price_paid"]=v["px"]
    F["pct_OTM"]=v["otm"]; F["dte"]=dte
    F["share_of_contract_day"]=v["size"]/cday if cday>0 else 0.0
    F["share_of_case_premium"]=v["prem"]/CASEPREM[(sym,anch)] if CASEPREM[(sym,anch)] else 0
    F["share_of_session_premium"]=v["prem"]/SESSPREM[(sym,anch,d)] if SESSPREM[(sym,anch,d)] else 0
    F["fills_in_run"]=RUN.get(((sym,anch,iso(exp),strike),T(ts)),1)
    F["minute_of_day"]=tod
    F["prior_OI"]=oi if oi else 0.0
    F["lots_over_prior_OI"]=v["size"]/oi if oi else 0.0
    F["iv_proxy"]=(v["px"]/spot)/math.sqrt(max(dte,1)/365.0) if spot>0 else 0.0
    F["premium_over_spot"]=v["prem"]/spot if spot>0 else 0.0
    F["is_coded_single"]=1.0 if ({x for x in v["cond"] if x} and not ({x for x in v["cond"] if x} & MULTI)) else 0.0
    F["is_blank_code"]=1.0 if not {x for x in v["cond"] if x} else 0.0
    F["moneyness_x_dte"]=v["otm"]*math.sqrt(max(dte,1))
    return F

INF=[]; FLT=[]
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    g=GAP.get((sym,anch))
    if g is None or side!="C" or v["px"]<=0 or v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    if v["size"]<100: continue
    ser=CLOSE.get((sym,iso(exp),strike,"C"),{})
    if anch not in ser: continue
    sp=SPOT.get((sym,anch),{}); d0=iso(date)
    if d0 not in sp: continue
    last=max(sp)
    if last<=d0: continue
    dr=100.0*(sp[last]/sp[d0]-1.0)
    mult=ser[anch]/v["px"]
    row=dict(case=(sym,anch),F=feats(k,v),mult=mult,gap=g)
    if g>=3 and mult>=3.0 and abs(dr)<=3.0: INF.append(row)
    elif -3<g<3: FLT.append(row)
# plant a perfect predictor
for r in INF: r["F"]["PLANTED_perfect"]=1.0
for r in FLT: r["F"]["PLANTED_perfect"]=0.0
print("  INFORMED %d trades / %d cases     FLAT %d trades / %d cases"
      % (len(INF),len({r['case'] for r in INF}),len(FLT),len({r['case'] for r in FLT})))
print("  effective n is the CASE count: %d vs %d"
      % (len({r['case'] for r in INF}),len({r['case'] for r in FLT})))
print()
KEYS=sorted(INF[0]["F"])
def auc(a,b,key):
    x=[r["F"][key] for r in a]; y=[r["F"][key] for r in b]
    n=0; t=0
    for xi in x:
        for yi in y:
            t+=1
            n+= 1 if xi>yi else (0.5 if xi==yi else 0)
    return n/t if t else 0.5
def best(a,b):
    bk,bv=None,0.5
    for key in KEYS:
        v=auc(a,b,key)
        if abs(v-0.5)>abs(bv-0.5): bk,bv=key,v
    return bk,bv
print("  REAL SEPARATION, every deployable feature (AUC, 0.5 = nothing)")
res=sorted(((auc(INF,FLT,k),k) for k in KEYS),key=lambda t:-abs(t[0]-0.5))
for v,k in res:
    tag="  <- PLANTED, proves the harness works" if k.startswith("PLANTED") else ""
    print("    %-28s %.3f%s" % (k,v,tag))
real=[(v,k) for v,k in res if not k.startswith("PLANTED")]
bv,bk=real[0]
print()
print("  best REAL feature: %s at AUC %.3f" % (bk,bv))
# permuted ceiling, shuffled AT CASE LEVEL
cases=list({r["case"] for r in INF}|{r["case"] for r in FLT})
byc=defaultdict(list)
for r in INF+FLT: byc[r["case"]].append(r)
ni=len({r["case"] for r in INF})
KEYS=[k for k in KEYS if not k.startswith("PLANTED")]
rnd=random.Random(31337); nm=[]
for _ in range(300):
    rnd.shuffle(cases)
    A=[r for c in cases[:ni] for r in byc[c]]
    B=[r for c in cases[ni:] for r in byc[c]]
    if not A or not B: continue
    _,v=best(A,B); nm.append(abs(v-0.5))
nm.sort()
p=(sum(1 for x in nm if x>=abs(bv-0.5))+1)/(len(nm)+1)
print("  PERMUTED CEILING, labels shuffled BY CASE, whole search repeated 300x")
print("    null best |AUC-0.5|: median %.3f   75th %.3f   95th %.3f   max %.3f"
      % (st.median(nm),nm[int(.75*len(nm))],nm[int(.95*len(nm))],nm[-1]))
print("    real best |AUC-0.5| = %.3f  ->  p = %.3f" % (abs(bv-0.5),p))
print()
print("  %s" % ("SEPARABLE at this ceiling" if p<0.05 else
                "NOT SEPARABLE - the best real feature is inside the noise floor"))
