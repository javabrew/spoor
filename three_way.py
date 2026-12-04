"""mb34 vs the two forms of vol/OI, on the same labelled windows.

  voi_band   v1/scan2's definition: signal-session band volume / band OI.
             One number per window. Ranked 126/186 in the miner.
  voi_con    Barchart's: per contract-day, volume / PRIOR session OI,
             best print in the window, screened at OI>=100 and vol>=500.
  spike3     v1's other leg: mean band volume sessions 1-3 / sessions 4-20.
  mb34       share of trailing-20 call volume at moneyness >= the 1.12 edge.
"""
import csv, random
from collections import defaultdict
TOP_FRAC, MIN_VOL, SIG_N = 0.14, 1000, 3
random.seed(17)

rows=list(csv.DictReader(open("panel_mine.csv")))
win=defaultdict(list); con=defaultdict(list); sess=defaultdict(set)
for r in rows:
    try:
        v=float(r["volume"] or 0); mny=float(r["moneyness"]); dte=float(r["dte"])
        sb=float(r["sessions_before"]); oi=float(r["open_interest"] or 0)
    except (ValueError,TypeError): continue
    if v<=0 or dte<7 or not (1<=sb<=20): continue
    k=(r["group"],r["sym"],r["anchor"])
    win[k].append((mny,v,oi,sb)); con[(k,r["contract"])].append((r["date"],v,oi)); sess[k].add(sb)

tm=sorted(m for k,vs in win.items() if k[2]<"2026-01-01" for m,_,_,_ in vs)
edge=tm[int(len(tm)*0.60)]
F={}
for k,vs in win.items():
    tv=sum(v for _,v,_,_ in vs)
    if tv<MIN_VOL: continue
    sig=sum(v for _,v,_,sb in vs if sb<=SIG_N)
    bas=[v for _,v,_,sb in vs if sb>SIG_N]
    toi=sum(oi for _,_,oi,_ in vs)
    F[k]=dict(mb34=sum(v for m,v,_,_ in vs if m>=edge)/tv,
              voi_band=sig/toi if toi>0 else 0.0,
              spike3=(sig/SIG_N)/(sum(bas)/max(len(bas),1)) if bas and sum(bas)>0 else 0.0,
              voi_con=0.0)
for (k,c),ser in con.items():
    if k not in F: continue
    ser.sort(); best=0.0
    for i in range(1,len(ser)):
        _,v,_=ser[i]; poi=ser[i-1][2]
        if poi>=100 and v>=500: best=max(best,v/poi)
    F[k]["voi_con"]=max(F[k]["voi_con"],best)

P=[k for k in F if k[0]=="POS"]; K=[k for k in F if k[0]=="FAKE"]
both={k[1] for k in P}&{k[1] for k in K}
Pm=[k for k in P if k[1] in both]; Km=[k for k in K if k[1] in both]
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
    print(f"  {lbl:<34} catch {s:>5.0%}  LR {s/r if r else 0:>5.2f}  "
          f"CI [{bs[int(len(bs)*.025)]:.2f}, {bs[int(len(bs)*.975)]:.2f}]")
print(f"POS {len(P)}  FAKE {len(K)}   matched POS {len(Pm)} FAKE {len(Km)}\n")
for lbl,pp,ff in [("RAW",P,K),("LIQUIDITY CONTROLLED",Pm,Km)]:
    print(lbl)
    for n,l in [("mb34","mb34            (v3)"),("voi_band","voi band-agg    (v1)"),
                ("voi_con","voi per-contract (Barchart)"),("spike3","spike3          (v1)")]:
        lr(n,pp,ff,l)
    print()

print("="*66)
print("PAIRED BOOTSTRAP OF THE DIFFERENCE  (same resample both features)\n")
def diff(a,b,pos,fak,lbl):
    bs=[]
    for _ in range(4000):
        pp=[random.choice(pos) for _ in pos]; ff=[random.choice(fak) for _ in fak]
        d=[]
        for n in (a,b):
            f=[F[k][n] for k in ff]; p=[F[k][n] for k in pp]
            t=sorted(f)[int(len(f)*(1-TOP_FRAC))]
            s_=sum(1 for v in p if v>=t)/len(p); r_=sum(1 for v in f if v>=t)/len(f)
            d.append(s_/r_ if r_ else float('nan'))
        if d[0]==d[0] and d[1]==d[1]: bs.append(d[0]-d[1])
    bs.sort()
    lo,hi=bs[int(len(bs)*.025)],bs[int(len(bs)*.975)]
    pw=sum(1 for x in bs if x>0)/len(bs)
    v="DIFFERENT" if lo>0 or hi<0 else "not distinguishable"
    print(f"  {lbl:<30} dLR {sum(bs)/len(bs):>+6.2f}  CI [{lo:+.2f}, {hi:+.2f}]"
          f"  P(first>second) {pw:.2f}   {v}")
