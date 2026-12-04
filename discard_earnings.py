"""Does discarding earnings-adjacent candidates improve the filter?

In scan2 x_earnings is a FLAG, not a filter. The case for making it a filter:
a name lights up before earnings because the whole market is positioning, not
because anyone knows anything. If that is right, earnings-adjacency should be
commoner among the CONTROLS that fire than among the events.

Earnings date = an 8-K carrying item 2.02 (results of operations), from
filings.json. Earnings dates are scheduled weeks ahead, so knowing one falls
inside the horizon is information a live scan would also have.
"""
import csv, json, random
from collections import defaultdict
from datetime import date

TOP_FRAC, MIN_VOL, SIG_N, HORIZON = 0.14, 1000, 3, 30
random.seed(17)
iso=lambda s: date(*map(int,s.split("-")))

fil=json.loads(open("data/filings.json").read())
earn=defaultdict(list)
for sym,rows in fil.items():
    for f in rows:
        if len(f)>=3 and f[0].startswith("8-K") and "2.02" in (f[1] or ""):
            earn[sym].append(f[2])
        elif len(f)>=3 and f[0]=="8-K" and "2.02" in (f[1] or ""):
            earn[sym].append(f[2])
print(f"names with a dated 2.02 filing: {len(earn)}")

rows=list(csv.DictReader(open("panel_mine.csv")))
win=defaultdict(list)
for r in rows:
    try:
        v=float(r["volume"] or 0); dte=float(r["dte"]); sb=float(r["sessions_before"])
        oi=float(r["open_interest"] or 0)
    except (ValueError,TypeError): continue
    if v<=0 or dte<7 or not (1<=sb<=20): continue
    win[(r["group"],r["sym"],r["anchor"])].append((v,oi,sb))

F={}; near={}
for k,vs in win.items():
    tv=sum(v for v,_,_ in vs)
    if tv<MIN_VOL: continue
    toi=sum(oi for _,oi,_ in vs); sig=sum(v for v,_,sb in vs if sb<=SIG_N)
    F[k]=sig/toi if toi>0 else 0.0
    a=iso(k[2])
    near[k]=any(0<=(iso(d)-a).days<=HORIZON for d in earn.get(k[1],()))
print(f"windows: {len(F)}   earnings within {HORIZON}d after anchor: "
      f"{sum(near.values())} ({sum(near.values())/len(F):.0%})")

def run(keep,lbl):
    P=[k for k in F if k[0]=="POS" and keep(k)]; K=[k for k in F if k[0]=="FAKE" and keep(k)]
    both={k[1] for k in P}&{k[1] for k in K}
    P=[k for k in P if k[1] in both]; K=[k for k in K if k[1] in both]
    if len(P)<20 or len(K)<40: print(f"  {lbl:<34} too few ({len(P)}/{len(K)})"); return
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
    print(f"  {lbl:<34} POS {len(P):>3} FAKE {len(K):>3}  catch {s:>5.0%}  "
          f"LR {s/r if r else 0:>5.2f}  CI [{bs[int(len(bs)*.025)]:.2f}, {bs[int(len(bs)*.975)]:.2f}]")

print("\nis earnings-adjacency commoner among EVENTS or CONTROLS?")
for g in ("POS","FAKE"):
    ks=[k for k in F if k[0]==g]
    print(f"   {g:<5} {sum(1 for k in ks if near[k])/len(ks):>5.0%} earnings-adjacent")
print()
run(lambda k: True,               "keep everything")
run(lambda k: not near[k],        "DISCARD earnings-adjacent")
run(lambda k: near[k],            "keep ONLY earnings-adjacent")
