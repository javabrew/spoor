"""BLATANT on the TIME-AND-SALES playground, with OI REJOINED from the uniform pull.

The user: "NO DAILY CASES" / "SalesN Times playground" - i.e. not the 6,255
name-day daily scanner, the ORDER-LEVEL tape.

THE UNLOCK. playground_orders.csv's own `oi_prior` column is SELECTED ON THE
OUTCOME - present for a median 95.4% of orders in UP10 cases and 0.0% elsewhere
([[oi-coverage-selected-on-outcome]]), which voided every dormancy number taken
from it. DX_optcandle_perday_oct26.signed.csv is a UNIFORM re-pull of the same
October window and covers 74% of the playground's contract-days with BALANCED
coverage: UP10 median 87.8%, non-UP10 94.1%. So the clause becomes computable by
IGNORING the stored column and joining OI from the clean file.

PRIOR OI is the last session STRICTLY BEFORE the trade date
([[oi-lag-and-missing-data]]).

STILL THE FITTING POOL. SCHED_TEST156 and PLAY80/148 are where the spec was
built, so a positive here is a SCREEN - "worth spending FRESHNOV on" - and never
evidence. Read nothing else into it.
"""
import csv, collections, random
from math import log, sqrt, erf

def N(x): return 0.5*(1+erf(x/sqrt(2)))
def bs(S,K,T,s):
    d1=(log(S/K)+0.5*s*s*T)/(s*sqrt(T)); return S*N(d1)-K*N(d1-s*sqrt(T))
def iv(S,K,T,px):
    lo,hi=1e-4,8.0
    if px<=max(S-K,0)+1e-9 or px>=S: return None
    for _ in range(70):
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

# ---- clean OI, per contract, as an ordered date->OI map ---------------------
OI=collections.defaultdict(dict); VOL=collections.defaultdict(dict)
for r in csv.DictReader(open('DX_optcandle_perday_oct26.signed.csv')):
    c=r.get('contract') or ''
    v=f(r.get('open_interest'))
    if v is not None: OI[c][r.get('date','')]=v
    vv=f(r.get('volume'))
    if vv is not None: VOL[c][r.get('date','')]=vv
def prior_oi(c,d):
    ds=[x for x in OI.get(c,{}) if x < d]
    return OI[c][max(ds)] if ds else None

BREACH={'AXGN','KNSA'}
cases=collections.defaultdict(list); gap={}
tot=0
for r in csv.DictReader(open('playground_orders.csv')):
    if r['scheduled']!='yes' or r['sym'] in BREACH: continue
    if str(r['is_anchor']).lower() in ('true','1'): continue
    g=f(r['gap'])
    if g is None: continue
    k=(r['sym'],r['anchor']); gap[k]=g; tot+=1
    if r['side']!='C': continue
    if r['leg_type']!='SINGLE' or int(f(r['n_contracts_at_instant'],1))!=1: continue
    S,K,T,px=f(r['spot_at_trade']),f(r['strike']),f(r['dte']),f(r['price'])
    if None in (S,K,T,px) or min(S,K,T,px)<=0: continue
    if K<=S: continue
    Ty=T/365.0; s=iv(S,K,Ty,px)
    if not s or s<=.01 or s>=7.9: continue
    dl=N((log(S/K)+0.5*s*s*Ty)/(s*sqrt(Ty)))
    if not (0.25<=dl<=0.50): continue
    r['_con']=con(r['sym'],r['expiry'],r['side'],r['strike'])
    cases[k].append(r)
allk=sorted(gap); lab={k:gap[k]>=10 for k in allk}
base=sum(lab.values())/len(allk)
print("  %d scheduled cases, %d UP10 (base %.1f%%)   %d orders pass f+outright+OTM"
      %(len(allk),sum(lab.values()),100*base,sum(len(v) for v in cases.values())))

# ---- contract-day cells, with CLEAN prior OI -------------------------------
cell=collections.defaultdict(float)
for k,rs in cases.items():
    for r in rs: cell[(k,r['_con'],r['date'])]+=f(r['premium'],0)
MIN=2500
cells=[(k,c,d,v) for (k,c,d),v in cell.items() if v>=MIN]
res=[]
for k,c,d,v in cells:
    p=prior_oi(c,d)
    dv=VOL.get(c,{}).get(d)
    res.append((k,c,d,v,p,dv))
cov=sum(1 for x in res if x[4] is not None)
print("  contract-days >= $%d: %d cells, %d cases   CLEAN prior OI on %d (%.0f%%)"
      %(MIN,len(res),len({x[0] for x in res}),cov,100*cov/max(len(res),1)))

NDRAW=4000; rnd=random.Random(80808)
def show(name, keep):
    fire={x[0] for x in res if keep(x)}
    if not fire: print("  %-34s NO FIRES"%name); return
    hit=sum(lab[k] for k in fire); p=hit/len(fire)
    L=list(lab.values()); d=[]
    for _ in range(NDRAW):
        rnd.shuffle(L); d.append(sum(L[:len(fire)])/len(fire))
    d.sort(); pv=sum(1 for x in d if x>=p)/NDRAW
    print("  %-34s fires %3d (%4.1f%%)  UP10 %2d = %5.1f%%  base %4.1f%%  lift %4.2fx"
          "  perm p95 %5.1f%%  p=%.3f"
          %(name,len(fire),100*len(fire)/len(allk),hit,100*p,100*base,p/base,
            100*d[int(.95*NDRAW)],pv))
print()
show("$2,500 cell only (no visibility)", lambda x: True)
show("+ prior OI known",                 lambda x: x[4] is not None)
show("+ DORMANT (prior OI <= 40)",       lambda x: x[4] is not None and x[4]<=40)
show("+ BLATANT (vol >= 2x prior OI)",   lambda x: x[4] is not None and x[5] is not None and (x[4]==0 or x[5]>=2*x[4]))
show("+ DORMANT and BLATANT",            lambda x: x[4] is not None and x[5] is not None and x[4]<=40 and (x[4]==0 or x[5]>=2*x[4]))
