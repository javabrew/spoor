"""Score FROZEN_adjacent.md on panel_sched.csv. ONE pass, then stop."""
import csv, random, statistics as st
from collections import defaultdict
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
VOL=defaultdict(float); ASK=defaultdict(float); BID=defaultdict(float)
GRID=defaultdict(set); GAP={}
n=0
for r in csv.DictReader(open("panel_sched.csv")):
    n+=1
    if r["side"]!="C": continue
    sb=f(r["sessions_before"])
    if sb is None or sb < 1: continue            # PRE-ANCHOR ONLY
    k=(r["sym"],r["anchor"]); GAP[k]=f(r["gap"])
    s=f(r["strike"])
    if s is None: continue
    GRID[(r["sym"],r["expiry"])].add(s)
    key=(k,r["expiry"],s)
    v=f(r["volume"]);  VOL[key]+= v or 0.0
    a=f(r["ask_volume"]); ASK[key]+= a or 0.0
    b=f(r["bid_volume"]); BID[key]+= b or 0.0
print("  read %d rows, %d cases" % (n,len(GAP)), flush=True)
G={k:sorted(v) for k,v in GRID.items()}
bycase=defaultdict(list)
for (k,exp,s),v in VOL.items(): bycase[k].append((exp,s,v))
def fires(askside=False):
    out={}
    for k,rows in bycase.items():
        inst=max(rows,key=lambda t:t[2])
        if inst[2] < 100: out[k]=False; continue        # institution volume floor
        g=G.get((k[0],inst[0]))
        if not g: out[k]=False; continue
        try: i=g.index(inst[1])
        except ValueError: out[k]=False; continue
        hit=False
        for step in (1,2):
            if i+step >= len(g): break
            s2=g[i+step]; key=(k,inst[0],s2)
            if VOL.get(key,0.0) < 20: continue
            if askside and ASK.get(key,0.0) <= BID.get(key,0.0): continue
            hit=True; break
        out[k]=hit
    return out
UP={k for k,v in GAP.items() if v is not None and v>=3}
ALL=set(bycase)
base=len(UP&ALL)/len(ALL)
L=[1 if k in UP else 0 for k in ALL]
def score(pred,lab,seed=83):
    fr=[k for k,v in pred.items() if v]
    if not fr: print("  %-42s 0 fires"%lab); return
    h=len([k for k in fr if k in UP]); random.seed(seed)
    p=sum(1 for _ in range(8000) if sum(random.sample(L,len(fr)))>=h)/8000
    print("  %-42s %5d fires  %4d UP  %3.0f%%  %5.2fx  p %.4f" % (
      lab,len(fr),h,100*h/len(fr),(h/len(fr))/base,p))
print("  pool: %d cases, base rate UP>=+3%% = %.1f%% (MANUFACTURED by the draw)" % (len(ALL),100*base))
print()
print("  HARNESS")
score({k:(k in UP) for k in ALL},"PLANTED positive")
random.seed(89); rnd=set(random.sample(list(ALL),600))
score({k:(k in rnd) for k in ALL},"PLANTED null (600 random)")
print()
print("  FROZEN SPEC")
score(fires(False),"adjacent strike 1-2 above the size")
score(fires(True), "...and candidate ask-side dominant")
