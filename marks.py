"""FIND THE MARKED BALLS.

The user, 2026-11-08: "We should have a lot of winners and a lot of losers, but
small part of those winners look more informed, or more unusual, or more ...
something. If we have 100 black and 100 white balls in a box but some have
little marks or scratches, find those with marked"

That is a different instrument from everything tried today. Not "do winners
differ from losers on average" - they do not, because both groups are mostly
hedges, spread legs and ordinary speculation. Instead: enumerate MARKS, each one
RARE by construction, and ask which marks sit on winners more often than on
losers.

A mark must be:
  RARE       fires on a minority of cases, or it cannot be a mark
  VISIBLE AT THE TRADE  no outcome, no next-session OI, no anchor date except
             through the published earnings calendar
  MECHANICAL not a tuned threshold on a continuous score

Scored on PRECISION with the pool's own base rate beside it, and - because this
IS a search over many marks - against a MAX-STATISTIC permutation ceiling with
labels shuffled by CASE.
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
sys.argv=["x","2000"]
exec(open("unusual.py").read().split("print(\"  %d orders >= $%s before their anchor\"")[0])
# richer per-trade context
CDAYVOL=defaultdict(float); CDAYN=defaultdict(int); CDAYPX=defaultdict(list)
for k,v in orders.items():
    ck=(k[0],k[1],iso(k[2]),k[4],k[5],k[6])
    CDAYVOL[ck]+=v["size"]; CDAYN[ck]+=1; CDAYPX[ck].append(v["px"])
SESSPREM=defaultdict(float)
for k,v in orders.items(): SESSPREM[(k[0],k[1],iso(k[2]))]+=v["prem"]
def marks(r):
    """Binary marks, each computed from what is knowable at the trade."""
    M={}
    ck=(r["sym"],r["anch"],r["date"],r["exp"],r["strike"],r["side"])
    dayvol=CDAYVOL.get(ck,0.0); dayn=CDAYN.get(ck,0); pxs=CDAYPX.get(ck,[])
    M["orphan_8pct"]=         r["orphan"] is not None and r["orphan"]>=8
    M["virgin_contract"]=     bool(r["virgin"])
    M["clip_10x_own"]=        r["vs_con"] is not None and r["vs_con"]>=10
    M["exceeds_own_OI"]=      r["vs_oi"] is not None and r["vs_oi"]>=1.0
    M["half_of_contract_day"]=dayvol>0 and r["lots"]/dayvol>=0.5
    M["only_trade_in_day"]=   dayn==1
    M["last_15min"]=          r["late"] is not None and r["late"]<=15
    M["first_15min"]=         r["late"] is not None and r["late"]>=375
    M["at_day_high_px"]=      bool(pxs) and r["px"]>=max(pxs)-1e-9
    M["round_lot_250plus"]=   r["lots"]>=250 and abs(r["lots"]-round(r["lots"]/250)*250)<1e-9
    M["round_lot_1000"]=      abs(r["lots"]-round(r["lots"]/1000)*1000)<1e-9 and r["lots"]>=1000
    M["not_package"]=         r["leg"] in ("sgl","?")
    M["single_leg_coded"]=    r["leg"]=="sgl"
    M["dominates_session"]=   SESSPREM[(r["sym"],r["anch"],r["date"])]>0 and \
                              r["prem"]/SESSPREM[(r["sym"],r["anch"],r["date"])]>=0.5
    M["cheap_under_1dollar"]= 0<r["px"]<1.0
    M["deep_otm_15plus"]=     r["otm"] is not None and r["otm"]>=15
    M["near_money_0to5"]=     r["otm"] is not None and 0<=r["otm"]<=5
    if r["lean"] is not None:
        M["lean_at_ask"]=     r["lean"]>=0.9
    # conjunctions worth naming, each still rare
    M["orphan_AND_notpkg"]=   M["orphan_8pct"] and M["not_package"]
    M["orphan_AND_clip10x"]=  M["orphan_8pct"] and M["clip_10x_own"]
    M["virgin_AND_notpkg"]=   M["virgin_contract"] and M["not_package"]
    M["dominates_AND_notpkg"]=M["dominates_session"] and M["not_package"]
    M["lastmin_AND_notpkg"]=  M["last_15min"] and M["not_package"]
    return M
CALLS=[r for r in rows if r["side"]=="C" and r["gap"] is not None]
print("  %d pre-anchor CALL orders >= $%s, %d cases"
      % (len(CALLS),f"{MINPREM:,.0f}",len({(r['sym'],r['anch']) for r in CALLS})))
ALLC={(r["sym"],r["anch"]) for r in CALLS}
GP={c:GAP[c] for c in ALLC}
base=sum(1 for c in ALLC if GP[c]>=10)/len(ALLC)
print("  baseline P(gap >= +10%%) over these cases: %.0f%% (%d of %d)"
      % (100*base,sum(1 for c in ALLC if GP[c]>=10),len(ALLC)))
MK=sorted({k for r in CALLS for k in marks(r)})
FIRED={}
for r in CALLS: r["_m"]=marks(r)
print()
print("  EVERY MARK: how rare, and how often it sits on a winner")
print("  %-26s%8s%8s%10s%11s%8s" % ("mark","trades","cases","fire rate","precision","lift"))
res=[]
for m in MK:
    fc={(r["sym"],r["anch"]) for r in CALLS if r["_m"].get(m)}
    nt=sum(1 for r in CALLS if r["_m"].get(m))
    if not fc: continue
    prec=sum(1 for c in fc if GP[c]>=10)/len(fc)
    fr=len(fc)/len(ALLC)
    res.append((prec,fr,len(fc),m,nt))
    print("  %-26s%8d%8d%9.0f%%%10.0f%%%8.2fx" % (m,nt,len(fc),100*fr,100*prec,prec/base))
print()
# a mark must be a MINORITY; judge only those
CAND=[x for x in res if x[1]<=0.25 and x[2]>=4]
print("  MARKS THAT ARE ACTUALLY RARE (fire on <=25%% of cases, >=4 cases): %d of %d"
      % (len(CAND),len(res)))
CAND.sort(reverse=True)
for prec,fr,nc,m,nt in CAND[:10]:
    print("    %-26s %d cases  fire %.0f%%  precision %.0f%%  lift %.2fx" % (m,nc,100*fr,100*prec,prec/base))
if CAND:
    best=CAND[0]
    print("\n  best rare mark: %s  precision %.0f%% on %d cases (lift %.2fx)"
          % (best[3],100*best[0],best[2],best[0]/base))
    rnd=random.Random(1861); nullmax=[]
    cl=sorted(ALLC)
    for _ in range(2000):
        lab=[1 if GP[c]>=10 else 0 for c in cl]; rnd.shuffle(lab)
        L=dict(zip(cl,lab)); bb=0.0
        for prec,fr,nc,m,nt in CAND:
            fc={(r["sym"],r["anch"]) for r in CALLS if r["_m"].get(m)}
            p=sum(L[c] for c in fc)/len(fc)
            bb=max(bb,p)
        nullmax.append(bb)
    nullmax.sort()
    p=(sum(1 for x in nullmax if x>=best[0])+1)/(len(nullmax)+1)
    print("  MAX-STAT CEILING over the %d rare marks, labels shuffled by case, %d draws"
          % (len(CAND),len(nullmax)))
    print("    null best precision: median %.0f%%  75th %.0f%%  95th %.0f%%  max %.0f%%"
          % (100*st.median(nullmax),100*nullmax[int(.75*len(nullmax))],
             100*nullmax[int(.95*len(nullmax))],100*nullmax[-1]))
    print("    real %.0f%%  ->  p = %.3f" % (100*best[0],p))
