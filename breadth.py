"""MORE OF THEM: does the NUMBER of distinct actors scale with how much they knew?

The user, 2026-11-08: "if they know more ther make more and there more of them
also"

Everything so far asked whether ONE order was big. This asks how MANY
independent actors took the same side. Better information should recruit more
participants, not just a larger clip.

Counted per case, on outright OTM calls only:
  ORDERS   distinct (instant, contract) - one actor's one decision
  STRIKES  distinct contracts touched at size - breadth across the chain
  RUNS     distinct fill-runs (one actor working an order through the book)

CONTROLLED FOR ACTIVITY, because a bigger event has higher IV and more volume,
and SIX markers in this project have turned out to be activity in disguise
(iv-is-the-benchmark, spoor-trace-is-busyness: +29pt -> -2pt when matched).
So every count is divided by the case's total option premium as well as shown
raw, and the arms are compared on an activity-matched subset.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, json, pathlib, random, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
MINPREM=float(sys.argv[1]) if len(sys.argv)>1 else 10000.0
def T(s): return dt.datetime.fromisoformat(s)
def segof(g):
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
C=defaultdict(lambda: {"ord":0,"strikes":set(),"prem":0.0,"allopt":0.0,"lots":0.0,"runs":0})
bycon=defaultdict(list)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if GAP.get((sym,anch)) is None: continue
    c=(sym,anch); C[c]["allopt"]+=v["prem"]
    if side!="C" or v["otm"] is None or v["otm"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    if v["prem"]<MINPREM: continue
    C[c]["ord"]+=1; C[c]["strikes"].add((iso(exp),strike))
    C[c]["prem"]+=v["prem"]; C[c]["lots"]+=v["size"]
    bycon[(sym,anch,iso(exp),strike)].append((T(ts),v["px"]))
for key,lst in bycon.items():
    lst.sort(); i=0
    while i<len(lst):
        j=i; p0=lst[i][1]
        while j+1<len(lst) and (lst[j+1][0]-lst[j][0]).total_seconds()<=120 \
              and abs(lst[j+1][1]-p0)<=0.15*max(p0,.01): j+=1
        if j-i+1>=3: C[(key[0],key[1])]["runs"]+=1
        i=j+1
R=[dict(sym=c[0],anch=c[1],gap=GAP[c],seg=segof(GAP[c]),
        n=v["ord"],nst=len(v["strikes"]),runs=v["runs"],prem=v["prem"],allopt=v["allopt"],
        dens=v["ord"]/(v["allopt"]/1e6) if v["allopt"]>0 else 0)
   for c,v in C.items() if v["allopt"]>0]
print("  %d cases.  'actor' = one outright OTM call order >= $%s" % (len(R),f"{MINPREM:,.0f}"))
print()
print("  RAW COUNTS BY OUTCOME")
print("  %-10s%7s%11s%11s%10s%15s%16s"
      % ("segment","cases","med ORDERS","med STRIKES","med RUNS","med OTM-C $","med option $"))
for s2 in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    s=[r for r in R if r["seg"]==s2]
    if not s: continue
    print("  %-10s%7d%11.0f%11.0f%10.0f%15s%16s"
          % (s2,len(s),st.median([r["n"] for r in s]),st.median([r["nst"] for r in s]),
             st.median([r["runs"] for r in s]),
             f"{st.median([r['prem'] for r in s]):,.0f}",
             f"{st.median([r['allopt'] for r in s]):,.0f}"))
up=[r for r in R if r["seg"]=="UP10"]; fl=[r for r in R if r["seg"]=="FLAT"]
print("    UP10 carries %.2fx the FLAT median TOTAL option premium -> the confound"
      % (st.median([r['allopt'] for r in up])/st.median([r['allopt'] for r in fl])))
rnd=random.Random(808)
def ci(a,b,key):
    d=st.median([r[key] for r in a])-st.median([r[key] for r in b]); z=[]
    for _ in range(10000):
        x=[rnd.choice(a) for _ in a]; y=[rnd.choice(b) for _ in b]
        z.append(st.median([r[key] for r in x])-st.median([r[key] for r in y]))
    z.sort(); return d,z[int(.025*len(z))],z[int(.975*len(z))]
print()
print("  ACTIVITY-MATCHED: only FLATs at least half as busy as the median UP10")
q=st.median([r["allopt"] for r in up]); flm=[r for r in fl if r["allopt"]>=0.5*q]
print("    %d UP10 vs %d matched FLAT" % (len(up),len(flm)))
for key,lab in (("n","ORDERS (distinct actors)"),("nst","STRIKES touched"),
                ("runs","FILL-RUNS"),("dens","ORDERS per $1M of option premium")):
    for nm,b in (("all FLAT",fl),("busy FLAT",flm)):
        d,lo,hi=ci(up,b,key)
        print("    %-34s vs %-10s %+8.2f  CI [%+.2f, %+.2f]%s"
              % (lab,nm,d,lo,hi,"  <- off zero" if (lo>0 or hi<0) else ""))
