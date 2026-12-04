"""DOWN vs CONTROL, as a FILTER with a confusion matrix - not an AUC.

Positives: EARN_GAP_DOWN - earnings where the stock gapped down >=10%.
Control:   EARN_QUIET    - earnings where it did not move.
Both are earnings events, so the only difference is the outcome.

"Best cheating filter" = the 9 pre-event features fitted DIRECTLY to the
answer in-sample with no holdout discipline, then the threshold ALSO chosen
with hindsight. This is the most favourable number obtainable. Reported
against the same procedure run on shuffled labels, because a freely chosen
threshold on a freely fitted score finds something on noise too.
"""
import math, random, sys
import numpy as np
exec(open("theme_mine.py").read().split("THEMES = (")[0])

case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]:
        case[t["case"]] = t
rows = list(case.values())
y = np.array([1.0 if theme[r["case"]] == "EARN_GAP" else 0.0 for r in rows])
NAME = [r["case"][0] for r in rows]
REAL = ["prem", "clip", "cnt", "ask", "iv", "prior", "otm", "dte", "sb"]
HEAVY = {"prem", "clip", "cnt"}
rnd = random.Random(42)
for r in rows:
    d = y[rows.index(r)] if False else None
for i, r in enumerate(rows):
    d = float(y[i])
    r["p_perfect"] = d
    r["p_strong"] = d + rnd.gauss(0, 0.55)
    r["p_none"] = rnd.gauss(0, 1.0)


def design(keys):
    X = np.array([[math.log1p(max(r[k], 0.0)) if k in HEAVY else float(r[k])
                   for k in keys] for r in rows])
    X = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
    return np.hstack([X, np.ones((len(X), 1))])


def fit(X, t, iters=1500, lr=0.6, l2=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        g = X.T @ (1 / (1 + np.exp(-np.clip(X @ w, -30, 30))) - t) / len(X)
        g[:-1] += l2 * w[:-1]
        w -= lr * g
    return w


def best_filter(X, t, minfire=20):
    """fit freely, then choose the threshold with hindsight too:
    the one that maximises PRECISION among thresholds firing >= minfire times"""
    s = X @ fit(X, t)
    best = None
    for thr in np.unique(s):
        f = s >= thr
        n = int(f.sum())
        if n < minfire:
            continue
        tp = int((f & (t == 1)).sum())
        prec = tp / n
        if best is None or prec > best[0]:
            best = (prec, thr, n, tp)
    return best, s


nP, nN = int(y.sum()), int((1 - y).sum())
print("  %d cases with a qualifying pre-event put purchase" % len(rows))
print("    POSITIVES  EARN_GAP_DOWN  %4d   (%.0f%% of the pool)" % (nP, 100 * nP / len(rows)))
print("    CONTROL    EARN_QUIET     %4d   (%.0f%%)" % (nN, 100 * nN / len(rows)))
print("    a filter firing at random is right %.0f%% of the time\n" % (100 * nP / len(rows)))

Xr = design(REAL)
print("  HARNESS CHECK - plant added as a 10th feature, same fitting + threshold")
for p in ("p_perfect", "p_strong", "p_none"):
    (pr, _, n, tp), _ = best_filter(design(REAL + [p]), y)
    print("    %-10s fires %4d   %4d true / %4d false   precision %.0f%%"
          % (p, n, tp, n - tp, 100 * pr))
print()

(prec, thr, nfire, tp), s = best_filter(Xr, y)
fp = nfire - tp
print("  BEST CHEATING FILTER on the 9 real pre-event features")
print("  (weights fitted to the answer, threshold also chosen on the answer)\n")
print("                    fires    quiet")
print("    DOWN   (%4d)   %5d    %5d" % (nP, tp, nP - tp))
print("    CONTROL(%4d)   %5d    %5d" % (nN, fp, nN - fp))
print("\n    total fires        %d" % nfire)
print("    true positives     %d" % tp)
print("    false positives    %d" % fp)
print("    precision          %.1f%%   vs %.1f%% for firing at random"
      % (100 * prec, 100 * nP / len(rows)))
print("    recall of DOWN     %.1f%%  (%d of %d)" % (100 * tp / nP, tp, nP))
print("    false-positive rate %.1f%% of the control group" % (100 * fp / nN))
print("    lift               %.2fx" % (prec / (nP / len(rows))))

rp = random.Random(5); sh = y.copy(); null = []
for _ in range(200):
    rp.shuffle(sh)
    b, _ = best_filter(Xr, sh)
    if b:
        null.append(b[0])
null = np.sort(np.array(null))
p = (int((null >= prec).sum()) + 1) / (len(null) + 1)
print("\n  SAME PROCEDURE ON SHUFFLED LABELS, 200x")
print("    best precision reachable on noise: median %.1f%%  95th %.1f%%  max %.1f%%"
      % (100 * null[100], 100 * null[190], 100 * null[-1]))
print("    real %.1f%%  ->  p = %.3f" % (100 * prec, p))

# ---- the operating curve, with a noise benchmark AT EACH fire count --------
# Maximising precision always lands on the smallest allowed cell, so the single
# "best" number above says little. Fix the number of fires instead and compare
# against the same procedure on shuffled labels at the SAME number of fires.
def at_n(X, t, n):
    s = X @ fit(X, t)
    cut = np.sort(s)[-n]
    f = s >= cut
    tp = int((f & (t == 1)).sum()); nf = int(f.sum())
    return nf, tp, nf - tp


print("\n\n  OPERATING CURVE - threshold set to fire a FIXED number of times")
print("  base rate: a random fire is a true positive %.1f%% of the time\n" % (100 * nP / len(rows)))
print("    fires   true   false   precision    noise median / 95th     lift")
rs = random.Random(9)
for n in (20, 40, 70, 100, 150, 250, 350, 500):
    if n > len(rows):
        continue
    nf, tp, fp = at_n(Xr, y, n)
    nn = []
    sh2 = y.copy()
    for _ in range(100):
        rs.shuffle(sh2)
        _, t2, _ = at_n(Xr, sh2, n)
        nn.append(t2 / n)
    nn = np.sort(np.array(nn))
    pv = (int((nn >= tp / nf).sum()) + 1) / (len(nn) + 1)
    print("    %5d  %5d   %5d      %5.1f%%      %5.1f%% / %5.1f%%        %4.2fx  p=%.2f"
          % (nf, tp, fp, 100 * tp / nf, 100 * nn[50], 100 * nn[95],
             (tp / nf) / (nP / len(rows)), pv))
print("\n  (noise = the same freely-fitted score on shuffled labels, 100x,")
print("   thresholded to fire the same number of times)")
