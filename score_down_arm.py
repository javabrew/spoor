"""SCORE THE DOWN ARM v1, exactly as frozen in FROZEN_down_arm.md.

That file was written to disk BEFORE this script ran. Nothing here may change
the clause set; a change requires a dated amendment to that file.

IN-SAMPLE by construction - the October labels have been visible all day. This
tests whether the arm is PLAUSIBLE, not whether it works.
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
MAXOI, DLO, DHI = 40.0, 0.25, 0.65
MINPREM, MINLOTS, MINTOTAL = 1000.0, 2, 1000.0

def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
def qk(sym,d,ts,exp,k,sd):
    try: kk="%.2f"%float(k)
    except Exception: kk=k
    return (sym,nd(d),ts,nd(exp),kk,sd)
Q={}
for r in csv.DictReader((H/"IB_nbbo_perorder_oct26.csv").open()):
    Q[qk(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])]=r.get("aggr","")
OI=defaultdict(dict); VOL=defaultdict(dict)
for r in csv.DictReader((H/"DX_optcandle_perday_oct26.signed.csv").open()):
    k=(r["under"],nd(r["expiry"]),"%.2f"%float(r["strike"]),r["side"]); d=nd(r["date"])
    try:
        o=float(r.get("open_interest") or "")
        if o>0: OI[k][d]=o
    except Exception: pass
    try: VOL[k][d]=float(r["volume"])
    except Exception: pass
cases={}
for r in csv.DictReader((H/"playground_cases.csv").open()):
    if r["scheduled"]!="yes" or (r["sym"],r["anchor"]) in BR: continue
    try: cases[(r["sym"],r["anchor"])]=(r["segment"],float(r["gap"]))
    except Exception: pass
def Phi(x): return 0.5*(1.0+math.erf(x/math.sqrt(2.0)))
def bsput(S,K,T,iv,r=0.04):
    if iv<=0: return max(K*math.exp(-r*T)-S,0.0)
    d1=(math.log(S/K)+(r+iv*iv/2)*T)/(iv*math.sqrt(T)); d2=d1-iv*math.sqrt(T)
    return K*math.exp(-r*T)*Phi(-d2)-S*Phi(-d1)
def ivput(S,K,T,px):
    if bsput(S,K,T,5.0)<px or bsput(S,K,T,1e-4)>px: return None
    lo,hi=1e-4,5.0
    for _ in range(60):
        m=(lo+hi)/2
        if bsput(S,K,T,m)<px: lo=m
        else: hi=m
    return (lo+hi)/2
def f(r,k):
    try: return float(r[k])
    except Exception: return None

rows=list(csv.DictReader((H/"playground_orders.csv").open()))
# D-g needs the case's SHORT CALL orders: strike + expiry
shortcalls=defaultdict(list)
for r in rows:
    ck=(r["sym"],r["anchor"])
    if ck not in cases or r.get("side")!="C" or r.get("leg_type")!="SINGLE": continue
    if (f(r,"premium") or 0)<MINPREM or (f(r,"lots") or 0)<MINLOTS: continue
    if Q.get(qk(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],"C"))=="SHORT":
        shortcalls[ck].append((nd(r["expiry"]),float(r["strike"])))

risk=set(); tot=defaultdict(float); det=defaultdict(list); drop=Counter()
for r in rows:
    ck=(r["sym"],r["anchor"])
    if ck not in cases: continue
    if r.get("side")!="P" or r.get("leg_type")!="SINGLE": continue      # D-a
    k=(r["sym"],nd(r["expiry"]),"%.2f"%float(r["strike"]),"P"); s=OI.get(k)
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
    lots=f(r,"lots") or 0; prem=f(r,"premium") or 0
    if prem<MINPREM: drop["D-b1 premium"]+=1; continue
    if lots<MINLOTS: drop["D-b2 lots"]+=1; continue
    if doi<lots: drop["D-d opened"]+=1; continue
    if max(pri)>MAXOI or s[d]>MAXOI: drop["D-e dormant"]+=1; continue
    if Q.get(qk(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],"P"))!="LONG":
        drop["D-c bought"]+=1; continue
    S=f(r,"spot_at_trade"); px=f(r,"price"); K=float(r["strike"])
    T=max((f(r,"dte") or 30)/365.0,1/365.0)
    if not S or not px: drop["no spot/price"]+=1; continue
    iv=ivput(S,K,T,px)
    if not iv: drop["IV unsolvable"]+=1; continue
    d1=(math.log(S/K)+(0.04+iv*iv/2)*T)/(iv*math.sqrt(T))
    dl=Phi(-d1)                                                        # |put delta|
    if not (DLO<=dl<=DHI): drop["D-f delta band"]+=1; continue
    tot[ck]+=prem; det[ck].append((d,K,lots,prem,dl,nd(r["expiry"])))
fired={c for c,v in tot.items() if v>=MINTOTAL}
# D-g: drop cases with a qualifying short call at a HIGHER strike, same expiry
collar=set()
for c in list(fired):
    for (d,K,lots,prem,dl,exp) in det[c]:
        for (sce,sck) in shortcalls.get(c,[]):
            if sce==exp and sck>K: collar.add(c); break
        if c in collar: break
fired2=fired-collar
N=len(risk); KD=sum(1 for c in risk if cases[c][0]=="DOWN10")
print("  DOWN ARM v1, as frozen. PUT risk set %d cases, %d DOWN10 = %.1f%% base\n"%(N,KD,100*KD/N))
print("  where put orders die (after the OI gate and 5 sessions of history):")
for k2,v in drop.most_common(): print("    %-18s %5d"%(k2,v))
print()
BANDS=["UP10","UP_SOME","FLAT","DN_SOME","DOWN10"]
def rep(nm,F):
    c=Counter(cases[x][0] for x in F); n=len(F); k=c["DOWN10"]
    p=sum(math.comb(KD,i)*math.comb(N-KD,n-i) for i in range(k,min(KD,n)+1))/math.comb(N,n) if n else 1.0
    print("  %-34s %2d fires | UP10 %d UP_S %d FLAT %d DN_S %d DOWN10 %d | prec %3.0f%% lift %4s p=%.4f"
          %(nm,n,c["UP10"],c["UP_SOME"],c["FLAT"],c["DN_SOME"],k,
            100*k/n if n else 0,"%.2fx"%((k/n)/(KD/N)) if n else "-",p))
rep("D-a..D-f (before the collar test)",fired)
rep("plus D-g NO COLLAR",fired2)
print()
print("  collar exclusions: %s"%(", ".join("%s%+.0f"%(c[0],cases[c][1]) for c in sorted(collar)) or "none"))
print()
print("  THE FIRES:")
for c in sorted(fired2,key=lambda x:cases[x][1]):
    print("    %-5s %s %-8s %+6.1f%%  $%-8.0f  %d order%s  delta %s"
          %(c[0],c[1],cases[c][0],cases[c][1],tot[c],len(det[c]),
            "s" if len(det[c])>1 else "",
            "/".join("%.2f"%x[4] for x in det[c][:4])))
print()
rk=sorted(risk); fs={"a":fired,"b":fired2}
def best(ls):
    b=0.0
    for v in fs.values():
        if len(v)<4: continue
        b=max(b,sum(1 for c in v if c in ls)/len(v))
    return b
real={c for c in rk if cases[c][0]=="DOWN10"}
rb=best(real); random.seed(41)
dr=sorted(best(set(random.sample(rk,KD))) for _ in range(2000))
print("  CEILING TEST, 2 declared variants, 2,000 shuffles:")
print("    observed %.0f%%   shuffled median %.0f%% p95 %.0f%% max %.0f%%   P(>=obs) = %.4f"
      %(100*rb,100*dr[len(dr)//2],100*dr[int(.95*len(dr))],100*max(dr),
        sum(1 for x in dr if x>=rb-1e-12)/2000.0))
