"""CEILING TEST v3 - the validated harness, with a stable noise floor and the
out-of-sample number beside the in-sample ceiling.

v1 was void: +-1 weights meant a PERFECT plant scored only 0.727 while pure
noise scored 0.586, above the 0.551 it reported as the real-feature ceiling.
v2 fixed the fitting (real logistic weights, standardised features) and
validated against plants. v3 adds what v2 left shaky:
  - 400 shuffles instead of 60, so the floor and the p-value are stable
  - 5-fold cross-validated AUC, because the in-sample ceiling only says
    "a signal could exist", never "it generalises"
"""
import math, random, statistics as st
import numpy as np
exec(open("theme_mine.py").read().split("THEMES = (")[0])

case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]:
        case[t["case"]] = t
rows = [dict(v, down=(gap[v["case"]] <= -10)) for v in case.values()]
rnd = random.Random(42)
for r in rows:
    d = 1.0 if r["down"] else 0.0
    r["p_perfect"] = d
    r["p_strong"]  = d + rnd.gauss(0, 0.55)
    r["p_weak"]    = d + rnd.gauss(0, 1.9)
    r["p_none"]    = rnd.gauss(0, 1.0)

REAL  = ["prem", "clip", "cnt", "ask", "iv", "prior", "otm", "dte", "sb"]
HEAVY = {"prem", "clip", "cnt"}
y = np.array([1.0 if r["down"] else 0.0 for r in rows])
NAME = [r["case"][0] for r in rows]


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
    # average ranks over ties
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
    # grouped by NAME so the same company cannot sit in both halves
    g = sorted(set(NAME)); random.Random(seed).shuffle(g)
    bk = {n: i % folds for i, n in enumerate(g)}
    f = np.array([bk[n] for n in NAME]); s = np.empty(len(t))
    for k in range(folds):
        tr, te = f != k, f == k
        s[te] = X[te] @ fit(X[tr], t[tr])
    return auc(s, t)


print("  %d cases, %d DOWN (%.0f%%), %d features, weights fitted freely\n"
      % (len(rows), int(y.sum()), 100 * y.mean(), len(REAL)))

Xr = design(REAL)
rp = random.Random(5); sh = y.copy(); null = []
for _ in range(400):
    rp.shuffle(sh); null.append(ceil_(Xr, sh))
null = np.sort(np.array(null))
print("  NOISE FLOOR - same 9 features, same fitting, labels shuffled 400x")
print("    median %.3f   75th %.3f   95th %.3f   99th %.3f   max %.3f"
      % (null[200], null[300], null[380], null[396], null[-1]))
print("    an in-sample ceiling is only informative ABOVE %.3f\n" % null[380])

print("  POSITIVE CONTROLS - plant added as a 10th feature")
c = {p: ceil_(design(REAL + [p]), y) for p in
     ("p_perfect", "p_strong", "p_weak", "p_none")}
for p in ("p_perfect", "p_strong", "p_weak", "p_none"):
    print("    %-10s in-sample %.3f    cross-validated %.3f"
          % (p, c[p], cv_auc(design(REAL + [p]), y)))
ok = c["p_perfect"] >= 0.99 and c["p_strong"] >= 0.80 and c["p_weak"] > c["p_none"]
print("\n  HARNESS %s   (p_perfect %.3f needs >=0.99; v1 gave 0.727)"
      % ("VALIDATED" if ok else "BROKEN", c["p_perfect"]))
if not ok:
    raise SystemExit

a = ceil_(Xr, y); cv = cv_auc(Xr, y)
p = (int((null >= a).sum()) + 1) / (len(null) + 1)
print("\n  REAL FORWARD FEATURES")
print("    in-sample ceiling   %.3f   (floor median %.3f, 95th %.3f)  p = %.3f"
      % (a, null[200], null[380], p))
print("    cross-validated     %.3f   grouped by company, 5 folds" % cv)
print("\n  fitted weights, standardised, + means toward DOWN")
w = fit(Xr, y)
for k, wi in sorted(zip(REAL, w[:-1]), key=lambda t: -abs(t[1])):
    print("    %-8s%+8.3f" % (k, wi))
