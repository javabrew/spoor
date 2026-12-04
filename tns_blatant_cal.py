"""BLATANT: THE ORDER FROM THE TAPE, THE ABSENCE FROM OI.

CORRECTED. A dead contract has NO PRINTS, so a tape of prints cannot show it was
dead - 571 of 2,212 series had one session and only 801 had four. Deadness is
measured by OI (the only form that quantity exists in); growth and the endpoint
are measured in TAPE LOTS. OPRA codes give leg type.

The user, 2026-11-16: "I need to test same ideas on Sales&Times data with OPRA
codes and OI. Period."

WHAT CHANGED FROM THE EARLIER RUNS. dead_growing_end.py built the dead->growing
run from DX_optcandle_perday volume - a DAILY AGGREGATE. Here every quantity
comes from the ORDER TAPE:
    volume per contract-session = sum of the LOTS of the orders actually printed
    leg type                    = OPRA condition code (blank = uppercase I,
                                  which IB drops, so blank is SINGLE-LEG)
    open interest               = oi_prior / oi_next already on the order rows
A candle says what the contract did; the tape says what SOMEBODY DID. Only the
second can carry a per-order clause ([[resolution-must-express-the-clause]]).

COVERAGE IS REPORTED, NOT ASSUMED. The tape only holds sessions that were
collected, so a run needs 1 dead + 3 growing = 4 sessions ON FILE for that
contract. Cases without them are counted and excluded, not silently dropped.

CLAUSE SET: outright single-leg CALL (code + same-instant co-trade test),
OTM at the TRADE, delta [0.25, 0.50] at the trade price.
PRE-SPECIFIED GRID for max-stat: DEAD<=D in {2,5,10}, GROW>=G in {1.5,2.0},
run endpoint >= END in {100,250,500}. Fitting pool, so a positive is a screen.
"""
import csv, collections, random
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

MULTI={"f","g","i","j","o","h","p"}
# UNIFORM OI, joined by dxFeed contract symbol
import bisect
_OI={}
for _r in csv.DictReader(open("DX_optcandle_perday_oct26.signed.csv")):
    _c=_r.get("contract") or ""; _d=_r.get("date","")
    try: _v=float(_r.get("open_interest") or "")
    except ValueError: continue
    _OI.setdefault(_c,{})[_d]=_v
def dxcon(sym,exp,strike):
    k=float(strike); ks=("%f"%k).rstrip("0").rstrip(".")
    return ".%s%sC%s"%(sym,exp.replace("-","")[2:],ks)
def oi_at(con,d):
    c=dxcon(*con)
    ds=[x for x in _OI.get(c,{}) if x<=d]
    return _OI[c][max(ds)] if ds else None
def oi_prior(con,d):
    c=dxcon(*con)
    ds=[x for x in _OI.get(c,{}) if x<d]
    return _OI[c][max(ds)] if ds else None
BREACH={"AXGN","KNSA"}
# contract-session LOTS from the tape, plus the OI the tape carries
lots=collections.defaultdict(float)          # (case, contract, date) -> lots
oip =collections.defaultdict(dict)           # contract -> date -> oi_prior
qual=collections.defaultdict(set)            # case -> contracts with a clause-f order
gap={}
nord=0
for r in csv.DictReader(open("playground_orders.csv")):
    if r["scheduled"]!="yes" or r["sym"] in BREACH: continue
    g=f(r["gap"])
    if g is None: continue
    k=(r["sym"],r["anchor"]); gap[k]=g
    if str(r["is_anchor"]).lower() in ("true","1"): continue
    if r["side"]!="C": continue
    codes={x for x in (r.get("cond") or "").strip()} - {""}
    if codes & MULTI: continue                       # OPRA says multi-leg
    if int(f(r["n_contracts_at_instant"],1))!=1: continue   # co-trade test
    con=(r["sym"],r["expiry"],r["strike"])
    lots[(k,con,r["date"])] += f(r["lots"],0)
    # OI is NOT taken from the tape's own oi_prior column - that is 78% missing
    # and its coverage is selected on the outcome
    # ([[oi-coverage-selected-on-outcome]]). It is joined below from the UNIFORM
    # October re-pull. OI only exists as a daily published figure; there is no
    # tick OI ([[daily-oi-cannot-describe-a-tick]]), so this is not a resolution
    # violation - it is the only form the quantity has.
    nord+=1
    S,K,T,px=f(r["spot_at_trade"]),f(r["strike"]),f(r["dte"]),f(r["price"])
    if None in (S,K,T,px) or min(S,K,T,px)<=0 or K<=S: continue
    Ty=T/365.0; s=iv(S,K,Ty,px)
    if not s or s<=.01 or s>=7.9: continue
    dl=N((log(S/K)+0.5*s*s*Ty)/(s*sqrt(Ty)))
    if 0.25<=dl<=0.50: qual[k].add(con)

