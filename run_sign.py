"""CAN A RUN OF FILLS BE SIGNED FROM ITS OWN PRICE TREND? No quotes needed.

The user, 2026-11-08: "9-13% NOT GOOD" - that is the share of large call orders
whose side we can determine from an IB quote. The gap is structural (26% are
auctions/crosses with no aggressor; IB has no quote for most of the rest), so
the question is whether the TAPE ALONE can sign an order.

MECHANISM: someone accumulating size lifts SUCCESSIVE OFFERS, so the price
drifts UP through the run. Someone distributing hits successive bids and it
drifts DOWN. That is a claim about a CAMPAIGN across minutes, not about one
instant - an earlier test of the gradient WITHIN a single order came back
inverted with no mechanism and was dropped.

A RUN = consecutive orders in the SAME contract, each within GAP_S of the last.
Validated against orders where IB DID give a lean: does the run's price trend
agree with the quote-derived side?
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, pathlib, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
GAP_S=float(sys.argv[1]) if len(sys.argv)>1 else 300.0
MINFILL=int(sys.argv[2]) if len(sys.argv)>2 else 3
MULTI={"f","g","i","j","o","h","p"}
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
def T(s): return dt.datetime.fromisoformat(s)
L={}
for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
    if r.get("lean") not in (None,""):
        L[(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])]=f(r["lean"])
O=defaultdict(lambda:{"px":0.,"size":0.,"prem":0.,"cond":set()})
for t in ("p1_ticks_clean.csv","p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv",
          "batch1_ticks_clean.csv","ticks_set_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if iso(r["date"])>=r["anchor"]: continue
        k=(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])
        d=O[k]; d["px"]=f(r["price"]); d["size"]+=f(r["size"]); d["prem"]+=f(r["prem"])
        d["cond"].add(r.get("cond",""))
con=defaultdict(list)
for k,v in O.items():
    if {x for x in v["cond"] if x} & MULTI: continue
    con[(k[0],k[1],k[2],k[4],k[5],k[6])].append((T(k[3]),k,v))
runs=[]
for key,lst in con.items():
    lst.sort()
    i=0
    while i<len(lst):
        j=i
        while j+1<len(lst) and (lst[j+1][0]-lst[j][0]).total_seconds()<=GAP_S: j+=1
        seg=lst[i:j+1]
        if len(seg)>=MINFILL: runs.append(seg)
        i=j+1
print("  %d runs of >=%d fills within %.0fs, same contract, outright" % (len(runs),MINFILL,GAP_S))
pairs=[]
for seg in runs:
    px=[v["px"] for _,_,v in seg]
    # trend: sign of the last-minus-first, and a volume-weighted slope
    trend=px[-1]-px[0]
    n=len(px); xm=(n-1)/2; ym=st.mean(px)
    den=sum((i-xm)**2 for i in range(n)) or 1
    slope=sum((i-xm)*(px[i]-ym) for i in range(n))/den
    for tsx,k,v in seg:
        lk=(k[0],k[2],k[3],k[4],k[5],k[6])
        if lk in L:
            pairs.append((L[lk],trend,slope,v["prem"],len(seg)))
print("  %d fills inside those runs have an IB lean to validate against" % len(pairs))
if not pairs: raise SystemExit("  nothing to validate")
print()
def rep(lab,sel):
    s=[p for p in pairs if sel(p)]
    if len(s)<10: print("  %-32s n=%d too few" % (lab,len(s))); return
    ag=sum(1 for ln,tr,sl,pr,nf in s if (tr>0)==(ln>0))
    agS=sum(1 for ln,tr,sl,pr,nf in s if (sl>0)==(ln>0))
    nz=[p for p in s if p[1]!=0]
    agN=sum(1 for ln,tr,sl,pr,nf in nz if (tr>0)==(ln>0))
    print("  %-32s n=%4d   trend %3.0f%%   slope %3.0f%%   trend!=0 %3.0f%% (n=%d)"
          % (lab,len(s),100*ag/len(s),100*agS/len(s),
             100*agN/len(nz) if nz else 0,len(nz)))
print("  SIGN AGREEMENT between the run's price trend and the IB lean")
print("  (50%% = chance. >60%% would be usable; the lean is 56/44 bought/sold)")
rep("all fills in runs",lambda p:True)
rep("|lean| >= 0.5 (clear side)",lambda p:abs(p[0])>=0.5)
rep("|lean| >= 0.9 (unambiguous)",lambda p:abs(p[0])>=0.9)
rep("runs of >=5 fills",lambda p:p[4]>=5)
rep("runs of >=8 fills",lambda p:p[4]>=8)
rep("fill premium >= $10k",lambda p:p[3]>=10000)
print()
clear=[p for p in pairs if abs(p[0])>=0.9 and p[1]!=0]
if len(clear)>=10:
    ag=sum(1 for ln,tr,sl,pr,nf in clear if (tr>0)==(ln>0))
    import math
    pv=sum(math.comb(len(clear),i)*0.5**len(clear) for i in range(ag,len(clear)+1))
    print("  BEST CELL: unambiguous lean, non-flat trend: %d of %d agree (%.0f%%), p=%.3f"
          % (ag,len(clear),100*ag/len(clear),pv))
