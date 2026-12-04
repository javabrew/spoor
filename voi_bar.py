"""What v/prior-OI bar actually separates events from controls?

BLATANT_VOI=10 was chosen on 2026-10-26 by eyeballing the name list, not by
measurement - and it contradicts the 2026-10-25 hindsight pass, which found
blatant prints had a MEDIAN v/OI of 2.2 against 0.1 for noise.

For each (ratio, dollar) pair: does a window containing at least one qualifying
print separate POS from FAKE? Liquidity-controlled, bootstrapped.
"""
import csv, random, statistics as st
from collections import defaultdict
random.seed(17)
MIN_VOL, SIG_N = 1000, 3
rows=list(csv.DictReader(open("panel_mine.csv")))
con=defaultdict(dict); win=defaultdict(float)
for r in rows:
    try:
        v=float(r["volume"] or 0); oi=float(r["open_interest"] or 0)
        m=float(r["moneyness"]); dte=float(r["dte"]); sb=float(r["sessions_before"])
        c=float(r["close"] or 0)
    except (ValueError,TypeError): continue
    if dte<7 or not (1<=sb<=20): continue
    k=(r["group"],r["sym"],r["anchor"])
    con[(k,r["contract"])][r["date"]]=(v,oi,m,sb,c)
    if v>0: win[k]+=v
tmv=sorted(m for (k,c_),by in con.items() for (_v,_o,m,_s,_c) in by.values()
           if k[2]<"2026-01-01")
EDGE=tmv[int(len(tmv)*0.60)]
W={k for k,t in win.items() if t>=MIN_VOL}
best=defaultdict(lambda: (0.0,0.0))   # window -> (max ratio, max $ at that ratio)
hit=defaultdict(list)
for (k,c_),by in con.items():
    if k not in W: continue
    ds=sorted(by)
    for i in range(1,len(ds)):
        v,oi,m,sb,cl=by[ds[i]]
        if m<EDGE or sb>SIG_N or v<=0 or cl<=0: continue
        poi=by[ds[i-1]][1]
        if poi<1: continue
        hit[k].append((v/poi, v*cl*100))
P=[k for k in W if k[0]=="POS"]; K=[k for k in W if k[0]=="FAKE"]
both={k[1] for k in P}&{k[1] for k in K}
Pm=[k for k in P if k[1] in both]; Km=[k for k in K if k[1] in both]
print(f"matched POS {len(Pm)}  FAKE {len(Km)}   moneyness edge {EDGE:.3f}\n")
def run(mr,md):
    f=lambda k: any(r>=mr and d>=md for r,d in hit.get(k,[]))
    s=sum(1 for k in Pm if f(k))/len(Pm); r=sum(1 for k in Km if f(k))/len(Km)
    if r==0: return s,r,float('nan'),(0,0)
    bs=[]
    for _ in range(1500):
        pp=[random.choice(Pm) for _ in Pm]; ff=[random.choice(Km) for _ in Km]
        s_=sum(1 for k in pp if f(k))/len(pp); r_=sum(1 for k in ff if f(k))/len(ff)
        if r_: bs.append(s_/r_)
    bs.sort()
    return s,r,s/r,(bs[int(len(bs)*.025)],bs[int(len(bs)*.975)])
print(f"{'v/OI bar':>9}{'$ bar':>10}{'catch':>8}{'FPR':>7}{'LR':>7}   95% CI")
for md in (25_000,100_000,250_000):
    for mr in (1,2,3,5,10,20):
        s,r,lr,ci=run(mr,md)
        if r==0 or s==0: print(f"{mr:>9}{md:>10,}   too few"); continue
        mark="  <-" if ci[0]>1 else ""
        print(f"{mr:>9}{md:>10,}{s:>8.0%}{r:>7.0%}{lr:>7.2f}   [{ci[0]:.2f}, {ci[1]:.2f}]{mark}")
    print()

print("="*68)
print("PAIRED BOOTSTRAP: is $100k/5x actually better than $250k/10x?\n")
def pair(a,b,la,lb):
    fa=lambda k: any(r>=a[0] and d>=a[1] for r,d in hit.get(k,[]))
    fb=lambda k: any(r>=b[0] and d>=b[1] for r,d in hit.get(k,[]))
    dl=[];dc=[]
    for _ in range(4000):
        pp=[random.choice(Pm) for _ in Pm]; ff=[random.choice(Km) for _ in Km]
        o=[]
        for f in (fa,fb):
            s=sum(1 for k in pp if f(k))/len(pp); r=sum(1 for k in ff if f(k))/len(ff)
            o.append((s/r if r else float('nan'), s))
        if o[0][0]==o[0][0] and o[1][0]==o[1][0]:
            dl.append(o[0][0]-o[1][0]); dc.append(o[0][1]-o[1][1])
    dl.sort(); dc.sort()
    lo,hi=dl[100],dl[3899]
    clo,chi=dc[100],dc[3899]
    print(f"  {la} minus {lb}")
    print(f"     dLR    {st.mean(dl):>+6.2f}  CI [{lo:+.2f}, {hi:+.2f}]   "
          f"{'DIFFERENT' if lo>0 or hi<0 else 'not distinguishable'}")
    print(f"     dcatch {st.mean(dc):>+6.1%}  CI [{clo:+.1%}, {chi:+.1%}]   "
          f"{'DIFFERENT' if clo>0 or chi<0 else 'not distinguishable'}")
pair((5,100_000),(10,250_000),"$100k/5x","$250k/10x")
print()
pair((2,25_000),(10,250_000),"$25k/2x  ","$250k/10x")
