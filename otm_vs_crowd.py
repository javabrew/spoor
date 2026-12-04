"""OUT-OF-MONEYNESS OF THE INFORMED vs THE CROWD, WITHIN OUTRIGHT CALL BUYING.

The user, 2026-11-10: "Not biggest. But out-of the-moneyness of informed is
higher than of the crowd comparing outright call buying".

So the comparison set is the SAME activity: outright, bought calls. The crowd
is the small ones, the candidate informed are the large ones, in the same name
and week. Earlier I compared the biggest bought call against ALL call flow -
which included written calls and package legs, a different population.

Two questions, separately:
  (1) DESCRIPTIVE - do large outright call buys sit further OTM than small
      ones? True or false regardless of outcome.
  (2) SIGNAL - is that gap bigger in cases that went UP?

Harness carries a planted positive and a planted null. AUC statistic, because a
median difference has no power at this n (it returned p=0.055 on a feature that
leaked the label outright).
"""
import csv, random, statistics as st
from collections import defaultdict
C={(r["sym"],r["anchor"]):r for r in csv.DictReader(open("EARN_tick_pre4_allbands.csv"))}
SKIP={("AXGN","2026-10-28"),("KNSA","2026-10-27")}
R=[r for r in csv.DictReader(open("playground_orders.csv"))
   if r["is_anchor"]=="0" and (r["sym"],r["anchor"]) in C and (r["sym"],r["anchor"]) not in SKIP]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
MULTI=set("fgijohp")
B=defaultdict(list)
for r in R: B[(r["sym"],r["anchor"])].append(r)
UP={k for k in B if C[k]["segment"] in ("UP10","UP_SOME")}

def outright_bought_calls(k):
    out=[]
    for r in B[k]:
        if r["side"]!="C": continue
        if {c for c in r["cond"].split(",") if c} & MULTI: continue   # outright only
        if (f(r["lean"],-9) or -9) <= 0: continue                     # bought only
        if f(r["otm_at_trade"]) is None: continue
        out.append(r)
    return out

# ---------- (1) DESCRIPTIVE: big vs small, pooled over all cases ----------
big_o=[]; small_o=[]; percase=[]
for k in B:
    v=outright_bought_calls(k)
    if len(v)<4: continue
    v.sort(key=lambda r:-f(r["lots"],0))
    cut=max(1,len(v)//4)                      # top quartile by size = candidates
    bg=[f(r["otm_at_trade"]) for r in v[:cut]]
    sm=[f(r["otm_at_trade"]) for r in v[cut:]]
    big_o+=bg; small_o+=sm
    percase.append((k,st.mean(bg)-st.mean(sm)))
print("  (1) DESCRIPTIVE — outright BOUGHT calls, %d cases with >=4 of them" % len(percase))
print("      largest quartile : median OTM %+6.2f%%   (n=%d orders)" % (st.median(big_o),len(big_o)))
print("      the rest (crowd) : median OTM %+6.2f%%   (n=%d orders)" % (st.median(small_o),len(small_o)))
d=[x for _,x in percase]
print("      per-case gap (big minus crowd): median %+6.2f pts, positive in %d of %d cases"
      % (st.median(d),sum(1 for x in d if x>0),len(d)))
random.seed(59)
# permute SIZE RANK within each case, keeping the case's own strikes fixed
null=[]
for _ in range(4000):
    tot=0.0; n=0
    for k in B:
        v=outright_bought_calls(k)
        if len(v)<4: continue
        o=[f(r["otm_at_trade"]) for r in v]; random.shuffle(o)
        cut=max(1,len(v)//4)
        tot+=st.mean(o[:cut])-st.mean(o[cut:]); n+=1
    null.append(tot/n)
obs=st.mean(d)
print("      observed mean gap %+.2f pts vs within-case shuffle: p %.4f"
      % (obs,sum(1 for x in null if x>=obs)/len(null)))
print()
# ---------- (2) SIGNAL: is the gap bigger in UP cases? ----------
def auc(up,nu):
    w=0.0
    for a in up:
        for b in nu: w += 1.0 if a>b else (0.5 if a==b else 0.0)
    return w/(len(up)*len(nu))
def test(vals,lab,seed=61):
    ks=[k for k,x in vals.items() if x is not None]
    up=[vals[k] for k in ks if k in UP]; nu=[vals[k] for k in ks if k not in UP]
    if len(up)<3 or len(nu)<3: print("  %-46s too few (%d/%d)"%(lab,len(up),len(nu))); return
    a=auc(up,nu); pool=up+nu; random.seed(seed); hi=0
    for _ in range(8000):
        sh=random.sample(pool,len(pool))
        if auc(sh[:len(up)],sh[len(up):])>=a: hi+=1
    print("  %-46s AUC %.3f  p %.4f  (n %d/%d)" % (lab,a,hi/8000,len(up),len(nu)))
print("  (2) SIGNAL — harness check first")
test({k:(10.0 if k in UP else 0.0) for k in B},"PLANTED positive")
test({k:random.Random(hash(k)%9999).gauss(0,1) for k in B},"PLANTED null")
print()
test(dict(percase),"gap: big-quartile OTM minus crowd OTM")
