"""BLATANT = A DEAD CONTRACT, AND THE ONE ORDER INSIDE THE WAKING SESSION.

The user, correcting the session form: "Not the session but the ORDER within
that session." So DEAD is a property of the contract's PRIOR sessions, and
BLATANT is a property of a SINGLE ORDER in the waking session - not of the
session total, which several dribbling orders can reach.

The user's own definition, chosen 2026-11-16 over two wrong ones I had built:
the unit is the CONTRACT-SESSION, several orders are allowed, but THE SESSION
MUST BE THE ANOMALY - from ~nothing to a lot. No absolute dollar floor: the
JUMP is the test. My earlier versions summed contract-day PREMIUM to $2,500,
which fired on 69% of cases because a dozen dribbling orders add up to $2,500
on almost any name.

DATA. Volume and OI come from DX_optcandle_perday_oct26.signed.csv, the UNIFORM
October re-pull - NOT from playground_orders.csv's own oi_prior column, whose
coverage is selected on the outcome ([[oi-coverage-selected-on-outcome]]). This
file covers 74% of the playground's contract-days with balanced coverage
(UP10 median 87.8%, non-UP10 94.1%).

PRE-SPECIFIED, and declared as a GRID so the p-value can be max-stat corrected
rather than presented as a menu ([[feedback-no-post-hoc-p-value-menus]]):
    DEAD   = max volume over the prior 5 sessions <= D        D in {2, 5, 10}
    WAKES  = this session's volume >= W                       W in {100, 250, 500}
The 3x3 grid is fixed before scoring. Max-stat p is over all 9.

The contract must also carry an order passing clause f - outright single-leg
CALL, OTM at the trade, delta in [0.25, 0.50].

FITTING POOL: a positive is a SCREEN, never evidence.
"""
import csv, collections, random, bisect
from math import log, sqrt, erf

def N(x): return 0.5*(1+erf(x/sqrt(2)))
def bs(S,K,T,s):
    d1=(log(S/K)+0.5*s*s*T)/(s*sqrt(T)); return S*N(d1)-K*N(d1-s*sqrt(T))
def iv(S,K,T,px):
    lo,hi=1e-4,8.0
    if px<=max(S-K,0)+1e-9 or px>=S: return None
    for _ in range(60):
        m=.5*(lo+hi)
        if bs(S,K,T,m)<px: lo=m
        else: hi=m
    return .5*(lo+hi)
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def con(sym,exp,side,strike):
    k=f(strike); ks=('%f'%k).rstrip('0').rstrip('.')
    return '.%s%s%s%s'%(sym,exp.replace('-','')[2:],side,ks)

# ---- clean per-contract session series -------------------------------------
VOL=collections.defaultdict(dict)
for r in csv.DictReader(open("DX_optcandle_perday_oct26.signed.csv")):
    c=r.get("contract") or ""
    v=f(r.get("volume"))
    if v is not None: VOL[c][r.get("date","")]=v
SER={c:sorted(d.items()) for c,d in VOL.items()}
IDX={c:[x[0] for x in s] for c,s in SER.items()}

def prior_and_now(c,d,n=5):
    if c not in IDX: return None
    j=bisect.bisect_left(IDX[c],d)
    if j>=len(IDX[c]) or IDX[c][j]!=d: return None    # need THIS session
    if j<1: return None
    pri=[v for _,v in SER[c][max(0,j-n):j]]
    if not pri: return None
    return max(pri), SER[c][j][1]

# ---- candidate contract-sessions carrying a clause-f order -----------------
BREACH={"AXGN","KNSA"}
cand=[]; gap={}
for r in csv.DictReader(open("playground_orders.csv")):
    if r["scheduled"]!="yes" or r["sym"] in BREACH: continue
    if str(r["is_anchor"]).lower() in ("true","1"): continue
    g=f(r["gap"])
    if g is None: continue
    gap[(r["sym"],r["anchor"])]=g
    if r["side"]!="C" or r["leg_type"]!="SINGLE": continue
    if int(f(r["n_contracts_at_instant"],1))!=1: continue
    S,K,T,px=f(r["spot_at_trade"]),f(r["strike"]),f(r["dte"]),f(r["price"])
    if None in (S,K,T,px) or min(S,K,T,px)<=0 or K<=S: continue
    Ty=T/365.0; s=iv(S,K,Ty,px)
    if not s or s<=.01 or s>=7.9: continue
    dl=N((log(S/K)+0.5*s*s*Ty)/(s*sqrt(Ty)))
    if not (0.25<=dl<=0.50): continue
    cand.append(((r["sym"],r["anchor"]), con(r["sym"],r["expiry"],r["side"],r["strike"]),
                 r["date"], int(f(r["lots"],0))))

keys=sorted(gap); lab={k:gap[k]>=10 for k in keys}
base=sum(lab.values())/len(keys)
rows=[]
for k,c,d,lots in cand:
    pn=prior_and_now(c,d)
    if pn is None: continue
    rows.append((k,c,d,pn[0],lots))      # x[4] is now the ORDER's lots
print("  %d scheduled cases, %d UP10 (base %.1f%%)"%(len(keys),sum(lab.values()),100*base))
print("  clause-f ORDERS in contracts with a clean volume series: %d  (%d cases)"
      %(len(rows),len({x[0] for x in rows})))

NDRAW=4000; rnd=random.Random(80808)
def fires(D,W): return {x[0] for x in rows if x[3]<=D and x[4]>=W}   # x[4]=ORDER lots
GRID=[(D,W) for D in (2,5,10) for W in (25,50,100)]
print()
print("  %-16s %7s %7s %7s %8s %8s"%("DEAD<=  ORDER>=","cases","fire%","UP10","prec","lift"))
obs={}
for D,W in GRID:
    fr=fires(D,W)
    if not fr: print("  %-16s %7s"%("%-6d %-7d"%(D,W),"0")); continue
    h=sum(lab[k] for k in fr); p=h/len(fr); obs[(D,W)]=(len(fr),h,p)
    print("  %-16s %7d %6.1f%% %7d %7.1f%% %7.2fx"
          %("%-6d %-7d"%(D,W),len(fr),100*len(fr)/len(keys),h,100*p,p/base))
# MAX-STAT over the declared 3x3 grid
best=max(obs.values(), key=lambda t:t[2])[2] if obs else None
L=list(lab.values()); bb=[]
for _ in range(NDRAW):
    rnd.shuffle(L); sl=dict(zip(keys,L))
    m=0.0
    for D,W in GRID:
        fr=fires(D,W)
        if fr: m=max(m, sum(sl[k] for k in fr)/len(fr))
    bb.append(m)
bb.sort()
pv=sum(1 for x in bb if x>=best)/NDRAW
print()
print("  BEST observed precision over the declared 3x3 grid: %.1f%%  (lift %.2fx)"%(100*best,best/base))
print("  SHUFFLED labels, SAME grid, same max-stat, %d draws:"%NDRAW)
print("    median %.1f%%   p90 %.1f%%   p95 %.1f%%   max %.1f%%"
      %(100*bb[NDRAW//2],100*bb[int(.9*NDRAW)],100*bb[int(.95*NDRAW)],100*bb[-1]))
print("  MAX-STAT p = %.4f"%pv)
