"""How many of the 88 DOWN cases does the ramp correctly identify?
Unscheduled pool. Negatives are the realistic mixture: AMBUSH_UP + CTRL.
Marker: option premium in the last session / that case's own 11-20 median.
"""
import csv, statistics as st
from collections import defaultdict

BASE_LO, BASE_HI = 11, 20
prem = defaultdict(lambda: defaultdict(float)); grp = {}
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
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

rows = []
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0:
        continue
    rows.append((d.get(1, 0.0) / bm, grp[k] == "AMBUSH_DOWN"))
P = sum(1 for _, y in rows if y); N = len(rows) - P
print("  %d DOWN   %d others (AMBUSH_UP + CTRL)\n" % (P, N))
print("    fire if ramp >=   DOWN caught   of %d    missed    false alarms of %d" % (P, N))
for thr in (2, 3, 5, 10, 20, 50, 100):
    tp = sum(1 for s, y in rows if y and s >= thr)
    fp = sum(1 for s, y in rows if not y and s >= thr)
    print("    %8.0fx        %5d        %3d%%     %5d          %5d  (%.0f%%)"
          % (thr, tp, round(100 * tp / P), P - tp, fp, 100 * fp / N))
