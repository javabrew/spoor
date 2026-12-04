"""Steps 2-4: the ladder on each window, apply the filter, count false
positives and false negatives.

Sample: panel_down.csv - 100 down gaps (-15% to -60%, 8-K that day) and 100
price-matched controls with no 8-K and no large move nearby.

LADDER, as in ladder.py:
    active  OTM put strikes trading >= MIN_VOL contracts, close > 0
    new     active strikes that traded < MIN_VOL/4 the session before
    OTM judged against EACH session's own spot, on BOTH sessions.
Scored as the max over the LOOK sessions before the anchor. The gap lands ON
the anchor, so sessions 1..LOOK are all pre-event.

Usage:  python3.12 study/spoor/down_confusion.py [min_vol] [look]
"""
import csv, pathlib, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
MIN_VOL = float(sys.argv[1]) if len(sys.argv) > 1 else 100.0
LOOK = int(sys.argv[2]) if len(sys.argv) > 2 else 5
NEW_VOL = MIN_VOL / 4

rows = list(csv.DictReader(open(H / "panel_down.csv")))
win = defaultdict(lambda: defaultdict(list))
gap = {}
for r in rows:
    try:
        s = int(r["sessions_before"]); k = float(r["strike"])
        v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
        c = float(r["close"] or 0); sp = float(r["spot"] or 0)
    except (TypeError, ValueError):
        continue
    if sp <= 0:
        continue
    key = (r["grp"], r["sym"], r["anchor"])
    win[key][s].append((k, v, o, c, sp))
    gap[key] = float(r["gap"] or 0)


def ladder(sess, s):
    cur, prv = sess.get(s), sess.get(s + 1)
    if not cur or not prv:
        return None
    sp_c = st.median([t[4] for t in cur])
    sp_p = st.median([t[4] for t in prv])
    pv = {}
    for k, v, o, c, _ in prv:
        pv[k] = max(pv.get(k, 0.0), v)
    act = new = 0
    prem = 0.0
    for k, v, o, c, _ in cur:
        if k >= sp_c or v < MIN_VOL or c <= 0:
            continue
        act += 1
        prem += v * c * 100
        if pv.get(k, 0.0) < NEW_VOL and k < sp_p:
            new += 1
    return act, new, prem


sc = []
for key, sess in win.items():
    best = None
    for s in range(1, LOOK + 1):
        L = ladder(sess, s)
        if L and (best is None or L[1] > best[1]):
            best = L
    if best is None:
        continue
    sc.append(dict(grp=key[0], sym=key[1], anchor=key[2], gap=gap[key],
                   act=best[0], new=best[1], prem=best[2]))

P = [x for x in sc if x["grp"] == "DOWN"]
C = [x for x in sc if x["grp"] == "CTRL"]
print(f"  MIN_VOL={MIN_VOL:.0f}  look={LOOK}  scored {len(sc)} windows"
      f"   DOWN {len(P)}   CTRL {len(C)}")

# comparability check: if one group simply has more tape, the test is confounded
rc = defaultdict(int)
for r in rows:
    rc[(r["grp"], r["sym"], r["anchor"])] += 1
for g, lbl in (("DOWN", "DOWN"), ("CTRL", "CTRL")):
    v = sorted(n for k, n in rc.items() if k[0] == g)
    if v:
        print(f"    {lbl} rows/window  q1 {v[len(v)//4]:>5}  med "
              f"{v[len(v)//2]:>5}  q3 {v[3*len(v)//4]:>5}")
print(f"    DOWN gap  med {st.median([x['gap'] for x in P]):.1f}%" if P else "")

print(f"\n  CONFUSION MATRIX - filter fires when new >= threshold")
print(f"    {'thr':>4}{'TP':>5}{'FN':>5}{'FP':>5}{'TN':>5}"
      f"{'recall':>8}{'spec':>7}{'prec':>7}{'LR+':>7}")
print("    " + "-" * 58)
for thr in (1, 2, 3, 4, 5, 6, 8):
    tp = sum(1 for x in P if x["new"] >= thr)
    fn = len(P) - tp
    fp = sum(1 for x in C if x["new"] >= thr)
    tn = len(C) - fp
    rec = tp / len(P) if P else 0
    spec = tn / len(C) if C else 0
    prec = tp / (tp + fp) if tp + fp else float("nan")
    lr = (rec / (1 - spec)) if spec < 1 else float("inf")
    print(f"    {thr:>4}{tp:>5}{fn:>5}{fp:>5}{tn:>5}{rec:>8.2f}{spec:>7.2f}"
          f"{prec:>7.2f}{lr:>7.2f}")

print(f"\n  same on ACTIVE strikes (breadth without the dormant-to-live test)")
print(f"    {'thr':>4}{'TP':>5}{'FN':>5}{'FP':>5}{'TN':>5}"
      f"{'recall':>8}{'spec':>7}{'prec':>7}{'LR+':>7}")
print("    " + "-" * 58)
for thr in (1, 2, 4, 6, 10, 15):
    tp = sum(1 for x in P if x["act"] >= thr)
    fn = len(P) - tp
    fp = sum(1 for x in C if x["act"] >= thr)
    tn = len(C) - fp
    rec = tp / len(P) if P else 0
    spec = tn / len(C) if C else 0
    prec = tp / (tp + fp) if tp + fp else float("nan")
    lr = (rec / (1 - spec)) if spec < 1 else float("inf")
    print(f"    {thr:>4}{tp:>5}{fn:>5}{fp:>5}{tn:>5}{rec:>8.2f}{spec:>7.2f}"
          f"{prec:>7.2f}{lr:>7.2f}")

for feat in ("new", "act", "prem"):
    p = sorted(x[feat] for x in P)
    c = sorted(x[feat] for x in C)
    if not p or not c:
        continue
    print(f"\n  {feat}:  DOWN med {p[len(p)//2]:>10.1f}  q3 {p[3*len(p)//4]:>10.1f}"
          f"     CTRL med {c[len(c)//2]:>10.1f}  q3 {c[3*len(c)//4]:>10.1f}")
