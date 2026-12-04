"""WAS DEAD, STAYS ALIVE, AND GROWS. The user, 2026-11-16.

NOT the one-session wake-up (tested, max-stat p=0.51) and NOT a re-firing
detector. This is the user's own ESCALATING-VOLUME TRACE - "2-56-235-467 in
volume with growing OI it must be a buyer and most likely informed one", LR 1.90
reproducing in both years, recorded as underpowered not refuted - with ONE
TIGHTENING: the run must START FROM DEAD, and on the CALL side.

NO CONTRADICTION WITH [[spoor-persistence-is-a-disqualifier]]. That was measured
on M&A deals and tested a DETECTOR RE-FIRING three sessions later (12% vs 25%).
A contract accumulating over consecutive sessions is a different object.

PRE-SPECIFIED, declared as a grid for max-stat correction:
    DEAD   session before the run has volume <= D       D in {2, 5, 10}
    GROWS  each session's volume >= G x the previous     G in {1.5, 2.0}
    RUN    at least 3 consecutive sessions
    OI     open interest at the end of the run > at the start
            (one-session lag convention, [[oi-lag-and-missing-data]])
Volume AND open interest from DX_optcandle_perday_oct26.signed.csv, the UNIFORM
re-pull - never playground_orders.csv's outcome-selected oi_prior.
The contract must carry an order passing clause f.
FITTING POOL: a positive is a screen, never evidence.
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

V=collections.defaultdict(dict); OI=collections.defaultdict(dict)
for r in csv.DictReader(open("DX_optcandle_perday_oct26.signed.csv")):
    c=r.get("contract") or ""; d=r.get("date","")
    v=f(r.get("volume")); o=f(r.get("open_interest"))
    if v is not None: V[c][d]=v
    if o is not None: OI[c][d]=o
SER={c:sorted(x.items()) for c,x in V.items()}

BREACH={"AXGN","KNSA"}
want=collections.defaultdict(set); gap={}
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
    want[(r["sym"],r["anchor"])].add((con(r["sym"],r["expiry"],r["side"],r["strike"]), r["anchor"]))

keys=sorted(gap); lab={k:gap[k]>=10 for k in keys}
base=sum(lab.values())/len(keys)
print("  %d scheduled cases, %d UP10 (base %.1f%%)   %d cases carry a clause-f contract"
      %(len(keys),sum(lab.values()),100*base,len(want)))

def has_run(c, anchor, D, G, END, L=3):
    """a DEAD->GROWING run of >=L sessions, entirely BEFORE the anchor."""
    ser=[(d,v) for d,v in SER.get(c,[]) if d < anchor]
    if len(ser) < L+1: return False
    for i in range(1, len(ser)-L+1):
        if ser[i-1][1] > D: continue                      # must start DEAD
        ok=True
        for j in range(i, i+L-1):
            if ser[j][1] <= 0 or ser[j+1][1] < G*ser[j][1]: ok=False; break
        if not ok: continue
        if ser[i+L-1][1] < END: continue   # THE RUN MUST REACH A REAL SIZE.
        # 2-56-235-467 is impressive for the 467, not for the ratios. Without an
        # absolute endpoint, 1->2->3 lots passes and the clause fires on half the
        # pool (measured: 44-60%).
        o0=OI.get(c,{}).get(ser[i][0]); o1=OI.get(c,{}).get(ser[i+L-1][0])
        if o0 is None or o1 is None or o1 <= o0: continue  # OI must GROW
        return True
    return False

GRID=[(D,G,E) for D in (2,5,10) for G in (1.5,2.0) for E in (100,250,500)]
cache={}
def fires(D,G,E):
    if (D,G,E) in cache: return cache[(D,G,E)]
    s={k for k,cs in want.items() if any(has_run(c,a,D,G,E) for c,a in cs)}
    cache[(D,G,E)]=s; return s
print()
print("  %-20s %7s %7s %7s %8s %8s"%("DEAD<= GROW>= END>=","cases","fire%","UP10","prec","lift"))
obs={}
for D,G,E in GRID:
    fr=fires(D,G,E)
    tag="%-5d %-6.1f %-6d"%(D,G,E)
    if not fr: print("  %-20s %7d"%(tag,0)); continue
    h=sum(lab[k] for k in fr); p=h/len(fr); obs[(D,G,E)]=p
    print("  %-20s %7d %6.1f%% %7d %7.1f%% %7.2fx"
          %(tag,len(fr),100*len(fr)/len(keys),h,100*p,p/base))
if obs:
    best=max(obs.values())
    L=list(lab.values()); rnd=random.Random(80808); bb=[]
    for _ in range(4000):
        rnd.shuffle(L); sl=dict(zip(keys,L)); m=0.0
        for D,G,E in GRID:
            fr=fires(D,G,E)
            if fr: m=max(m,sum(sl[k] for k in fr)/len(fr))
        bb.append(m)
    bb.sort(); pv=sum(1 for x in bb if x>=best)/4000
    print()
    print("  BEST observed precision over the declared grid: %.1f%%  (lift %.2fx)"%(100*best,best/base))
    print("  SHUFFLED, same grid, max-stat: median %.1f%%  p90 %.1f%%  p95 %.1f%%"
          %(100*bb[2000],100*bb[3600],100*bb[3800]))
    print("  MAX-STAT p = %.4f"%pv)