diff("voi_band","mb34",Pm,Km,"voi_band  -  mb34")
diff("voi_band","spike3",Pm,Km,"voi_band  -  spike3")
diff("mb34","spike3",Pm,Km,"mb34      -  spike3")
diff("mb34","voi_con",Pm,Km,"mb34      -  voi_con (Barchart)")

print("\nCORRELATION between the features (Spearman on matched windows)")
import statistics
def rank(xs):
    o=sorted(range(len(xs)),key=lambda i:xs[i]); r=[0]*len(xs)
    for i,j in enumerate(o): r[j]=i
    return r
ks=Pm+Km
for a,b in [("voi_band","mb34"),("voi_band","spike3"),("mb34","spike3"),("mb34","voi_con")]:
    ra,rb=rank([F[k][a] for k in ks]),rank([F[k][b] for k in ks])
    n=len(ks); m=(n-1)/2
    num=sum((x-m)*(y-m) for x,y in zip(ra,rb))
    den=(sum((x-m)**2 for x in ra)*sum((y-m)**2 for y in rb))**.5
    print(f"   {a:<10} vs {b:<10} rho {num/den:+.2f}")

print("\n" + "="*66)
print("v1 AS ACTUALLY IMPLEMENTED: hard gates spike3>=3.0 AND voi>=0.5")
print("(not a top-14% rank - the gates are a different rule from the feature)\n")
def rule(pred,pos,fak,lbl,nullsize=None):
    s=sum(1 for k in pos if pred(k))/len(pos); r=sum(1 for k in fak if pred(k))/len(fak)
    print(f"  {lbl:<38} catch {s:>5.0%}  FPR {r:>5.0%}  LR {s/r if r else float('nan'):>5.2f}")
    return s,r
rule(lambda k: F[k]["spike3"]>=3.0 and F[k]["voi_band"]>=0.5, Pm,Km,"v1 gates (spike3>=3.0 & voi>=0.5)")
rule(lambda k: F[k]["spike3"]>=3.0, Pm,Km,"  spike3>=3.0 alone")
rule(lambda k: F[k]["voi_band"]>=0.5, Pm,Km,"  voi>=0.5 alone")

print("\nTOP-14% RANK on each, and the two near-independent ones together")
tv={n:sorted(F[k][n] for k in Km)[int(len(Km)*(1-TOP_FRAC))] for n in ("mb34","voi_band")}
rule(lambda k: F[k]["voi_band"]>=tv["voi_band"],Pm,Km,"voi_band top 14%")
rule(lambda k: F[k]["mb34"]>=tv["mb34"],Pm,Km,"mb34 top 14%")
s,r=rule(lambda k: F[k]["voi_band"]>=tv["voi_band"] and F[k]["mb34"]>=tv["mb34"],
         Pm,Km,"BOTH top 14%  (rho=0.18, near-independent)")
obs=s/r if r else float('nan')
null=[]
for _ in range(3000):
    rf={k for k in Pm+Km if random.random()<r/ (sum(1 for k in Km if F[k]["mb34"]>=tv["mb34"])/len(Km))}
    pass
# proper null: mb34 top14% intersected with a RANDOM filter of the same size as voi's
kb=sum(1 for k in Km if F[k]["voi_band"]>=tv["voi_band"])/len(Km)
null=[]
for _ in range(3000):
    rf={k for k in Pm+Km if random.random()<kb}
    s_=sum(1 for k in Pm if F[k]["mb34"]>=tv["mb34"] and k in rf)/len(Pm)
    r_=sum(1 for k in Km if F[k]["mb34"]>=tv["mb34"] and k in rf)/len(Km)
    if r_: null.append(s_/r_)
null.sort()
print(f"\n  NULL: mb34 top14% x RANDOM filter of the same size")
print(f"    median LR {null[len(null)//2]:.2f}   p90 {null[int(len(null)*.9)]:.2f}")
print(f"    observed  {obs:.2f}    P(random >= observed) {sum(1 for x in null if x>=obs)/len(null):.3f}")
