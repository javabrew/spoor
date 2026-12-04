"""DID THE AGGRESSIVE BUYING BECOME A POSITION, OR CLOSE A SHORT?

This cross has never been measurable. Direction alone cannot tell an informed
buyer from a call writer buying back their own short - both lift the offer.
Open interest alone cannot tell who opened. TOGETHER they can:

    ask_volume high AND dOI ~ +ask_volume   -> buyers OPENED new longs
    ask_volume high AND dOI ~ 0 or negative -> the buying CLOSED shorts
                                               (a hedger unwinding, no view)

Feature, pre-declared:  conversion = dOI / ask_volume  on the contract-day.
Near +1 means the ask-side buying created position. Near 0 or below means it
retired someone's short.

Scored on the dormant-strike population (where dOI is attributable at all) and
on the wider measurable set. Ceiling by label permutation, 2,000 draws.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
BR={("KNSA","2026-10-27"),("AXGN","2026-10-28")}
def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
cases={}
for r in csv.DictReader((H/"playground_cases.csv").open()):
    if r["scheduled"]!="yes" or (r["sym"],r["anchor"]) in BR: continue
    try: cases[(r["sym"],r["anchor"])]=float(r["gap"])
    except Exception: pass
S=defaultdict(dict)
for r in csv.DictReader((H/"DX_optcandle_perday_oct26.signed.csv").open()):
    if r["side"]!="C": continue
    k=(r["under"],nd(r["expiry"]),"%.2f"%float(r["strike"]))
    try: v=float(r["volume"])
    except Exception: continue
    try: oi=float(r.get("open_interest") or "")
    except Exception: oi=None
    try: bv=float(r["bid_volume"]); av=float(r["ask_volume"])
    except Exception: bv=av=None
    S[k][nd(r["date"])]=(v,oi if (oi is not None and oi>0) else None,bv,av)
rows=[]
for (sym,anchor),gap in cases.items():
    best=None
    for k,s in S.items():
        if k[0]!=sym: continue
        ds=sorted(s)
        for i,d in enumerate(ds):
            if d>=anchor or i+1>=len(ds) or ds[i+1]>=anchor: continue
            v,oi,bv,av = s[d]
            v2,oi2,_,_ = s[ds[i+1]]
            if av is None or av<10 or oi is None or oi2 is None: continue
            doi = oi2-oi
            conv = doi/av
            dormant = oi<=40
            if best is None or av>best[0]:
                best=(av,conv,doi,oi,dormant,d,k)
    if best: rows.append(dict(sym=sym,anchor=anchor,gap=gap,askvol=best[0],
                              conv=best[1],doi=best[2],oiprior=best[3],
                              dormant=best[4],date=best[5],k=best[6]))
print("  %d cases have a day with >=10 ask-side contracts AND both OI readings\n"%len(rows))
def auc(v,l):
    pos=[a for a,b in zip(v,l) if b]; neg=[a for a,b in zip(v,l) if not b]
    if not pos or not neg: return 0.5
    n=d=0
    for a in pos:
        for b in neg: d+=1; n+= 1 if a>b else 0.5 if a==b else 0
    return n/d
for nm,sub in (("ALL measurable",rows),("DORMANT strikes only (prior OI<=40)",[r for r in rows if r["dormant"]])):
    if len(sub)<12: 
        print("  %s: only %d cases, below the MIN_ARM floor - not scored\n"%(nm,len(sub))); continue
    labs=[r["gap"]>=10 for r in sub]
    print("  %s: %d cases, %d UP10 = %.0f%% base"%(nm,len(sub),sum(labs),100*sum(labs)/len(sub)))
    vals=[r["conv"] for r in sub]
    obs=auc(vals,labs)
    random.seed(23); draws=[]
    for _ in range(2000):
        sl=labs[:]; random.shuffle(sl); draws.append(auc(vals,sl))
    draws.sort()
    p=sum(1 for x in draws if x>=obs-1e-12)/len(draws)
    print("    conversion = dOI / ask_volume     AUC %.3f   perm med %.3f p95 %.3f max %.3f   p = %.4f"
          %(obs,draws[len(draws)//2],draws[int(.95*len(draws))],max(draws),p))
    q=sorted(vals)
    print("    conversion distribution: p10 %+.2f  p25 %+.2f  med %+.2f  p75 %+.2f  p90 %+.2f"
          %(q[int(.1*len(q))],q[int(.25*len(q))],q[len(q)//2],q[int(.75*len(q))],q[int(.9*len(q))]))
    hi=[r for r in sub if r["conv"]>=0.8]; lo=[r for r in sub if r["conv"]<=0.2]
    for g,gl in ((hi,"conversion >= 0.8  (buying BECAME position)"),(lo,"conversion <= 0.2  (buying CLOSED shorts)")):
        if g:
            u=sum(1 for r in g if r["gap"]>=10)
            print("    %-44s n=%3d  UP10 %d = %3.0f%%  mean gap %+5.1f%%"
                  %(gl,len(g),u,100*u/len(g),st.mean([r["gap"] for r in g])))
    print()
