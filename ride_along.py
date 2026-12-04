"""IF WE JOINED THEM, WHAT WOULD WE HAVE MADE?

The user, 2026-11-08: "Say 10% of snipers are informed and they made > 500K
together. If we joined them at the right time we would have made 10-20K"

Right question, and it has to be costed against the fires we would ALSO have
joined. Rule: whenever a joinable signal fires on an OTM call, buy $5,000 of
that same contract at the price they paid, hold to the anchor close.

Entry price is the price THEY got. That is generous to us - we would pay the
offer and move it - so every number here is an upper bound.

The pool is enriched for movers (UP10 is ~23% of it against a true 11%), so the
raw total is reported AND reweighted to the measured earnings base rates
(earnings-reaction-base-rates: 11.3/19.3/38.3/20.2/11.0 on 34,624 events).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as dt, json, pathlib, statistics as st, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
exec(open("dollar_winner.py").read().split("W=[]")[0])
STAKE=5000.0
def T(s): return dt.datetime.fromisoformat(s)
def segof(g):
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
TRUE={"UP10":.113,"UP_SOME":.193,"FLAT":.383,"DN_SOME":.202,"DOWN10":.110}

# candidate orders: outright OTM calls, priced on the anchor close
cand=[]
bycon=defaultdict(list)
for k,v in o.items():
    sym,anch,date,ts,exp,strike,side=k
    if side!="C" or v["otm"] is None or v["otm"]<=0 or v["px"]<=0: continue
    if {x for x in v["cond"] if x} & MULTI: continue
    g=GAP.get((sym,anch))
    ser=CLOSE.get((sym,iso(exp),strike,"C"),{})
    if g is None or anch not in ser: continue
    rec=dict(sym=sym,anch=anch,date=date,ts=T(ts),exp=iso(exp),strike=strike,
             otm=v["otm"],lots=v["size"],prem=v["prem"],px=v["px"],
             close=ser[anch],mult=ser[anch]/v["px"],gap=g,seg=segof(g))
    cand.append(rec); bycon[(sym,anch,iso(exp),strike)].append(rec)

def fires_fillrun(minprem,minfills=5,gap_s=120.0,tol=0.15):
    out=[]
    for key,lst in bycon.items():
        lst=sorted(lst,key=lambda r:r["ts"]); i=0
        while i<len(lst):
            j=i; p0=lst[i]["px"]
            while j+1<len(lst) and (lst[j+1]["ts"]-lst[j]["ts"]).total_seconds()<=gap_s \
                  and abs(lst[j+1]["px"]-p0)<=tol*max(p0,.01): j+=1
            seg=lst[i:j+1]
            if len(seg)>=minfills and sum(r["prem"] for r in seg)>=minprem:
                out.append(seg[0])          # we join at the FIRST fill of the run
            i=j+1
    return out
def fires_bigorder(minprem):
    return [r for r in cand if r["prem"]>=minprem]

print("  %d joinable OTM call orders across %d cases"
      % (len(cand),len({(r['sym'],r['anch']) for r in cand})))
print()
print("  %-34s%7s%7s%9s%11s%12s%11s" % ("rule","fires","cases","win rate","$ P&L","per fire","reweighted"))
def score(fires,lab):
    if not fires: print("  %-34s   no fires" % lab); return
    pnl=sum(STAKE*(r["mult"]-1.0) for r in fires)
    win=sum(1 for r in fires if r["mult"]>1)
    bys=defaultdict(list)
    for r in fires: bys[r["seg"]].append(STAKE*(r["mult"]-1.0))
    # per-fire expectation reweighted: average within segment, then weight by TRUE rate
    cov=sum(TRUE[s] for s in bys); rw=sum(TRUE[s]*st.mean(bys[s]) for s in bys)/cov if cov else 0
    print("  %-34s%7d%7d%8.0f%%%11s%12s%11s"
          % (lab,len(fires),len({(r['sym'],r['anch']) for r in fires}),
             100*win/len(fires),f"{pnl:,.0f}",f"{pnl/len(fires):,.0f}",f"{rw:,.0f}"))
for mp in (50000,100000,250000):
    score(fires_fillrun(mp),"fill-run, >= $%s in the run" % f"{mp:,.0f}")
for mp in (25000,100000,250000):
    score(fires_bigorder(mp),"single order >= $%s" % f"{mp:,.0f}")
print()
print("  WHAT THE SNIPERS THEMSELVES MADE, and what 1%% of it looks like")
S=[r for r in cand if r["lots"]>=100 and r["mult"]>=4.0]
tot=sum(r["prem"]*(r["mult"]-1) for r in S)
print("    snipers (>=100 lots, >=4x): %d orders, %d cases, they profited $%s"
      % (len(S),len({(r['sym'],r['anch']) for r in S}),f"{tot:,.0f}"))
print("    their own stake was $%s, so they made %.1fx on it"
      % (f"{sum(r['prem'] for r in S):,.0f}",1+tot/sum(r['prem'] for r in S)))
print()
print("    IF WE HAD JOINED EVERY ONE AT $%s, KNOWING WHICH THEY WERE:" % f"{STAKE:,.0f}")
print("      our profit would be $%s on $%s staked"
      % (f"{sum(STAKE*(r['mult']-1) for r in S):,.0f}",f"{STAKE*len(S):,.0f}"))
print("    that is the CEILING - it requires knowing the answer in advance.")
print()
print("  THE COST OF NOT KNOWING: the same >=100-lot, OTM-call population")
P=[r for r in cand if r["lots"]>=100]
pnl=sum(STAKE*(r["mult"]-1) for r in P)
bys=defaultdict(list)
for r in P: bys[r["seg"]].append(STAKE*(r["mult"]-1.0))
cov=sum(TRUE[s] for s in bys); rw=sum(TRUE[s]*st.mean(bys[s]) for s in bys)/cov if cov else 0
print("    joining ALL %d of them at $%s: $%s total, $%s per fire"
      % (len(P),f"{STAKE:,.0f}",f"{pnl:,.0f}",f"{pnl/len(P):,.0f}"))
print("    reweighted to the true earnings base rates: $%s per fire" % f"{rw:,.0f}")
print("    %d of %d are the snipers (%.1f%%)" % (len(S),len(P),100*len(S)/len(P)))
print("    %-10s%8s%12s%14s" % ("segment","fires","per fire","true weight"))
for s2 in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    if s2 not in bys: continue
    print("    %-10s%8d%12s%13.0f%%" % (s2,len(bys[s2]),f"{st.mean(bys[s2]):,.0f}",100*TRUE[s2]))
