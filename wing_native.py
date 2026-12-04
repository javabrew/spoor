"""UP-NATIVE features: each wing judged against ITS OWN background.

The user, 2026-11-05: "The features we worked with are designed for DOWN. UP
needs different criteria."

Correct, and it is the one structural objection to the direction nulls that has
not been answered. The put wing's background is protective BUYING by holders;
the call wing's is covered SELLING plus retail speculation (wing-asymmetry). So
"calls bought at the ask" is not the mirror of "puts bought at the ask" - a
call ask share of 55% might be extraordinary for a name whose covered writers
normally hold it at 35%, while the same 55% on the put side is unremarkable.

CONSTRUCTION: compute every quantity SEPARATELY PER WING, each as a deviation
from THAT NAME'S OWN baseline for THAT WING, then difference the wings. A tilt
is then "calls are more unusual than puts for this name", which is what an
informed UP bet should look like and what no previous feature measured.

Tested on AMBUSH_DOWN vs AMBUSH_UP: both arms events, both earnings-free.
"""
import csv, math, random, statistics as st
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
W = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))   # case->wing->win->metric
grp = {}
agg = defaultdict(lambda: defaultdict(lambda: {"p": 0.0, "a": 0.0, "t": 0.0,
                                               "otm": 0.0, "dte": 0.0, "n": 0,
                                               "bld": 0.0, "iv": 0.0}))
oiseq = defaultdict(lambda: defaultdict(dict))
for r in csv.DictReader(open("panel_signed.csv")):
    sd = r["side"]
    if sd not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S, dte = float(r["strike"] or 0), float(r["spot"] or 0), float(r["dte"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        iv = float(r["iv"] or 0); oi = float(r["open_interest"] or 0)
    except ValueError:
        continue
    if oi > 0:
        oiseq[k][r["contract"]][sb] = oi
    if v <= 0 or c <= 0 or S <= 0:
        continue
    win = "near" if sb <= NEAR else ("base" if BASE_LO <= sb <= BASE_HI else None)
    if win is None:
        continue
    p = v * c * 100
    d = agg[k][(sd, win)]
    d["p"] += p; d["a"] += a; d["t"] += a + b; d["n"] += 1
    # OTM distance in the direction the wing pays
    d["otm"] += p * ((1 - K / S) if sd == "P" else (K / S - 1))
    d["dte"] += p * dte
    if 0.03 < iv < 6:
        d["iv"] += p * iv

F = {}
for k, byw in agg.items():
    if grp[k] not in ("AMBUSH_DOWN", "AMBUSH_UP"):
        continue
    need = [("P", "near"), ("P", "base"), ("C", "near"), ("C", "base")]
    if not all(byw[q]["p"] > 0 and byw[q]["t"] > 0 for q in need):
        continue
    f = {}
    for sd, nm in (("P", "put"), ("C", "call")):
        n_, b_ = byw[(sd, "near")], byw[(sd, "base")]
        # ask share, as a DEVIATION from this wing's own background
        f[nm + "_ask_ramp"] = n_["a"] / n_["t"] - b_["a"] / b_["t"]
        f[nm + "_ask_near"] = n_["a"] / n_["t"]
        # premium, clip size, reach and tenor, each vs the SAME wing's baseline
        f[nm + "_prem_ramp"] = math.log(n_["p"] / b_["p"])
        f[nm + "_clip_ramp"] = math.log((n_["p"] / n_["n"]) / (b_["p"] / b_["n"]))
        f[nm + "_otm_ramp"] = n_["otm"] / n_["p"] - b_["otm"] / b_["p"]
        f[nm + "_dte_ramp"] = math.log(max(n_["dte"] / n_["p"], 1) / max(b_["dte"] / b_["p"], 1))
        f[nm + "_iv_ramp"] = (n_["iv"] / n_["p"]) - (b_["iv"] / b_["p"])
    # THE TILTS: is the call wing more unusual than the put wing, for this name?
    for s in ("ask_ramp", "prem_ramp", "clip_ramp", "otm_ramp", "dte_ramp", "iv_ramp"):
        f["tilt_" + s] = f["call_" + s] - f["put_" + s]
    F[k] = f

ks = sorted(F)
y = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in ks])
NAME = [k[0] for k in ks]
TILT = [j for j in F[ks[0]] if j.startswith("tilt_")]
WINGS = [j for j in F[ks[0]] if not j.startswith("tilt_")]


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


def design(keys):
    X = np.array([[F[k][j] for j in keys] for k in ks])
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    X = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
    return np.hstack([X, np.ones((len(X), 1))])


def fit(X, t, iters=2500, lr=0.6, l2=1e-3):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        g = X.T @ (1 / (1 + np.exp(-np.clip(X @ w, -30, 30))) - t) / len(X)
        g[:-1] += l2 * w[:-1]; w -= lr * g
    return w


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


print("  AMBUSH_DOWN vs AMBUSH_UP, per-wing features vs each wing's OWN baseline")
print("  %d DOWN / %d UP   (%d cases with both wings in both windows)\n"
      % (int(y.sum()), int(len(y) - y.sum()), len(ks)))
print("  THE TILTS - is the CALL wing more unusual than the PUT wing for this name?")
print("  (>0.5 means the tilt points toward DOWN, <0.5 toward UP)")
print("    %-18s%12s%10s" % ("feature", "in-sample", "CV"))
res = []
for j in TILT:
    a = auc(np.array([F[k][j] for k in ks]), y)
    res.append((abs(a - 0.5), a, j))
    print("    %-18s%12.3f%10.3f" % (j, a, cv([j], y)))
print("\n  EACH WING SEPARATELY, vs its own background")
for j in sorted(WINGS):
    a = auc(np.array([F[k][j] for k in ks]), y)
    print("    %-18s%12.3f%10.3f" % (j, a, cv([j], y)))

print("\n  MODELS")
for keys, nm in ((TILT, "all 6 tilts"), (WINGS, "all 14 wing features"),
                 (TILT + WINGS, "ALL 20, full cheat")):
    X = design(keys)
    print("    %-24s in-sample %.3f   CV %.3f" % (nm, auc(X @ fit(X, y), y), cv(keys, y)))

Xa = design(TILT + WINGS)
rp = random.Random(11); sh = y.copy(); nn = []
for _ in range(400):
    rp.shuffle(sh); nn.append(auc(Xa @ fit(Xa, sh), sh))
nn = np.sort(np.array(nn))
a = auc(Xa @ fit(Xa, y), y)
print("\n  PERMUTED null for the full-cheat model: median %.3f  95th %.3f"
      % (nn[200], nn[380]))
print("    full cheat %.3f  ->  p = %.3f"
      % (a, (int((nn >= a).sum()) + 1) / (len(nn) + 1)))
res.sort(reverse=True)
print("\n  best single tilt: %s  AUC %.3f" % (res[0][2], res[0][1]))
