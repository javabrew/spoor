"""Do the two nearly-independent signals combine?

The user pointed at the literature on detecting weak signals. The standard
remedy is to combine several weakly-correlated ones. Among our features that
is possible exactly once: iv_near and ramp1 are only r = 0.28 apart, while
everything else clusters at 0.79-0.80 ({clip, activity} and {ramp, path}).

The 102-feature sweep found a ceiling of 0.703, no better than iv_near alone -
but 102 freely-fitted weights on 279 cases overfits, and the honest CV number
was never computed for the specific 2-feature pair. Tested here properly:
cross-validated, grouped by company, with a permuted null.
"""
import csv, math, random, statistics as st
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
prem = defaultdict(lambda: defaultdict(float)); grp = {}
ivw = defaultdict(lambda: [0.0, 0.0]); clip = defaultdict(lambda: [0.0, 0])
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
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100; prem[k][sb] += p
    if sb <= NEAR:
        iv = float(r["iv"] or 0)
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
        clip[k][0] += p; clip[k][1] += 1

F = {}
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or ivw[k][1] <= 0 or clip[k][1] == 0:
        continue
    F[k] = dict(iv_near=ivw[k][0] / ivw[k][1],
                ramp1=min(d.get(1, 0.0) / bm, 1e4),
                clip_near=math.log1p(clip[k][0] / clip[k][1]),
                activity=math.log1p(sum(d.values())))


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
    y = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in ks])
    NAME = [k[0] for k in ks]

    def design(keys):
        X = np.array([[F[k][j] for j in keys] for k in ks])
        X = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
        return np.hstack([X, np.ones((len(X), 1))])

    def cv(keys, t):
        X = design(keys)
        g = sorted(set(NAME)); random.Random(7).shuffle(g)
        bk = {n: i % 5 for i, n in enumerate(g)}
        fo = np.array([bk[n] for n in NAME]); s = np.empty(len(t))
        for kk in range(5):
            tr, te = fo != kk, fo == kk
            if t[tr].sum() in (0, tr.sum()):
                s[te] = 0.0; continue
            s[te] = X[te] @ fit(X[tr], t[tr])
        return auc(s, t)

    print("\n  %s   %d events / %d others" % (label, int(y.sum()), int(len(y) - y.sum())))
    print("    %-26s%12s%14s" % ("model", "in-sample", "cross-val"))
    sets = [(["iv_near"], "iv_near alone"), (["ramp1"], "ramp1 alone"),
            (["iv_near", "ramp1"], "iv_near + ramp1"),
            (["iv_near", "ramp1", "clip_near"], "+ clip_near"),
            (["iv_near", "ramp1", "clip_near", "activity"], "+ activity")]
    best = {}
    for keys, nm in sets:
        X = design(keys)
        a_in = auc(X @ fit(X, y), y); a_cv = cv(keys, y)
        best[nm] = a_cv
        print("    %-26s%12.3f%14.3f" % (nm, a_in, a_cv))
    # permuted CV null for the 2-feature pair
    rp = random.Random(11); sh = y.copy(); nn = []
    for _ in range(150):
        rp.shuffle(sh)
        if sh.sum() in (0, len(sh)):
            continue
        nn.append(cv(["iv_near", "ramp1"], sh))
    nn = np.sort(np.array(nn))
    pair = best["iv_near + ramp1"]
    p = (int((nn >= pair).sum()) + 1) / (len(nn) + 1)
    print("    permuted CV null for the pair: median %.3f  95th %.3f  -> p = %.3f"
          % (nn[len(nn) // 2], nn[int(.95 * len(nn))], p))


run("DOWN vs INNOCENT", ("CTRL",))
run("DOWN vs MIXTURE (UP+CTRL)", ("AMBUSH_UP", "CTRL"))
