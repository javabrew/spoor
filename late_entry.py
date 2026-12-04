"""WHAT SURVIVES ARRIVING LATE? Entry at the signal vs 1, 2, 3 sessions after.

The user, 2026-11-10: "price is higher, but may we catch 3x out of 6x that they
do, maybe".

The right question for a copying strategy. If the first informed order gets 6x
and a follower who enters two sessions later still gets 3x, being second is a
business. If the follower gets 1.1x, it is not.

For every case with a large OTM call order, take THAT contract and price:
    entry at the order's own fill price   (what the original paid)
    entry at the close 1 / 2 / 3 sessions later
    exit at the anchor close in every case
Closes come from oi_exact.csv, the same source every payoff in this project uses.
"""
import csv, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s"%(e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
CL=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rows=csv.DictReader(open(g))
    except FileNotFoundError: continue
    for r in rows:
        c=f(r.get("close"))
        if c and c>0:
            CL[(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"])][iso(r["date"])]=c
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C]
MULTI=set("fgijohp")
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
MED={k:st.median([f(x["lots"],0) for x in v]) for k,v in B.items()}
rows=[]
for k,v in B.items():
    cand=[r for r in v if r["side"]=="C"
          and not ({c for c in r["cond"].split(",") if c} & MULTI)
          and f(r["otm_at_trade"],-1) is not None and f(r["otm_at_trade"],-1)>0
          and MED[k]>0 and f(r["lots"],0)>=20*MED[k]]
    if not cand: continue
    # the EARLIEST such order - the original, not the biggest
    first=min(cand,key=lambda r:(r["date"],r["ts"]))
    ck=(k[0],first["expiry"],f(first["strike"]),"C")
    ser=CL.get(ck,{})
    if not ser: continue
    on=[d for d in ser if d>=k[1]]
    if not on: continue
    exitp=ser[min(on)]
    entry0=f(first["price"],0)
    if entry0<=0: continue
    d0=first["date"]
    later=sorted(d for d in ser if d>d0 and d<k[1])
    lat=[ser[later[i]] if i<len(later) else None for i in range(3)]
    rows.append((C[k]["segment"],k[0],k[1],entry0,lat,exitp))
print("  %d cases with a large OTM outright call order and a priced contract" % len(rows))
print()
def summarise(sel,lab):
    g=[r for r in rows if sel(r)]
    if not g: return
    m0=[r[5]/r[3] for r in g]
    print("  %s  (n=%d)" % (lab,len(g)))
    print("    entry at the order itself : mean %5.2fx   median %5.2fx   >1x in %d" % (
      st.mean(m0),st.median(m0),sum(1 for x in m0 if x>1)))
    for i in range(3):
        sub=[(r[5]/r[4][i]) for r in g if r[4][i] and r[4][i]>0]
        if not sub: continue
        keep=[(r[5]/r[4][i])/(r[5]/r[3]) for r in g if r[4][i] and r[4][i]>0]
        print("    entry %d session(s) later : mean %5.2fx   median %5.2fx   >1x in %2d   keeps %.0f%% of the original multiple" % (
          i+1,st.mean(sub),st.median(sub),sum(1 for x in sub if x>1),100*st.median(keep)))
summarise(lambda r: r[0] in ("UP10","UP_SOME"),"UP cases >=+3%")
print()
summarise(lambda r: r[0]=="UP10","UP10 only")
print()
summarise(lambda r: True,"ALL cases (what you would actually earn, unselected)")
