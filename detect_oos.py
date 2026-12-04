"""How clean is the 0.731? A TEMPORAL holdout, not just cross-validation.

The user: "detection with hindsight or without?"

CV grouped by company protects the WEIGHTS but not the FEATURE CHOICE -
iv_near and clip_near came out of a 105-feature sweep on this same sample. A
time split is stronger: fit on the early period, score the late one once.

It still does not remove feature-selection hindsight (the features were picked
knowing the whole sample), so this is a floor on how clean the number is, not a
clean number. Reported alongside the permuted null for the same split.
"""
import csv, math, random, statistics as st
from collections import defaultdict
import numpy as np

SPLIT = "2026-01-01"
MEAS_LO, MEAS_HI = 1, 10
BASE_LO, BASE_HI = 11, 20
ivw = defaultdict(lambda: [0.0, 0.0]); clip = defaultdict(lambda: [0.0, 0])
prem = defaultdict(lambda: defaultdict(float)); grp = {}
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c, iv = float(r["volume"] or 0), float(r["close"] or 0), float(r["iv"] or 0)
    except ValueError:
        continue
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100; prem[k][sb] += p
    if MEAS_LO <= sb <= MEAS_HI:
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
        clip[k][0] += p; clip[k][1] += 1

F = {}
for k in grp:
    if ivw[k][1] <= 0 or clip[k][1] == 0:
        continue
    F[k] = (ivw[k][0] / ivw[k][1], math.log1p(clip[k][0] / clip[k][1]))


def auc(s, t):
    o = np.argsort(s, kind="mergesort"); rk = np.empty(len(s)); rk[o] = np.arange(1, len(s) + 1)
    ss = s[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = t.sum()
    if n1 == 0 or n1 == len(t):
        return None
    return (rk[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(t) - n1))


def fit(X, t, iters=2500, lr=0.6, l2=1e-3):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        g = X.T @ (1 / (1 + np.exp(-np.clip(X @ w, -30, 30))) - t) / len(X)
        g[:-1] += l2 * w[:-1]; w -= lr * g
    return w


def run(label, negs):
    ks = [k for k in F if grp[k] == "AMBUSH_DOWN" or grp[k] in negs]
    tr = [k for k in ks if k[1] < SPLIT]
    te = [k for k in ks if k[1] >= SPLIT]
    if min(len(tr), len(te)) < 30:
        print("    %s: too few" % label); return

    def dz(kk, mu=None, sd=None):
        X = np.array([list(F[k]) for k in kk])
        if mu is None:
            mu, sd = X.mean(0), np.where(X.std(0) == 0, 1, X.std(0))
        return np.hstack([(X - mu) / sd, np.ones((len(X), 1))]), mu, sd

    Xtr, mu, sd = dz(tr)
    Xte, _, _ = dz(te, mu, sd)
    ytr = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in tr])
    yte = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in te])
    w = fit(Xtr, ytr)
    a_in = auc(Xtr @ w, ytr); a_oos = auc(Xte @ w, yte)
    rnd = random.Random(7); sh = yte.copy(); nn = []
    for _ in range(2000):
        rnd.shuffle(sh); nn.append(auc(Xte @ w, sh))
    nn = np.sort(np.array(nn))
    p = (int((nn >= a_oos).sum()) + 1) / (len(nn) + 1)
    print("    %-26s train %d (%d ev) -> test %d (%d ev)"
          % (label, len(tr), int(ytr.sum()), len(te), int(yte.sum())))
    print("      in-sample on TRAIN        %.3f" % a_in)
    print("      SEALED later period       %.3f   permuted 95th %.3f   p = %.3f"
          % (a_oos, np.percentile(nn, 95), p))


print("  TEMPORAL HOLDOUT: fit on anchors before %s, score the rest ONCE" % SPLIT)
print("  features iv_near + clip_near, spans %d..%d\n" % (MEAS_LO, MEAS_HI))
run("DOWN vs INNOCENT", ("CTRL",))
run("DOWN vs MIXTURE", ("AMBUSH_UP", "CTRL"))
print("\n  for reference: company-grouped CV on the full sample gave 0.818 / 0.731")
