"""CEILING TEST ON 5-MINUTE DATA - v2, with the validated fitter.

v1 (ceiling5m.py) used the same +-1 greedy weights that made ceiling.py void.
Here that defect was less damaging because v1 DID compare against a permuted
ceiling run through the same broken fitter, so its null was valid but
underpowered. Two of its six features (nbars, clipmax) are counts in the tens
or thousands while the other four are 0-1 fractions, so with +-1 weights the
two big ones decided every score.

v2: real logistic weights, standardised features, plants to prove the harness,
and a permuted floor from the same procedure.

INTRADAY-ONLY FEATURES (invisible in a daily bar):
  burst      largest single-bar put volume / the case's total put volume
  conc       share of put volume in the top 3 bars
  late       share of put volume in the last hour of the last pre-event session
  askspread  ask share in the top-volume bar minus ask share overall
  nbars      number of distinct bars with put volume
  clipmax    largest bar's volume/count
"""
import math, random, sys
import numpy as np
src = open("ceiling5m.py").read()
exec(src[:src.index('K = ["burst"')])          # reuse v1's feature construction

K     = ["burst", "conc", "late", "askspread", "nbars", "clipmax"]
HEAVY = {"nbars", "clipmax"}
y     = np.array([1.0 if r["down"] else 0.0 for r in rows])
NAME  = [r["case"][0] for r in rows]
rnd = random.Random(42)
for r in rows:
    d = 1.0 if r["down"] else 0.0
    r["p_perfect"] = d
    r["p_strong"]  = d + rnd.gauss(0, 0.55)
    r["p_weak"]    = d + rnd.gauss(0, 1.9)
    r["p_none"]    = rnd.gauss(0, 1.0)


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


def auc(s, t):
    o = np.argsort(s, kind="mergesort"); r = np.empty(len(s)); r[o] = np.arange(1, len(s) + 1)
    ss = s[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            r[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = t.sum(); n0 = len(t) - n1
    return (r[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def ceil_(X, t):
    return auc(X @ fit(X, t), t)


def cv_auc(X, t, folds=5, seed=7):
    g = sorted(set(NAME)); random.Random(seed).shuffle(g)
    bk = {n: i % folds for i, n in enumerate(g)}
    f = np.array([bk[n] for n in NAME]); s = np.empty(len(t))
    for k in range(folds):
        tr, te = f != k, f == k
        if t[tr].sum() in (0, tr.sum()):
            s[te] = 0.0; continue
        s[te] = X[te] @ fit(X[tr], t[tr])
    return auc(s, t)


print("  %d cases, %d DOWN (%.0f%%), %d intraday features\n"
      % (len(rows), int(y.sum()), 100 * y.mean(), len(K)))
print("  SINGLE FEATURES, in-sample AUC")
for k in K:
    print("    %-12s%8.3f" % (k, auc(np.array([float(r[k]) for r in rows]), y)))

Xr = design(K)
rp = random.Random(5); sh = y.copy(); null = []
for _ in range(400):
    rp.shuffle(sh); null.append(ceil_(Xr, sh))
null = np.sort(np.array(null))
print("\n  NOISE FLOOR - same %d features, same fitting, labels shuffled 400x" % len(K))
print("    median %.3f   95th %.3f   max %.3f" % (null[200], null[380], null[-1]))

print("\n  POSITIVE CONTROLS - plant added as a 7th feature")
c = {}
for p in ("p_perfect", "p_strong", "p_weak", "p_none"):
    Xp = design(K + [p]); c[p] = ceil_(Xp, y)
    print("    %-10s in-sample %.3f    cross-validated %.3f" % (p, c[p], cv_auc(Xp, y)))
ok = c["p_perfect"] >= 0.99 and c["p_strong"] >= 0.80 and c["p_weak"] > c["p_none"]
print("\n  HARNESS %s" % ("VALIDATED" if ok else "BROKEN - nothing below is reportable"))
if not ok:
    raise SystemExit

a = ceil_(Xr, y); cv = cv_auc(Xr, y)
p = (int((null >= a).sum()) + 1) / (len(null) + 1)
print("\n  REAL INTRADAY FEATURES")
print("    in-sample ceiling   %.3f   (floor median %.3f, 95th %.3f)  p = %.3f"
      % (a, null[200], null[380], p))
print("    cross-validated     %.3f   grouped by company, 5 folds" % cv)
print("\n  fitted weights, standardised, + means toward DOWN")
w = fit(Xr, y)
for k, wi in sorted(zip(K, w[:-1]), key=lambda t: -abs(t[1])):
    print("    %-12s%+8.3f" % (k, wi))

# ---- the decisive number: permute the CROSS-VALIDATED AUC -------------------
# The in-sample p of 0.045 is within the search noise floor for a statistic
# chosen after looking. What the 5-minute panel is actually worth is the
# out-of-sample AUC against out-of-sample noise.
rq = random.Random(11); sh = y.copy(); cvnull = []
for _ in range(200):
    rq.shuffle(sh)
    if sh.sum() in (0, len(sh)):
        continue
    cvnull.append(cv_auc(Xr, sh))
cvnull = np.sort(np.array(cvnull))
pcv = (int((cvnull >= cv).sum()) + 1) / (len(cvnull) + 1)
print("\n  CROSS-VALIDATED NOISE FLOOR, labels shuffled %dx" % len(cvnull))
print("    median %.3f   95th %.3f   max %.3f" % (cvnull[len(cvnull)//2],
      cvnull[int(.95*len(cvnull))], cvnull[-1]))
print("    real cross-validated %.3f  ->  p = %.3f" % (cv, pcv))
print("\n  VERDICT: 5-minute intraday features %s out-of-sample noise."
      % ("CLEAR" if pcv <= 0.05 else "do NOT clear"))
