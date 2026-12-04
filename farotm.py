"""EVERY far-OTM put PURCHASE before a gapped-down earnings print.

The user: "the far-OTM put is the better expression = YES". Measured:
5-15 delta puts returned a median +183% against +106% for 40-delta positions
and +98% for call writing, which is capped at the premium. So that is where an
informed bear should be, and therefore where the trace should be.

No "dominant block" restriction and a lower size floor - a 5-delta position
worth real money can be a few hundred contracts. Every qualifying purchase is
listed with what it actually made.

QUALIFY  pre-event, ask share >= 0.65, open interest rising on the next
         session, delta between DLO and DHI, premium >= PMIN dollars
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
R = 0.04
DLO, DHI, PMIN = -0.20, -0.03, 25000
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def N(x): return 0.5*(1.0+math.erf(x/math.sqrt(2.0)))
def delta(S,K,iv,dte):
    if not (S>0 and K>0 and iv>0 and dte>0): return None
    T=dte/365.0
    try: d1=(math.log(S/K)+(R+0.5*iv*iv)*T)/(iv*math.sqrt(T))
    except (ValueError,ZeroDivisionError): return None
    return N(d1)-1.0

CON=defaultdict(dict); gap={}
for r in csv.DictReader(open(H/"panel_sched.csv")):
    if r["grp"]!="EARN_GAP_DOWN" or r["side"]!="P": continue
    oi=f(r["open_interest"])
    CON[(r["sym"],r["anchor"],r["contract"])][r["date"]]=dict(
        half=r["half"], oi=(oi if oi>0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), spot=f(r["spot"]), dte=f(r["dte"]),
        iv=f(r["imp_volatility"]), c=f(r["close"]))
    gap[(r["sym"],r["anchor"])]=f(r["gap"])

clips=defaultdict(list); sess=defaultdict(set)
for k,days in CON.items():
    for d,rr in days.items():
        if rr["half"]!="PRE": continue
        sess[(k[0],k[1])].add(d)
        if rr["cnt"]>0 and rr["v"]>0: clips[(k[0],k[1])].append(rr["v"]/rr["cnt"])
medclip={k:st.median(v) for k,v in clips.items() if v}

HITS=defaultdict(list)
for (sym,anch,con),days in CON.items():
    case=(sym,anch); mc=medclip.get(case) or 1.0
    order=sorted(sess[case])
    for d in sorted(days):
        rr=days[d]
        if rr["half"]!="PRE" or rr["v"]<=0 or rr["cnt"]<=0: continue
        tt=rr["a"]+rr["b"]
        if tt<=0 or rr["a"]/tt < 0.65: continue          # BOUGHT
        nx=[x for x in sorted(days) if x>d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"]-rr["oi"] <= 0: continue     # OPENED
        dl=delta(rr["spot"],rr["K"],rr["iv"],rr["dte"])
        if dl is None or not (DLO <= dl <= DHI): continue
        prem=rr["v"]*rr["c"]*100
        if prem < PMIN: continue
        post=sorted(x for x in days if days[x]["half"]=="POST")
        ep=rr["c"]; r1=rb=None
        if post and ep>0:
            x1=days[post[0]]["c"]; bst=max(days[x]["c"] for x in post)
            r1=(x1/ep-1) if x1 else -1.0; rb=(bst/ep-1) if bst else -1.0
        HITS[case].append(dict(con=con,date=d,v=rr["v"],prem=prem,delta=dl,
            iv=rr["iv"],dte=rr["dte"],mult=(rr["v"]/rr["cnt"])/mc,entry=ep,
            r1=r1,rb=rb,sb=len(order)-1-order.index(d)))

cases=sorted(gap)
print(f"  GAPPED DOWN cases: {len(cases)}")
print(f"  far-OTM put purchases: delta {DLO} to {DHI}, premium >= ${PMIN:,}, "
      f"bought at the offer, open interest rising")
print(f"  cases containing at least one: {len(HITS)} of {len(cases)} "
      f"({100*len(HITS)/len(cases):.0f}%)")
allh=[h for v in HITS.values() for h in v]
print(f"  total such purchases: {len(allh)}\n")
if allh:
    rr=[h["r1"] for h in allh if h["r1"] is not None]
    rb=[h["rb"] for h in allh if h["rb"] is not None]
    print(f"  median return at the first post-event close : {100*st.median(rr):+.0f}%")
    print(f"  median BEST return in the 25-day post window: {100*st.median(rb):+.0f}%")
    print(f"  share that lost money: {100*sum(1 for x in rr if x<0)/len(rr):.0f}%")
    print(f"  median premium ${st.median(h['prem'] for h in allh):,.0f}   "
          f"median delta {st.median(h['delta'] for h in allh):+.3f}   "
          f"median dte {st.median(h['dte'] for h in allh):.0f}")

print("\n  THE LARGEST ONE PER CASE, every case, worst gap first")
print("  %-6s%-11s%7s%-12s%8s%7s%7s%6s%6s%9s%9s%9s"
      % ("sym","anchor","gap","contract","vol","delta","entry","dte","sess","prem $","ret d+1","best"))
for case in sorted(HITS, key=lambda c: gap[c]):
    h=max(HITS[case], key=lambda x: x["prem"])
    print("  %-6s%-11s%+7.0f%-12s%8.0f%7.2f%7.2f%6.0f%6d%9.0f%8s%9s"
          % (case[0],case[1],gap[case],h["con"][-11:],h["v"],h["delta"],
             h["entry"],h["dte"],h["sb"],h["prem"],
             ("%+.0f%%"%(100*h["r1"])) if h["r1"] is not None else "-",
             ("%+.0f%%"%(100*h["rb"])) if h["rb"] is not None else "-"))
