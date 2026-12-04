"""Barchart's selection rule vs ours, on the same labelled windows.

Barchart UOA screens optionable contracts at OI >= 100 and Volume >= 500 and
ranks by Vol/OI. That is a per-CONTRACT-DAY rule. mb34 is a per-WINDOW volume
share. To compare them we score each window by the best Barchart-style print
inside it, then run the identical LR test against the same fake pool.

Open interest is published a day late, so vol/OI is taken against the PRIOR
session's OI for that contract - using same-day OI understates every print.
"""
import csv, random
from collections import defaultdict

TOP_FRAC, MIN_VOL = 0.14, 1000
BC_OI, BC_VOL = 100, 500
random.seed(17)

rows = list(csv.DictReader(open("panel_mine.csv")))
win = defaultdict(list); meta = {}
series = defaultdict(list)            # (window, contract) -> (date, vol, oi)
for r in rows:
    try:
        v=float(r["volume"] or 0); mny=float(r["moneyness"]); dte=float(r["dte"])
        sb=float(r["sessions_before"]); oi=float(r["open_interest"] or 0)
    except (ValueError, TypeError): continue
    if v<=0 or dte<7 or not (1<=sb<=20): continue
    k=(r["group"],r["sym"],r["anchor"])
    win[k].append((mny,v)); meta[k]=r.get("items","")
    series[(k,r["contract"])].append((r["date"],v,oi))

tm=sorted(m for k,vs in win.items() if k[2]<"2026-01-01" for m,_ in vs)
edge=tm[int(len(tm)*0.60)]

mb34={}; barc={}
for k,vs in win.items():
    tv=sum(v for _,v in vs)
    if tv<MIN_VOL: continue
    mb34[k]=sum(v for m,v in vs if m>=edge)/tv
for (k,con),ser in series.items():
    if k not in mb34: continue
    ser.sort()
    best=0.0
    for i in range(1,len(ser)):
        _,v,_=ser[i]; poi=ser[i-1][2]          # PRIOR session OI
        if poi>=BC_OI and v>=BC_VOL:
            best=max(best,v/poi)
    if best>barc.get(k,0.0): barc[k]=best
for k in mb34:
    barc.setdefault(k,0.0)

def lr(score,pos,fak,lbl):
    p=[score[k] for k in pos]; f=[score[k] for k in fak]
    if len(p)<15 or len(f)<30: print(f"  {lbl:<32} too few"); return
    thr=sorted(f)[int(len(f)*(1-TOP_FRAC))]
    sens=sum(1 for v in p if v>=thr)/len(p); fpr=sum(1 for v in f if v>=thr)/len(f)
    L=sens/fpr if fpr else float("nan")
    bs=[]
    for _ in range(2000):
        pp=[random.choice(p) for _ in p]; ff=[random.choice(f) for _ in f]
        t=sorted(ff)[int(len(ff)*(1-TOP_FRAC))]
        s_=sum(1 for v in pp if v>=t)/len(pp); r_=sum(1 for v in ff if v>=t)/len(ff)
        if r_: bs.append(s_/r_)
    bs.sort(); lo,hi=bs[int(len(bs)*.025)],bs[int(len(bs)*.975)]
    print(f"  {lbl:<32} catch {sens:>5.0%}  FPR {fpr:>5.0%}  LR {L:>5.2f}  CI [{lo:.2f}, {hi:.2f}]")

P=[k for k in mb34 if k[0]=="POS"]; F=[k for k in mb34 if k[0]=="FAKE"]
pn={k[1] for k in P}; fn={k[1] for k in F}; both=pn&fn
Pm=[k for k in P if k[1] in both]; Fm=[k for k in F if k[1] in both]
print(f"POS {len(P)}  FAKE {len(F)}   matched: POS {len(Pm)} FAKE {len(Fm)}\n")
print("RAW")
lr(mb34,P,F,"mb34  (ours)"); lr(barc,P,F,"Vol/OI (Barchart's rule)")
print("\nLIQUIDITY CONTROL")
lr(mb34,Pm,Fm,"mb34  (ours)"); lr(barc,Pm,Fm,"Vol/OI (Barchart's rule)")

# agreement
tm_=sorted(barc[k] for k in Fm)[int(len(Fm)*(1-TOP_FRAC))]
tb_=sorted(mb34[k] for k in Fm)[int(len(Fm)*(1-TOP_FRAC))]
A={k for k in Pm if mb34[k]>=tb_}; B={k for k in Pm if barc[k]>=tm_}
print(f"\nAGREEMENT on the {len(Pm)} matched event windows")
print(f"  mb34 fires        {len(A):>3}")
print(f"  Vol/OI fires      {len(B):>3}")
print(f"  BOTH              {len(A&B):>3}")
print(f"  either            {len(A|B):>3}")
exp=len(A)*len(B)/len(Pm)
print(f"  expected overlap if independent: {exp:.1f}")

print("\n" + "="*70)
print("COMBINING THEM  (liquidity-controlled, same 14% per-rule threshold)\n")
def rate(ks, pred): return sum(1 for k in ks if pred(k))/len(ks)
fm=lambda k: mb34[k]>=tb_
fb=lambda k: barc[k]>=tm_
for lbl,pred in [("mb34 alone",fm),("Vol/OI alone",fb),
                 ("EITHER fires (union)",lambda k: fm(k) or fb(k)),
                 ("BOTH fire (intersection)",lambda k: fm(k) and fb(k))]:
    s=rate(Pm,pred); f=rate(Fm,pred)
    print(f"  {lbl:<26} catch {s:>5.0%}  FPR {f:>5.0%}  LR {s/f if f else float('nan'):>5.2f}")

# null: intersecting mb34 with a RANDOM filter of the same size inflates LR.
kb=rate(Fm,fb)
null=[]
for _ in range(3000):
    rf={k for k in Pm+Fm if random.random()<kb}
    s=rate(Pm,lambda k: fm(k) and k in rf); f=rate(Fm,lambda k: fm(k) and k in rf)
    if f: null.append(s/f)
null.sort()
obs_s=rate(Pm,lambda k: fm(k) and fb(k)); obs_f=rate(Fm,lambda k: fm(k) and fb(k))
obs=obs_s/obs_f if obs_f else float("nan")
print(f"\n  NULL TEST for the intersection")
print(f"    random filter of the same size: median LR {null[len(null)//2]:.2f}, "
      f"p90 {null[int(len(null)*.9)]:.2f}")
print(f"    observed intersection LR      : {obs:.2f}")
print(f"    P(random >= observed)         : {sum(1 for x in null if x>=obs)/len(null):.3f}")
