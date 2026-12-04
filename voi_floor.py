"""What volume floor does voi need to be estimable?

voi = signal-session band volume / band open interest. A ratio of two small
counts is unstable; scan2 currently admits a name at 100 contracts over 20
sessions. This sweeps the floor on the labelled panel, liquidity-controlled,
and bootstraps the CI at each step.
"""
import csv, random
from collections import defaultdict
TOP_FRAC, SIG_N = 0.14, 3
random.seed(17)
rows=list(csv.DictReader(open("panel_mine.csv")))
win=defaultdict(list)
for r in rows:
    try:
        v=float(r["volume"] or 0); dte=float(r["dte"]); sb=float(r["sessions_before"])
        oi=float(r["open_interest"] or 0); mny=float(r["moneyness"])
    except (ValueError,TypeError): continue
    if v<=0 or dte<7 or not (1<=sb<=20): continue
    win[(r["group"],r["sym"],r["anchor"])].append((v,oi,sb,mny))

def build(floor):
    F={}
    for k,vs in win.items():
        tv=sum(v for v,_,_,_ in vs)
        if tv<floor: continue
        toi=sum(oi for _,oi,_,_ in vs)
        sig=sum(v for v,_,sb,_ in vs if sb<=SIG_N)
        F[k]=sig/toi if toi>0 else 0.0
    return F

print(f"{'floor':>7}{'POS':>6}{'FAKE':>6}{'catch':>8}{'FPR':>7}{'LR':>7}   95% CI")
for floor in (100,300,1000,2000,5000):
    F=build(floor)
    P=[k for k in F if k[0]=="POS"]; K=[k for k in F if k[0]=="FAKE"]
    both={k[1] for k in P}&{k[1] for k in K}
    P=[k for k in P if k[1] in both]; K=[k for k in K if k[1] in both]
    if len(P)<20 or len(K)<40:
        print(f"{floor:>7}{len(P):>6}{len(K):>6}   too few"); continue
    p=[F[k] for k in P]; f=[F[k] for k in K]
    thr=sorted(f)[int(len(f)*(1-TOP_FRAC))]
    s=sum(1 for v in p if v>=thr)/len(p); r=sum(1 for v in f if v>=thr)/len(f)
    bs=[]
    for _ in range(2000):
        pp=[random.choice(p) for _ in p]; ff=[random.choice(f) for _ in f]
        t=sorted(ff)[int(len(ff)*(1-TOP_FRAC))]
        s_=sum(1 for v in pp if v>=t)/len(pp); r_=sum(1 for v in ff if v>=t)/len(ff)
        if r_: bs.append(s_/r_)
    bs.sort()
    print(f"{floor:>7}{len(P):>6}{len(K):>6}{s:>8.0%}{r:>7.0%}{s/r if r else 0:>7.2f}"
          f"   [{bs[int(len(bs)*.025)]:.2f}, {bs[int(len(bs)*.975)]:.2f}]")
