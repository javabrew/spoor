"""Can phase 2's discriminators be mechanised into features that beat mb34?

mb34 today: catch 30%, FPR 14%, LR 2.15 [1.54, 2.70] liquidity-controlled.
70% of events are missed. The question is what retains more of them.

New features, all taken from what actually worked by hand on 26 Oct:

  empty     share of band volume going into contracts whose PRIOR open
            interest was under 50 - "buying where nothing existed"
  maxvoi    largest single contract-day volume / prior OI
  bigdoll   largest single contract-day in dollars
  nexp      distinct expiries carrying real band volume   ) the "program"
  nstrike   distinct strikes carrying real band volume    ) signature -
  ndays     distinct sessions with real band volume       ) PENG was 3/5/8

Controls applied before anything is reported: liquidity match, 2,000-sample
bootstrap, and for any combination a null against a random filter of the same
selectivity.
"""
import csv, random, statistics as st
from collections import defaultdict
TOP, MIN_VOL, SIG_N = 0.14, 1000, 3
random.seed(17)
rows=list(csv.DictReader(open("panel_mine.csv")))
con=defaultdict(dict); win=defaultdict(list)
for r in rows:
    try:
        v=float(r["volume"] or 0); oi=float(r["open_interest"] or 0)
        m=float(r["moneyness"]); dte=float(r["dte"]); sb=float(r["sessions_before"])
        c=float(r["close"] or 0)
    except (ValueError,TypeError): continue
    if dte<7 or not (1<=sb<=20): continue
    k=(r["group"],r["sym"],r["anchor"])
    con[(k,r["contract"])][r["date"]]=(v,oi,m,sb,c,r["expiry"],r["strike"])
    if v>0: win[k].append((v,m,sb))
tm=sorted(m for k,vs in win.items() if k[2]<"2026-01-01" for _,m,_ in vs)
EDGE=tm[int(len(tm)*0.60)]
F={}
for k,vs in win.items():
    tv=sum(v for v,_,_ in vs)
    if tv<MIN_VOL: continue
    F[k]=dict(tv=tv, mb34=sum(v for v,m,_ in vs if m>=EDGE)/tv,
              bandvol=0.0, emptyvol=0.0, maxvoi=0.0, bigdoll=0.0,
              exps=set(), strikes=set(), days=set())
for (k,c_),by in con.items():
    if k not in F: continue
    ds=sorted(by)
    for i,d in enumerate(ds):
        v,oi,m,sb,cl,exp,strike = by[d]
        if m<EDGE or sb>SIG_N or v<=0: continue
        f=F[k]; f["bandvol"]+=v
        f["exps"].add(exp); f["strikes"].add(strike); f["days"].add(d)
        poi = by[ds[i-1]][1] if i>0 else oi
        if poi<50: f["emptyvol"]+=v
        if poi>=1 and v/poi>f["maxvoi"]: f["maxvoi"]=v/poi
        if cl>0 and v*cl*100>f["bigdoll"]: f["bigdoll"]=v*cl*100
for k,f in F.items():
    bv=f["bandvol"]
    f["empty"]= f["emptyvol"]/bv if bv>0 else 0.0
    f["nexp"]=float(len(f["exps"])); f["nstrike"]=float(len(f["strikes"]))
    f["ndays"]=float(len(f["days"]))
P=[k for k in F if k[0]=="POS"]; K=[k for k in F if k[0]=="FAKE"]
both={k[1] for k in P}&{k[1] for k in K}
Pm=[k for k in P if k[1] in both]; Km=[k for k in K if k[1] in both]
print(f"POS {len(P)} FAKE {len(K)}   matched {len(Pm)}/{len(Km)}   moneyness edge {EDGE:.3f}\n")
def lr(name,lbl):
    p=[F[k][name] for k in Pm]; f=[F[k][name] for k in Km]
    thr=sorted(f)[int(len(f)*(1-TOP))]
    s=sum(1 for v in p if v>=thr)/len(p); r=sum(1 for v in f if v>=thr)/len(f)
    bs=[]
    for _ in range(2000):
        pp=[random.choice(p) for _ in p]; ff=[random.choice(f) for _ in f]
        t=sorted(ff)[int(len(ff)*(1-TOP))]
        s_=sum(1 for v in pp if v>=t)/len(pp); r_=sum(1 for v in ff if v>=t)/len(ff)
        if r_: bs.append(s_/r_)
    bs.sort()
    lo,hi=bs[int(len(bs)*.025)],bs[int(len(bs)*.975)]
    mark="  <- beats 1" if lo>1 else ""
    print(f"  {lbl:<34} catch {s:>5.0%}  LR {s/r if r else 0:>5.2f}  CI [{lo:.2f}, {hi:.2f}]{mark}")
    return s/r if r else 0, p, f
