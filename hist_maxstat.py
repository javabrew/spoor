"""The floor sweep found a peak at $200,000 (2.62x). Is that above the noise
floor OF A SWEEP?

[[feedback-sweet-spot-is-guaranteed]]: every parameter range has a best value,
so a peak is never evidence by itself. The correct comparison is the MAX lift
reached by the same sweep on SHUFFLED labels - a max-stat correction. Labels are
shuffled in blocks by anchor DATE so the sector clustering the real data carries
is preserved in the null.

Reported for completeness. The FROZEN spec was $10,000 and it failed; nothing
here can change that. This only decides whether $200,000 is worth freezing as a
NEW hypothesis for 2023/2025.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, random, statistics as st
from collections import defaultdict
H=_os.path.join(SPOOR_HOME, "")
FLOORS=(10_000,25_000,50_000,100_000,200_000,400_000,800_000)
def seg(g): return ("UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3
                    else "DN_SOME" if g>-10 else "DOWN10")
cases=[x for x in json.load(open(H+"hist_cases_2024.json")) if 5<=x["cap_adj"]<=100]
eq=json.load(open(H+"data/equity_daily.json"))
def close(s,d):
    v=eq.get(s,{}).get(d)
    return (float(v[0]) if isinstance(v,list) else float(v)) if v is not None else None
C=defaultdict(lambda: defaultdict(dict)); META={}
for r in csv.DictReader(open(H+"hist_candles_2024.csv")):
    k=(r["sym"],r["anchor"]); c=r["contract"]
    try: vol,cl=float(r["volume"]),float(r["close"])
    except ValueError: continue
    C[k][c][r["date"]]=(vol,None if not r["open_interest"] else float(r["open_interest"]),cl)
    META[c]=(float(r["strike"]),r["side"])
D=[]
for x in cases:
    k=(x["sym"],x["anchor"]); ch=C.get(k)
    if not ch: continue
    ks=sorted({META[c][0] for c in ch}); df=[b-a for a,b in zip(ks,ks[1:]) if b>a]
    if not df: continue
    step=st.median(df); pre=x["pre"]; dol=defaultdict(lambda: defaultdict(float)); act=set()
    for c,ser in ch.items():
        strike,side=META[c]
        for i,d in enumerate(pre):
            if d not in ser: continue
            vol,oi,cl=ser[d]
            sp=close(x["sym"],pre[i-1]) if i>0 else close(x["sym"],
                 sorted(z for z in eq.get(x["sym"],{}) if z<d)[-1])
            if sp is None or not (sp-step<=strike<=sp+3*step): continue
            if vol>0: act.add(d)
            nxt=[z for z in sorted(ser) if z>d]
            if oi is None or not nxt: continue
            o2=ser[nxt[0]][1]
            if o2 is None or o2-oi<=0: continue
            dol[side][d]+=vol*cl*100
    if len(act)>=4: D.append((x,dol))
FIRE={fl:[i for i,(x,dol) in enumerate(D)
          if sum(1 for v in dol["C"].values() if v>=fl)>=2
          and not sum(1 for v in dol["P"].values() if v>=fl)>=2] for fl in FLOORS}
lab=[seg(x["gap_pct"]) for x,_ in D]
base=sum(1 for l in lab if l=="UP10")/len(lab)
def sweep(labels):
    best=0.0
    for fl in FLOORS:
        F=FIRE[fl]
        if len(F)<20: continue
        p=sum(1 for i in F if labels[i]=="UP10")/len(F)
        best=max(best,p/base)
    return best
real=sweep(lab)
print("  %d scorable cases, UP10 base %.1f%%" % (len(D),100*base))
print("  REAL max lift across the %d-floor sweep: %.2fx" % (len(FLOORS),real))
# block shuffle by anchor date
dates=defaultdict(list)
for i,(x,_) in enumerate(D): dates[x["anchor"]].append(i)
blocks=list(dates.values())
random.seed(23); nulls=[]
for _ in range(2000):
    # permute labels BETWEEN date-blocks, keeping each block's label set together
    order=list(range(len(blocks))); random.shuffle(order)
    newlab=[None]*len(D)
    src=[i for b in (blocks[o] for o in order) for i in b]
    dst=[i for b in blocks for i in b]
    for s,t in zip(src,dst): newlab[t]=lab[s]
    nulls.append(sweep(newlab))
nulls.sort()
print("  SWEEP NULL (labels block-shuffled by date, 2000 draws):")
print("     median %.2fx   95th pct %.2fx   99th pct %.2fx   max %.2fx"
      % (nulls[len(nulls)//2],nulls[int(.95*len(nulls))],nulls[int(.99*len(nulls))],nulls[-1]))
print("  max-stat p = %.3f" % (sum(1 for n in nulls if n>=real)/len(nulls)))
print()
print("  and the FROZEN floor alone, no sweep:")
F=FIRE[10_000]; u=sum(1 for i in F if lab[i]=="UP10")
print("     $10,000: %d fires, %d hits, %.1f%%, lift %.2fx" % (len(F),u,100*u/len(F),(u/len(F))/base))
