"""DO WE SEE A SPOOR, WITH A HINDSIGHTED FILTER? One answer.

The only marker that survived today is the WITHIN-CASE RAMP: option premium in
the sessions just before the anchor, as a multiple of THAT CASE'S OWN quiet
baseline. It is immune to the busyness confound (each case is its own control)
and innocent windows are flat on it.

Run it as a filter with FULL HINDSIGHT - the window and the threshold both
chosen on the answer - against the innocent control. That is the ceiling.

POSITIVES  AMBUSH_DOWN, unscheduled down gaps
CONTROL    CTRL, innocent windows: no 8-K +-3d, no big move -28/+10d,
           price-matched, one anchor per company, gap 0.0% by construction
"""
import csv, random, statistics as st, sys
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI = 11, 20
prem = defaultdict(lambda: defaultdict(float)); grp = {}
for r in csv.DictReader(open("panel_signed.csv")):
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
    except ValueError:
        continue
    if v > 0 and c > 0:
        prem[k][sb] += v * c * 100

best = None
for NEAR in (1, 2, 3, 5):                      # the window, chosen with hindsight
    rows = []
    for k, d in prem.items():
        if grp[k] not in ("AMBUSH_DOWN", "CTRL"):
            continue
        bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
        if bm <= 0:
            continue
        rows.append((k, st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)]) / bm,
                     grp[k] == "AMBUSH_DOWN"))
    s = np.array([r[1] for r in rows]); y = np.array([1.0 if r[2] else 0.0 for r in rows])
    o = np.argsort(s, kind="mergesort"); rk = np.empty(len(s)); rk[o] = np.arange(1, len(s) + 1)
    ss = s[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = y.sum()
    a = (rk[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1))
    if best is None or a > best[0]:
        best = (a, NEAR, s, y, rows)

a, NEAR, s, y, rows = best
nP, nN = int(y.sum()), int((1 - y).sum())
print("  THE RAMP AS A HINDSIGHT FILTER")
print("  window chosen with hindsight: last %d session(s) / own %d-%d baseline\n"
      % (NEAR, BASE_LO, BASE_HI))
print("    %d DOWN events, %d innocent windows" % (nP, nN))
print("    AUC %.3f   (0.5 = the marker carries nothing)\n" % a)

rb = random.Random(7); nn = []
sh = y.copy()
for _ in range(2000):
    rb.shuffle(sh)
    n1 = sh.sum()
    nn.append((rk[sh == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(sh) - n1)))
nn = np.sort(np.array(nn))
pv = (int((np.abs(nn - .5) >= abs(a - .5)).sum()) + 1) / (len(nn) + 1)
print("    permuted AUC: median %.3f  95th %.3f  max %.3f   ->  p = %.4f"
      % (nn[1000], nn[1900], nn[-1], pv))

print("\n  CONFUSION MATRIX, threshold also chosen with hindsight\n")
print("    thresh   fires   true   false   precision   recall   FP rate   at TRUE base rate")
TRUE_B = 0.009
for n in (10, 20, 40, 70, 100):
    if n > len(s):
        continue
    cut = np.sort(s)[-n]
    fr = s >= cut
    tp = int((fr & (y == 1)).sum()); nf = int(fr.sum()); fp = nf - tp
    rec = tp / nP; fpr = max(fp, 1) / nN
    pr = TRUE_B * rec / (TRUE_B * rec + (1 - TRUE_B) * fpr)
    print("    %5.1fx   %5d  %5d   %5d      %5.1f%%   %5.1f%%    %5.2f%%          %5.1f%%%s"
          % (cut, nf, tp, fp, 100 * tp / nf, 100 * rec, 100 * fpr, 100 * pr,
             "  (FP floored at 1)" if fp == 0 else ""))
print("\n    base rate in this constructed pool %.1f%%;  true ambush frequency %.1f%%"
      % (100 * nP / len(s), 100 * TRUE_B))
print("    a tradeable filter needs ~20-30%% in the last column")