print("LIQUIDITY CONTROLLED, top 14%\n")
base,_,_=lr("mb34","mb34  (incumbent)")
for n,l in (("empty","empty  - vol into prior-OI<50"),("maxvoi","maxvoi - biggest v/priorOI"),
            ("bigdoll","bigdoll- biggest $ print"),("nexp","nexp   - distinct expiries"),
            ("nstrike","nstrike- distinct strikes"),("ndays","ndays  - distinct sessions")):
    lr(n,l)

print("\n" + "="*72)
print("PAIRED BOOTSTRAP OF THE DIFFERENCE  (same resample both features)\n")
def diff(a,b,lbl):
    bs=[]
    for _ in range(4000):
        pp=[random.choice(Pm) for _ in Pm]; ff=[random.choice(Km) for _ in Km]
        out=[]
        for n in (a,b):
            f=[F[k][n] for k in ff]; p=[F[k][n] for k in pp]
            t=sorted(f)[int(len(f)*(1-TOP))]
            s_=sum(1 for v in p if v>=t)/len(p); r_=sum(1 for v in f if v>=t)/len(f)
            out.append(s_/r_ if r_ else float('nan'))
        if out[0]==out[0] and out[1]==out[1]: bs.append(out[0]-out[1])
    bs.sort(); lo,hi=bs[100],bs[3899]
    v="DISTINGUISHABLE" if lo>0 or hi<0 else "not distinguishable"
    print(f"  {lbl:<28} dLR {st.mean(bs):>+6.2f}  CI [{lo:+.2f}, {hi:+.2f}]  "
          f"P(first>second) {sum(1 for x in bs if x>0)/len(bs):.2f}   {v}")
diff("maxvoi","mb34","maxvoi - mb34")
diff("bigdoll","mb34","bigdoll - mb34")

def rank(xs):
    o=sorted(range(len(xs)),key=lambda i:xs[i]); r=[0]*len(xs)
    for i,j in enumerate(o): r[j]=i
    return r
ks=Pm+Km
print("\nSpearman correlation (matched windows)")
for a,b in (("maxvoi","mb34"),("maxvoi","bigdoll"),("bigdoll","mb34")):
    ra,rb=rank([F[k][a] for k in ks]),rank([F[k][b] for k in ks])
    n=len(ks); m=(n-1)/2
    num=sum((x-m)*(y-m) for x,y in zip(ra,rb))
    den=(sum((x-m)**2 for x in ra)*sum((y-m)**2 for y in rb))**.5
    print(f"   {a:<9} vs {b:<9} rho {num/den:+.2f}")

print("\nCOMBINATION: maxvoi AND mb34, vs the null for an intersection that size")
tv=sorted(F[k]["maxvoi"] for k in Km)[int(len(Km)*(1-TOP))]
tm_=sorted(F[k]["mb34"] for k in Km)[int(len(Km)*(1-TOP))]
sel=lambda k: F[k]["maxvoi"]>=tv and F[k]["mb34"]>=tm_
s=sum(1 for k in Pm if sel(k))/len(Pm); r=sum(1 for k in Km if sel(k))/len(Km)
obs=s/r if r else 0
print(f"   BOTH top 14%     catch {s:>5.0%}  FPR {r:>5.0%}  LR {obs:>5.2f}")
kb=sum(1 for k in Km if F[k]["maxvoi"]>=tv)/len(Km)
null=[]
for _ in range(3000):
    rf={k for k in Pm+Km if random.random()<kb}
    s_=sum(1 for k in Pm if F[k]["mb34"]>=tm_ and k in rf)/len(Pm)
    r_=sum(1 for k in Km if F[k]["mb34"]>=tm_ and k in rf)/len(Km)
    if r_: null.append(s_/r_)
null.sort()
print(f"   null median {null[len(null)//2]:.2f}  p90 {null[int(len(null)*.9)]:.2f}   "
      f"P(null >= obs) = {sum(1 for x in null if x>=obs)/len(null):.3f}")
print("\nUNION: either fires (keeps more positives, costs FPR)")
s=sum(1 for k in Pm if F[k]["maxvoi"]>=tv or F[k]["mb34"]>=tm_)/len(Pm)
r=sum(1 for k in Km if F[k]["maxvoi"]>=tv or F[k]["mb34"]>=tm_)/len(Km)
print(f"   EITHER           catch {s:>5.0%}  FPR {r:>5.0%}  LR {s/r if r else 0:>5.2f}")
