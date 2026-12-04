"""PUT PURCHASES BY PREMIUM BAND, not by contract count.

The user: "We agreed 100K is too high. 10-20K." The 5-minute pass used a
100-CONTRACT floor, which is $30k on a $3 put and $5k on a $0.50 put - an
inconsistent bar that may be filtering out the sizes that matter.

Hypothesis worth testing: the conspicuous huge buys are protection demand
(contrarian), and informed flow sits in the moderate $10-20k band.

Bands are per BAR (one 5-minute print), one-sided ask >= 0.75.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
R = defaultdict(list); gap = {}
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["date"] >= r["anchor"] or r["side"] != "P": continue
    k = (r["sym"], r["anchor"]); gap[k] = f(r["gap"]); R[k].append(r)
DOWN = [k for k in R if gap[k] <= -10]; UP = [k for k in R if gap[k] >= 10]
BUY = defaultdict(list)
for k, rs in R.items():
    for x in rs:
        v = f(x["volume"]); a = f(x["ask_volume"]); b = f(x["bid_volume"]); c = f(x["close"])
        if v <= 0 or c <= 0 or a+b <= 0: continue
        if a/(a+b) < 0.75: continue
        BUY[k].append(v*c*100)
print("  %d DOWN / %d UP cases   one-sided put-BUY bars\n" % (len(DOWN), len(UP)))
print("  does ANY bar in the case fall in this premium band?")
print("  %-20s%14s%14s%10s%12s" % ("band","DOWN","UP","ratio","2 x SE"))
BANDS = ((5e3,1e4,"$5k - 10k"),(1e4,2e4,"$10k - 20k"),(2e4,5e4,"$20k - 50k"),
         (5e4,1e5,"$50k - 100k"),(1e5,2.5e5,"$100k - 250k"),(2.5e5,9e9,"$250k+"))
import math
for lo, hi, l in BANDS:
    d = sum(1 for k in DOWN if any(lo <= p < hi for p in BUY.get(k, [])))
    u = sum(1 for k in UP if any(lo <= p < hi for p in BUY.get(k, [])))
    pd_, pu = d/len(DOWN), u/len(UP)
    se = math.sqrt(pd_*(1-pd_)/len(DOWN) + pu*(1-pu)/len(UP))
    print("  %-20s%8d/%-5d%8d/%-5d%10s%12s"
          % (l, d, len(DOWN), u, len(UP),
             ("%.2fx" % (pd_/pu)) if pu else "-",
             ("%+.2f" % ((pd_-pu)/se)) if se > 0 else "-"))
print("\n  and the LARGEST bar in the case, by band")
print("  %-20s%14s%14s%10s" % ("largest bar","DOWN","UP","ratio"))
for lo, hi, l in BANDS:
    d = sum(1 for k in DOWN if BUY.get(k) and lo <= max(BUY[k]) < hi)
    u = sum(1 for k in UP if BUY.get(k) and lo <= max(BUY[k]) < hi)
    if d+u < 4: continue
    print("  %-20s%8d/%-5d%8d/%-5d%10s"
          % (l, d, len(DOWN), u, len(UP),
             ("%.2fx" % ((d/len(DOWN))/(u/len(UP)))) if u else "-"))
tot_d = [sum(BUY.get(k, [])) for k in DOWN]; tot_u = [sum(BUY.get(k, [])) for k in UP]
print("\n  total one-sided put-buy premium per case")
print("    DOWN median $%s    UP median $%s"
      % (f"{st.median(tot_d):,.0f}", f"{st.median(tot_u):,.0f}"))

print("\n\n  ======== IS 1.93 SE HIGH? MAX-STATISTIC PERMUTATION ========")
print("  I examined 6 bands and then merged the two that looked best. That is a")
print("  search. So: shuffle the DOWN/UP labels and run the SAME search, many")
print("  times, and see how often it finds something at least as strong.\n")
import random, itertools, math
allk = DOWN + UP
labels = [True]*len(DOWN) + [False]*len(UP)
EDGES = [5e3,1e4,2e4,5e4,1e5,2.5e5,9e9]
def best_stat(lab):
    d_idx = [i for i,x in enumerate(lab) if x]; u_idx = [i for i,x in enumerate(lab) if not x]
    nd, nu = len(d_idx), len(u_idx)
    best = 0.0
    for i in range(len(EDGES)-1):
        for j in range(i+1, len(EDGES)):
            lo, hi = EDGES[i], EDGES[j]
            d = sum(1 for t in d_idx if BUY.get(allk[t]) and lo <= max(BUY[allk[t]]) < hi)
            u = sum(1 for t in u_idx if BUY.get(allk[t]) and lo <= max(BUY[allk[t]]) < hi)
            pd_, pu = d/nd, u/nu
            se = math.sqrt(pd_*(1-pd_)/nd + pu*(1-pu)/nu)
            if se > 0: best = max(best, abs(pd_-pu)/se)
    return best
obs = best_stat(labels)
rnd = random.Random(1105); perm = []
for _ in range(3000):
    rnd.shuffle(labels)
    perm.append(best_stat(labels))
perm.sort()
print("  observed best over all band pairs:  %.2f SE" % obs)
print("  SHUFFLED labels, same search:")
print("    median %.2f SE   75th %.2f   90th %.2f   95th %.2f   99th %.2f"
      % (perm[1500], perm[2250], perm[2700], perm[2850], perm[2970]))
print("  p = %.3f   <- how often noise finds something this strong" 
      % ((sum(1 for x in perm if x >= obs)+1)/(len(perm)+1)))
print("\n  VERDICT: %s" % ("beats the search's own noise floor"
      if obs > perm[2850] else "does NOT clear what the same search finds on shuffled labels"))