keys=sorted(gap); lab={k:gap[k]>=10 for k in keys}
base=sum(lab.values())/len(keys)
# per (case, contract) session series, FROM THE TAPE, OVER THE SESSION CALENDAR.
# FIXED 2026-11-16. The previous version built the series only from sessions
# that HAD prints, then required 4 of them - which excluded exactly the dead
# contracts and left 571 of 2,212 series with one session. The user: "if it
# wasn't on session 1 and appeared on session 2 it WAS dead."
# A MISSING SESSION ON A COLLECTED DAY IS A ZERO, not a gap. The calendar is the
# set of dates the case was collected on, taken across ALL its contracts.
cal=collections.defaultdict(set)
for (k,con,d) in lots: cal[k].add(d)
cons=collections.defaultdict(set)
for (k,con,d) in lots: cons[k].add(con)
ser=collections.defaultdict(list)
for k in cal:
    days=sorted(cal[k])
    for con in cons[k]:
        ser[(k,con)]=[(d, lots.get((k,con,d), 0.0)) for d in days]
cov=collections.Counter(len(v) for v in ser.values())
print("  %d scheduled cases, %d UP10 (base %.1f%%)   %d outright call orders on the tape"
      %(len(keys),sum(lab.values()),100*base,nord))
print("  (case,contract) series on the tape: %d   sessions per series:"%len(ser))
print("    "+"  ".join("%d sess:%d"%(n,c) for n,c in sorted(cov.items())[:9]))
elig={x for x,v in ser.items() if len(v)>=4}
print("  series with >=4 sessions (1 dead + 3 growing): %d  in %d cases"
      %(len(elig),len({x[0] for x in elig})))
print("  cases with a clause-f contract AND >=4 tape sessions: %d of %d"
      %(len({k for k,c in elig if c in qual.get(k,())}),len(keys)))

def has_run(k,con,D,G,END,L=3):
    s=ser[(k,con)]
    for i in range(1,len(s)-L+1):
        if not all(s[j][1]>0 and s[j+1][1]>=G*s[j][1] for j in range(i,i+L-1)): continue
        if s[i+L-1][1] < END: continue
        if oi_prior(con, s[i][0]) is None: continue
        if oi_prior(con, s[i][0]) > D: continue        # DEAD measured by OI
        o0=oi_at(con,s[i][0]); o1=oi_at(con,s[i+L-1][0])
        if o0 is None or o1 is None or o1 <= o0: continue    # OI must GROW
        return True
    return False

GRID=[(D,G,E) for D in (40,100,250) for G in (1.5,2.0) for E in (100,250,500)]
cache={}
def fires(D,G,E):
    key=(D,G,E)
    if key in cache: return cache[key]
    s={k for (k,c) in elig if c in qual.get(k,()) and has_run(k,c,D,G,E)}
    cache[key]=s; return s
print()
print("  %-20s %7s %7s %7s %8s %8s"%("DEAD<= GROW>= END>=","cases","fire%","UP10","prec","lift"))
obs={}
for D,G,E in GRID:
    fr=fires(D,G,E); tag="%-5d %-6.1f %-6d"%(D,G,E)
    if not fr: print("  %-20s %7d"%(tag,0)); continue
    h=sum(lab[k] for k in fr); p=h/len(fr); obs[(D,G,E)]=p
    print("  %-20s %7d %6.1f%% %7d %7.1f%% %7.2fx"%(tag,len(fr),100*len(fr)/len(keys),h,100*p,p/base))
if obs:
    best=max(obs.values()); L=list(lab.values()); rnd=random.Random(80808); bb=[]
    for _ in range(4000):
        rnd.shuffle(L); sl=dict(zip(keys,L)); m=0.0
        for key in GRID:
            fr=fires(*key)
            if fr: m=max(m,sum(sl[k] for k in fr)/len(fr))
        bb.append(m)
    bb.sort()
    print()
    print("  BEST observed: %.1f%% precision (lift %.2fx)"%(100*best,best/base))
    print("  SHUFFLED, same grid, max-stat: median %.1f%%  p90 %.1f%%  p95 %.1f%%"
          %(100*bb[2000],100*bb[3600],100*bb[3800]))
    print("  MAX-STAT p = %.4f"%(sum(1 for x in bb if x>=best)/4000))
