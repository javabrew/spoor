"""Does OPEN INTEREST RISING separate events from controls?

Volume alone counts both sides and includes same-day churn. A position that is
actually built shows up as open interest the next session. This tests two forms:

  stick   total dOI in the band over the signal sessions / total band volume
  built   total dOI in the band, in contracts (absolute size, not a ratio)

OI is published next morning, so acting on it means entering one session later.
That is a real cost but not look-ahead.

All numbers liquidity-controlled (names appearing as both POS and FAKE),
bootstrapped, and null-tested against a random filter of the same selectivity.
"""
import csv, random, statistics as st
from collections import defaultdict
TOP_FRAC, MIN_VOL, SIG_N = 0.14, 1000, 3
random.seed(17)
rows=list(csv.DictReader(open("panel_mine.csv")))
con=defaultdict(dict); win=defaultdict(list)
for r in rows:
    try:
        v=float(r["volume"] or 0); oi=float(r["open_interest"] or 0)
        mny=float(r["moneyness"]); dte=float(r["dte"]); sb=float(r["sessions_before"])
    except (ValueError,TypeError): continue
    if dte<7 or not (1<=sb<=20): continue
    k=(r["group"],r["sym"],r["anchor"])
    con[(k,r["contract"])][r["date"]]=(v,oi,mny,sb)
    if v>0: win[k].append((v,mny,sb))
F={}
for k,vs in win.items():
    tv=sum(v for v,_,_ in vs)
    if tv<MIN_VOL: continue
    F[k]=dict(tv=tv)
tm=sorted(m for k,vs in win.items() if k[2]<"2026-01-01" for _,m,_ in vs)
edge=tm[int(len(tm)*0.60)]
for k in F: F[k].update(band_vol=0.0, dOI=0.0, mb34=0.0)
for (k,c),by in con.items():
    if k not in F: continue
    ds=sorted(by)
    for i,d in enumerate(ds):
        v,oi,mny,sb = by[d]
        if mny>=edge and sb<=SIG_N:
            F[k]["band_vol"]+=v
            if i>0: F[k]["dOI"]+= (oi - by[ds[i-1]][1])
for k,vs in win.items():
    if k in F: F[k]["mb34"]=sum(v for v,m,_ in vs if m>=edge)/F[k]["tv"]
for k in F:
    bv=F[k]["band_vol"]
    F[k]["stick"]= F[k]["dOI"]/bv if bv>0 else 0.0
    F[k]["built"]= F[k]["dOI"]
P=[k for k in F if k[0]=="POS"]; K=[k for k in F if k[0]=="FAKE"]
both={k[1] for k in P}&{k[1] for k in K}
Pm=[k for k in P if k[1] in both]; Km=[k for k in K if k[1] in both]
print(f"POS {len(P)}  FAKE {len(K)}   matched: {len(Pm)}/{len(Km)}   moneyness edge {edge:.3f}\n")
def lr(name,pos,fak,lbl):
    p=[F[k][name] for k in pos]; f=[F[k][name] for k in fak]
    thr=sorted(f)[int(len(f)*(1-TOP_FRAC))]
    s=sum(1 for v in p if v>=thr)/len(p); r=sum(1 for v in f if v>=thr)/len(f)
    bs=[]
    for _ in range(2000):
        pp=[random.choice(p) for _ in p]; ff=[random.choice(f) for _ in f]
        t=sorted(ff)[int(len(ff)*(1-TOP_FRAC))]
        s_=sum(1 for v in pp if v>=t)/len(pp); r_=sum(1 for v in ff if v>=t)/len(ff)
        if r_: bs.append(s_/r_)
    bs.sort()
    print(f"  {lbl:<30} catch {s:>5.0%}  LR {s/r if r else 0:>5.2f}  "
          f"CI [{bs[int(len(bs)*.025)]:.2f}, {bs[int(len(bs)*.975)]:.2f}]")
    return s/r if r else 0
print("LIQUIDITY CONTROLLED, top 14%")
for n,l in (("mb34","mb34 (reference)"),("stick","OI stick rate"),("built","OI built (contracts)")):
    lr(n,Pm,Km,l)
print("\nmb34 AND OI-built together, vs the null for an intersection that size")
tb=sorted(F[k]["mb34"] for k in Km)[int(len(Km)*.86)]
to=sorted(F[k]["built"] for k in Km)[int(len(Km)*.86)]
sel=lambda k: F[k]["mb34"]>=tb and F[k]["built"]>=to
s=sum(1 for k in Pm if sel(k))/len(Pm); r=sum(1 for k in Km if sel(k))/len(Km)
obs=s/r if r else 0
print(f"  BOTH top 14%                   catch {s:>5.0%}  FPR {r:>5.0%}  LR {obs:>5.2f}")
kb=sum(1 for k in Km if F[k]["built"]>=to)/len(Km)
null=[]
for _ in range(3000):
    rf={k for k in Pm+Km if random.random()<kb}
    s_=sum(1 for k in Pm if F[k]["mb34"]>=tb and k in rf)/len(Pm)
    r_=sum(1 for k in Km if F[k]["mb34"]>=tb and k in rf)/len(Km)
    if r_: null.append(s_/r_)
null.sort()
print(f"  null (mb34 x random same size) median {null[len(null)//2]:.2f}  p90 {null[int(len(null)*.9)]:.2f}")
print(f"  P(null >= observed) = {sum(1 for x in null if x>=obs)/len(null):.3f}")
