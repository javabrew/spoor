"""THE O/S RATIO: option dollar volume divided by STOCK dollar volume.

From the search page the user shared: "the ratio of option dollar-volume to
underlying stock dollar-volume. When this ratio spikes quietly on a low-volume
consolidation day, it indicates speculative leverage is being deployed before
the equity market reacts."

This is the one idea on that page we have never tested, and it is the right
shape for our specific problem. Everything that failed today failed because
option activity is a NAME TRAIT - busy names gap more, 12.85x apart between
arms. O/S divides option activity by the stock's own activity, so the name's
size cancels in the numerator and denominator at once. It is a different
normalisation from the within-case ramp: the ramp controls for the name's own
HISTORY, O/S controls for the name's CURRENT equity turnover.

Both are computed, plus the combination.
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
eqd = json.loads(pathlib.Path("data/equity_daily.json").read_text())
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


def eq_dollars(sym, anchor, lo, hi):
    s = eqd.get(sym)
    if not s:
        return None
    a = date.fromisoformat(anchor); vals = []
    for d, row in s.items():
        if not isinstance(row, list) or len(row) < 2 or not row[0] or not row[1]:
            continue
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            continue
        if lo <= (a - dd).days <= hi:
            vals.append(row[0] * row[1])
    return st.median(vals) if len(vals) >= 3 else None


F = {}
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or ivw[k][1] <= 0 or clip[k][1] == 0:
        continue
    sym, anch = k
    eq_near = eq_dollars(sym, anch, 1, 5)          # stock turnover, same window
    eq_base = eq_dollars(sym, anch, BASE_LO, 30)
    if not eq_near or not eq_base:
        continue
    op_near = st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)])
    F[k] = dict(
        iv_near=ivw[k][0] / ivw[k][1],
        clip_near=math.log1p(clip[k][0] / clip[k][1]),
        ramp1=min(d.get(1, 0.0) / bm, 1e4),
        os_near=math.log(max(op_near, 1.0) / eq_near),        # the O/S ratio
        os_base=math.log(max(bm, 1.0) / eq_base),
        os_ramp=math.log(max(op_near, 1.0) / eq_near) - math.log(max(bm, 1.0) / eq_base),
        eq_ramp=math.log(eq_near / eq_base))                  # is the STOCK busy?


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

    print("\n  %s   %d events / %d others   (n=%d with equity data)"
          % (label, int(y.sum()), int(len(y) - y.sum()), len(ks)))
    print("    SINGLE FEATURES, cross-validated")
    for j in ("os_near", "os_ramp", "os_base", "eq_ramp", "iv_near", "ramp1", "clip_near"):
        print("      %-12s in-sample %.3f   CV %.3f"
              % (j, auc(np.array([F[k][j] for k in ks]), y), cv([j], y)))
    print("    MODELS")
    for keys, nm in ((["iv_near", "clip_near"], "iv + clip (yesterday's best)"),
                     (["os_near"], "O/S alone"),
                     (["iv_near", "os_near"], "iv + O/S"),
                     (["iv_near", "clip_near", "os_near"], "iv + clip + O/S"),
                     (["iv_near", "clip_near", "os_near", "os_ramp", "ramp1"], "all five")):
        X = design(keys)
        print("      %-30s in-sample %.3f   CV %.3f"
              % (nm, auc(X @ fit(X, y), y), cv(keys, y)))


run("DOWN vs INNOCENT", ("CTRL",))
run("DOWN vs MIXTURE (UP+CTRL)", ("AMBUSH_UP", "CTRL"))
