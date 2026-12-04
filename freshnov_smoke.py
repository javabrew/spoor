"""BLIND SMOKE TEST. Fire COUNTS only - no outcome is read, FRESHNOV_sealed.json
is not opened. Purpose: confirm the clause set executes end to end and fires at
a sane rate before the one scoring run, so that run is not the first execution.
"""
import csv, collections, bisect, json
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

# spot AT THE TIME, from minute bars
bars=collections.defaultdict(list)
for r in csv.DictReader(open("FRESHNOV_eqbar_1min.csv")):
    c=f(r["close"])
    if c is not None: bars[r["sym"]].append((r["minute_utc"][:16],c))
for s in bars: bars[s].sort()
IDX={s:[x[0] for x in v] for s,v in bars.items()}
def spot_at(sym,ts):
    if sym not in IDX: return None
    j=bisect.bisect_right(IDX[sym], ts[:16])-1
    return bars[sym][j][1] if j>=0 else None

OI=collections.defaultdict(dict)
try:
    for r in csv.DictReader(open("FRESHNOV_oi.csv")):
        v=f(r.get("open_interest"))
        if v is not None: OI[r["contract"]][r["date"]]=v
except FileNotFoundError: pass
def dxc(sym,exp,side,strike):
    k=f(strike); ks=("%f"%k).rstrip("0").rstrip(".")
    return ".%s%s%s%s"%(sym,exp[2:],side,ks)
def oi_prior(c,d):
    ds=[x for x in OI.get(c,{}) if x<d]
    return OI[c][max(ds)] if ds else None
def oi_at(c,d):
    ds=[x for x in OI.get(c,{}) if x<=d]
    return OI[c][max(ds)] if ds else None

blind=json.loads(open("FRESHNOV_blind.json").read())
ANCH={c["sym"]:c["anchor"] for c in blind["cases"]}
lots=collections.defaultdict(float); qual=collections.defaultdict(set); cal=collections.defaultdict(set)
step=collections.Counter(); allcase=set()
for r in csv.DictReader(open("FRESHNOV_orders.csv")):
    k=(r["sym"],r["anchor"]); allcase.add(k); step["orders"]+=1
    con=(r["sym"],r["expiry"],r["strike"])
    if r["outright"]!="1": continue
    step["outright"]+=1
    if r["side"]!="C": continue
    step["call"]+=1
    S=spot_at(r["sym"], r["ts"]); K=f(r["strike"]); px=f(r["price"])
    if S is None or K is None or px is None or px<=0: continue
    step["has spot"]+=1
    if K<=S: continue
    step["OTM at trade"]+=1
    T=(__import__("datetime").date.fromisoformat(r["expiry"][:4]+"-"+r["expiry"][4:6]+"-"+r["expiry"][6:])
       - __import__("datetime").date.fromisoformat(r["date"])).days/365.0
    if T<=0: continue
    s=iv(S,K,T,px)
    if not s or s<=.01 or s>=7.9: continue
    dl=N((log(S/K)+0.5*s*s*T)/(s*sqrt(T)))
    if not (0.25<=dl<=0.50): continue
    step["delta 0.25-0.50"]+=1
    lots[(k,con,r["date"])]+=f(r["lots"],0); cal[k].add(r["date"]); qual[k].add(con)

print("  CLAUSE CASCADE (orders):")
for x in ("orders","outright","call","has spot","OTM at trade","delta 0.25-0.50"):
    print("     %-18s %7d"%(x,step[x]))
print("  cases with a clause-f order: %d of %d"%(len(qual),len(allcase)))
ser=collections.defaultdict(list)
for k in cal:
    days=sorted(cal[k])
    for con in qual[k]:
        ser[(k,con)]=[(d, lots.get((k,con,d),0.0)) for d in days]
print("  (case,contract) series: %d   sessions per series: %s"
      %(len(ser),dict(collections.Counter(len(v) for v in ser.values()))))
def has_run(k,con,D,G,E,L=3):
    s=ser[(k,con)]; c=dxc(*con[:1],con[1],"C",con[2])
    for i in range(1,len(s)-L+1):
        if not all(s[j][1]>0 and s[j+1][1]>=G*s[j][1] for j in range(i,i+L-1)): continue
        if s[i+L-1][1]<E: continue
        p=oi_prior(c,s[i][0])
        if p is None or p>D: continue
        a,b=oi_at(c,s[i][0]),oi_at(c,s[i+L-1][0])
        if a is None or b is None or b<=a: continue
        return True
    return False
print()
print("  FIRE COUNTS, BLIND (no outcome read):")
print("  %-20s %7s %7s"%("DEAD<= GROW>= END>=","cases","fire%"))
for D in (40,100,250):
    for G in (1.5,2.0):
        for E in (100,250,500):
            fr={k for (k,c) in ser if has_run(k,c,D,G,E)}
            print("  %-20s %7d %6.1f%%"%("%-5d %-6.1f %-6d"%(D,G,E),len(fr),100*len(fr)/len(allcase)))
