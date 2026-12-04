"""HOW MANY REAL OPENINGS DOES CLAUSE d THROW AWAY?

Amendment 29v: open interest is unchanged when one side opens and the other
closes, which is the NORMAL outcome for a dealer-facilitated block. Clause d
requires dOI >= the order's own lots, so it REJECTS those.

Count them, then score the counterfactual - what happens if clause d ABSTAINS
on a dOI==0 cell that traded more than the order's own lots, instead of
rejecting?

Three populations:
  REJECTED-STALE  dOI == 0 and day volume > order lots   <- probable facilitation
  REJECTED-REAL   dOI < 0, i.e. net closing              <- correctly rejected
  REJECTED-SMALL  0 < dOI < lots                         <- partial, ambiguous
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, sys
from collections import defaultdict, Counter
sys.path.insert(0,SPOOR_HOME)
from thin_def import oi_cell_ok
H=pathlib.Path(SPOOR_HOME)
BR={("KNSA","2026-10-27"),("AXGN","2026-10-28")}
def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
def qk(sym,d,ts,exp,k):
    try: kk="%.2f"%float(k)
    except Exception: kk=k
    return (sym,nd(d),ts,nd(exp),kk,"C")
Q={}
for r in csv.DictReader((H/"IB_nbbo_perorder_oct26.csv").open()):
    if r["side"]=="C": Q[qk(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"])]=r.get("aggr","")
OI=defaultdict(dict); VOL=defaultdict(dict); CNT=defaultdict(dict); SP=defaultdict(dict)
for r in csv.DictReader((H/"DX_optcandle_perday_oct26.signed.csv").open()):
    if r["side"]!="C": continue
    k=(r["under"],nd(r["expiry"]),"%.2f"%float(r["strike"])); d=nd(r["date"])
    try:
        o=float(r.get("open_interest") or "")
        if o>0: OI[k][d]=o
    except Exception: pass
    try: VOL[k][d]=float(r["volume"])
    except Exception: pass
    try: CNT[k][d]=float(r["count"])
    except Exception: pass
    try: SP[k][d]=(float(r["bid_volume"]),float(r["ask_volume"]))
    except Exception: pass
cases={}
for r in csv.DictReader((H/"playground_cases.csv").open()):
    if r["scheduled"]!="yes" or (r["sym"],r["anchor"]) in BR: continue
    try: cases[(r["sym"],r["anchor"])]=(r["segment"],float(r["gap"]))
    except Exception: pass
def Phi(x): return 0.5*(1.0+math.erf(x/math.sqrt(2.0)))
def bs(S,K,T,iv,r=0.04):
    if iv<=0: return max(S-K,0.0)
    d1=(math.log(S/K)+(r+iv*iv/2)*T)/(iv*math.sqrt(T))
    return S*Phi(d1)-K*math.exp(-r*T)*Phi(d1-iv*math.sqrt(T))
def ivp(S,K,T,px):
    if bs(S,K,T,5.0)<px or bs(S,K,T,1e-4)>px: return None
    lo,hi=1e-4,5.0
    for _ in range(60):
        m=(lo+hi)/2
        if bs(S,K,T,m)<px: lo=m
        else: hi=m
    return (lo+hi)/2
def f(r,k):
    try: return float(r[k])
    except Exception: return None
risk=set(); passed=defaultdict(float); rej=defaultdict(list)
for r in csv.DictReader((H/"playground_orders.csv").open()):
    ck=(r["sym"],r["anchor"])
    if ck not in cases: continue
    if r.get("side")!="C" or r.get("leg_type")!="SINGLE": continue
    k=(r["sym"],nd(r["expiry"]),"%.2f"%float(r["strike"])); s=OI.get(k)
    if not s: continue
    ds=sorted(s); d=nd(r["date"])
    if d not in s: continue
    i=ds.index(d)
    if i+1>=len(ds) or ds[i+1]>=r["anchor"]: continue
    doi=s[ds[i+1]]-s[d]
    if oi_cell_ok(doi,VOL.get(k,{}).get(d),s[d]) is not True: continue
    pri=[s[ds[j]] for j in range(max(0,i-5),i)]
    if len(pri)<5: continue
    risk.add(ck)
    if max(pri)>40: continue
    lots=f(r,"lots") or 0; prem=f(r,"premium") or 0
    if prem<1000 or lots<2: continue
    S=f(r,"spot_at_trade"); px=f(r,"price"); K=float(r["strike"])
    T=max((f(r,"dte") or 30)/365.0,1/365.0)
    if not S or not px: continue
    iv=ivp(S,K,T,px)
    if not iv: continue
    dl=Phi((math.log(S/K)+(0.04+iv*iv/2)*T)/(iv*math.sqrt(T)))
    if not (0.25<=dl<=0.65): continue
    if Q.get(qk(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"]))!="LONG": continue
    v=VOL.get(k,{}).get(d) or 0; c=CNT.get(k,{}).get(d); sp=SP.get(k,{}).get(d)
    if doi>=lots:
        passed[ck]+=prem
    else:
        if abs(doi)<0.5 and v>lots: cat="STALE/FACILITATED  dOI==0, day traded > our lots"
        elif doi<-0.5:             cat="REAL CLOSING       dOI negative"
        else:                      cat="PARTIAL            0 < dOI < lots"
        rej[cat].append((ck,d,k[2],lots,v,c,doi,prem,sp))
print("  CLAUSE d, on orders that pass EVERY other clause\n")
print("    PASSED (fired): %d cases, %d with >= $1,000 total"
      %(len(passed),sum(1 for v in passed.values() if v>=1000)))
print()
for cat in sorted(rej):
    g=rej[cat]
    cs={x[0] for x in g}
    u=sum(1 for c in cs if cases[c][0]=="UP10")
    print("    %-52s %3d orders across %2d cases (%d UP10)"%(cat,len(g),len(cs),u))
print()
st=rej.get("STALE/FACILITATED  dOI==0, day traded > our lots",[])
print("  THE PROBABLE FACILITATIONS, every one:")
print("  %-6s %-11s %-8s %6s %7s %7s  %-14s %s"%("sym","date","strike","lots","dayvol","trades","bid/ask vol","case outcome"))
for ck,d,strike,lots,v,c,doi,prem,sp in sorted(st,key=lambda x:-x[3]):
    print("  %-6s %-11s %-8s %6.0f %7.0f %7s  %-14s %s %+.1f%%"
          %(ck[0],d,strike,lots,v,"%.0f"%c if c else "?",
            "%.0f/%.0f"%sp if sp else "no split",cases[ck][0],cases[ck][1]))
print()
# counterfactual: clause d ABSTAINS on stale cells -> those orders count
cf=dict(passed)
for ck,d,strike,lots,v,c,doi,prem,sp in st: cf[ck]=cf.get(ck,0.0)+prem
A={c for c,v in passed.items() if v>=1000}
B={c for c,v in cf.items() if v>=1000}
N=len(risk); K2=sum(1 for c in risk if cases[c][0]=="UP10")
def rep(nm,F):
    cnt=Counter(cases[c][0] for c in F); n=len(F); k=cnt["UP10"]
    p=sum(math.comb(K2,i)*math.comb(N-K2,n-i) for i in range(k,min(K2,n)+1))/math.comb(N,n) if n else 1
    print("  %-40s %2d fires  %d UP10 = %3.0f%%  lift %.2fx  DOWN10 %d  p=%.4f"
          %(nm,n,k,100*k/n if n else 0,(k/n)/(K2/N) if n else 0,cnt["DOWN10"],p))
print("  COUNTERFACTUAL - clause d ABSTAINS on dOI==0 cells instead of rejecting:")
rep("as frozen (clause d rejects)",A)
rep("clause d abstains on stale cells",B)
print()
print("  cases ADDED: %s"%", ".join("%s%+.0f"%(c[0],cases[c][1]) for c in sorted(B-A,key=lambda c:-cases[c][1])) or "none")
