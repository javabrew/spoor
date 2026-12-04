"""THE CEILING TEST, which I skipped.

Everything so far fitted a score to the hindsight SUSPECTS and then tested that
score against the outcome. That inserts a step: if the features identifying
suspects are not the features predicting gaps, the information is lost before
the holdout sees it.

This fits the forward features DIRECTLY to the outcome, with full in-sample
advantage, to establish the CEILING. Then the sealed 2026 holdout says how much
of that ceiling is real.

  features  per case, from pre-event rows only: the max-score put purchase's
            premium, clip, prints, ask share, IV, prior OI, %OTM, dte, sessions
            - raw AND within-name percentile
  fit       logistic-style weights by simple grid search on 2023-25 AUC
  test      2026, once
"""
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
exec(open("theme_mine.py").read().split("THEMES = (")[0])
byname = defaultdict(list)
for t in ALL: byname[t["sym"]].append(t)
KEYS = ["prem","clip","cnt","ask","iv","prior","otm","dte","sb"]
for s, ts in byname.items():
    for k in KEYS:
        v = sorted(x[k] for x in ts); n = max(len(v)-1,1)
        for x in ts:
            lo,hi=0,len(v)
            while lo<hi:
                m=(lo+hi)//2
                if v[m]<x[k]: lo=m+1
                else: hi=m
            x["w_"+k]=lo/n
# one row per case: the largest-premium purchase
case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]: case[t["case"]] = t
rows = [dict(v, down=(gap[v["case"]] <= -10)) for v in case.values()]
tr = [r for r in rows if r["anch"] < "2026-01-01"]
te = [r for r in rows if r["anch"] >= "2026-01-01"]
print("  %d cases: %d train (%d down) / %d test (%d down)\n"
      % (len(rows), len(tr), sum(r["down"] for r in tr), len(te), sum(r["down"] for r in te)))
def auc(v,l):
    p=[x for x,y in zip(v,l) if y]; q=[x for x,y in zip(v,l) if not y]
    if not p or not q: return None
    return sum((1.0 if a>b else 0.5 if a==b else 0.0) for a in p for b in q)/(len(p)*len(q))
print("  SINGLE FEATURES, in-sample AUC on 2023-25 (ceiling for one feature)")
print("  %-14s%12s%12s   %-14s%12s%12s" % ("feature","raw AUC","w-pct AUC","","",""))
best=[]
for k in KEYS:
    a1=auc([r[k] for r in tr],[r["down"] for r in tr])
    a2=auc([r["w_"+k] for r in tr],[r["down"] for r in tr])
    best.append((max(abs(a1-.5),abs(a2-.5)),k,a1,a2))
    print("  %-14s%12.3f%12.3f" % (k,a1,a2))
best.sort(reverse=True)
print("\n  strongest single feature in-sample: %s (|AUC-0.5| = %.3f)" % (best[0][1],best[0][0]))
# greedy additive score on within-name percentiles, fitted on train
rnd=random.Random(7)
signs={k:0 for k in KEYS}
cur=0.5
for _ in range(3):
    for k in KEYS:
        for s in (-1,0,1):
            tmp=dict(signs); tmp[k]=s
            v=[sum(tmp[j]*r["w_"+j] for j in KEYS) for r in tr]
            a=auc(v,[r["down"] for r in tr])
            if a and abs(a-0.5)>abs(cur-0.5): cur=a; signs=tmp
print("  greedy fitted weights: %s" % {k:v for k,v in signs.items() if v})
vtr=[sum(signs[j]*r["w_"+j] for j in KEYS) for r in tr]
vte=[sum(signs[j]*r["w_"+j] for j in KEYS) for r in te]
atr=auc(vtr,[r["down"] for r in tr]); ate=auc(vte,[r["down"] for r in te])
print("\n  CEILING (in-sample, fitted freely)  AUC %.3f" % atr)
print("  SEALED 2026 HOLDOUT                 AUC %.3f" % ate)
bs=[]
for _ in range(3000):
    s2=[te[rnd.randrange(len(te))] for _ in te]
    a=auc([sum(signs[j]*r["w_"+j] for j in KEYS) for r in s2],[r["down"] for r in s2])
    if a: bs.append(a)
bs.sort()
print("  holdout 95%% CI [%.3f, %.3f]" % (bs[75],bs[2924]))
print("\n  VERDICT: %s" % ("in-sample ceiling is itself near chance - forward features cannot separate gaps at all"
      if abs(atr-0.5)<0.08 else "in-sample ceiling exists; holdout decides"))
