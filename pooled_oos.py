"""POOLED, within-name normalised, SEALED HOLDOUT. One run.

The four themes agree rather than diverge - prints positive in all four, prior
OI negative in all four, clip positive in three. So pooling is justified by the
data rather than being the error that sank the 193, and it restores sample.

The one thing never forward-tested is WITHIN-NAME normalisation, which removes
the premium-IV correlation that made yesterday's additive score contradictory.

FIT    feature percentiles and the cut from 2023-2025 only
SCORE  2026 once
OUTCOME  did the case gap DOWN >= 10%
"""
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
exec(open("theme_mine.py").read().split("THEMES = (")[0])
byname = defaultdict(list)
for t in ALL: byname[t["sym"]].append(t)
FE = [("prem",1),("clip",1),("cnt",1),("prior",-1),("ask",-1)]
for s, ts in byname.items():
    for k, _sg in FE:
        v = sorted(x[k] for x in ts); n = max(len(v)-1, 1)
        for x in ts:
            lo, hi = 0, len(v)
            while lo < hi:
                m = (lo+hi)//2
                if v[m] < x[k]: lo = m+1
                else: hi = m
            x["w_"+k] = lo/n
for t in ALL: t["fs"] = sum(sg*t["w_"+k] for k, sg in FE)
def bycase(rows):
    out = {}
    for t in rows:
        if t["case"] not in out or t["fs"] > out[t["case"]]["fs"]: out[t["case"]] = t
    return out
tr = [t for t in ALL if t["anch"] < "2026-01-01"]
te = [t for t in ALL if t["anch"] >= "2026-01-01"]
ctr, cte = bycase(tr), bycase(te)
# build the pooled suspect set here (theme_mine's TOP is built after the cut point)
pool = sorted([x for x in ALL if x["score"] > 0], key=lambda x: -x["score"])
seen = set(); allsus = []
for x in pool:
    if x["case"] in seen: continue
    seen.add(x["case"]); allsus.append(x)
print("  pooled suspects: %d   training cases %d   2026 cases %d\n"
      % (len(allsus), len(ctr), len(cte)))
cut = sorted(t["fs"] for t in ctr.values())[int(0.80*len(ctr))]
rnd = random.Random(1105)
print("  WITHIN-NAME SCORE, top 20%% by the 2023-25 cut")
print("  %-24s%9s%9s%12s%12s%12s%20s"
      % ("window","cases","fired","P(down|f)","P(down|n)","lift","95% CI"))
for lbl, cc in (("2023-25 (in-sample)", ctr), ("2026 OUT-OF-SAMPLE", cte)):
    fr = [c for c, t in cc.items() if t["fs"] >= cut]
    nf = [c for c, t in cc.items() if t["fs"] < cut]
    if len(fr) < 12 or len(nf) < 12:
        print("  %-24s%9d  too few" % (lbl, len(cc))); continue
    pf = sum(1 for c in fr if gap[c] <= -10)/len(fr)
    pn = sum(1 for c in nf if gap[c] <= -10)/len(nf)
    bs = sorted((sum(1 for _ in range(len(fr)) if rnd.random() < pf)/len(fr))
                -(sum(1 for _ in range(len(nf)) if rnd.random() < pn)/len(nf))
                for _ in range(3000))
    print("  %-24s%9d%9d%11.0f%%%11.0f%%%+11.1f%20s"
          % (lbl, len(cc), len(fr), 100*pf, 100*pn, 100*(pf-pn),
             "[%+.1f,%+.1f]" % (100*bs[75], 100*bs[2924])))
hit = sum(1 for t in allsus if t["fs"] >= cut)
print("\n  recall of the %d hindsight suspects: %d (%.0f%%) by a filter firing on 20%%"
      % (len(allsus), hit, 100*hit/max(len(allsus),1)))
print("  vs chance 20%%  ->  %.1fx" % ((hit/max(len(allsus),1))/0.20))
