"""IS THERE A DIRECTIONAL SPOOR? DOWN vs UP only. No innocent arm.

The user, 2026-11-05: "If it isn't a direction it is not our spoor. Also
earnings have high IV almost by definition and high IV have higher
concentration of spoors. We know all that."

Both correct, and they invalidate the yes I just gave. Detecting that an event
is coming is not detecting informed trading - informed means knowing the SIDE.
And IV cannot be the answer: an event is an event, so IV is elevated before UP
moves too. Any model whose power comes from IV is answering "something is
coming", which we have known since iv-is-the-benchmark.

So: AMBUSH_DOWN vs AMBUSH_UP. Both arms are events. Both are earnings-free by
the 8-K rule. IV, activity and event-likelihood are therefore held roughly
constant by construction, and the ONLY thing left to find is side.

Everything is thrown at it: all features, free in-sample fitting, AND the
cross-validated number, AND a permuted null.
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
eqd = json.loads(pathlib.Path("data/equity_daily.json").read_text())
prem = defaultdict(lambda: defaultdict(float)); grp = {}
wing = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))   # side->[prem,ask,tot]
ivw = defaultdict(lambda: [0.0, 0.0]); clip = defaultdict(lambda: [0.0, 0])
mny = defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S = float(r["strike"] or 0), float(r["spot"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
    except ValueError:
        continue
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100; prem[k][sb] += p
    if sb <= NEAR:
        w = wing[k][r["side"]]
        w[0] += p; w[1] += a; w[2] += a + b
        iv = float(r["iv"] or 0)
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
        clip[k][0] += p; clip[k][1] += 1
        if S > 0:
            mny[k][0] += p * (1 - K / S); mny[k][1] += p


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
    if grp[k] not in ("AMBUSH_DOWN", "AMBUSH_UP"):
        continue
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or ivw[k][1] <= 0 or clip[k][1] == 0 or mny[k][1] <= 0:
        continue
    P, C = wing[k]["P"], wing[k]["C"]
    if P[2] <= 0 or C[2] <= 0 or (P[0] + C[0]) <= 0:
        continue
    en = eq_dollars(k[0], k[1], 1, 5); eb = eq_dollars(k[0], k[1], BASE_LO, 30)
    op = st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)])
    F[k] = dict(
        # the directional candidates - everything that has a SIDE in it
        put_share=P[0] / (P[0] + C[0]),
        put_ask=P[1] / P[2],
        call_ask=C[1] / C[2],
        ask_tilt=P[1] / P[2] - C[1] / C[2],
        mny_vw=mny[k][0] / mny[k][1],
        put_clip=math.log1p(P[0] / max(clip[k][1], 1)),
        # the magnitude features, included so the fit can use them if they help
        iv_near=ivw[k][0] / ivw[k][1],
        clip_near=math.log1p(clip[k][0] / clip[k][1]),
        ramp1=min(d.get(1, 0.0) / bm, 1e4),
        os_near=math.log(max(op, 1.0) / en) if en else 0.0,
        eq_ramp=math.log(en / eb) if (en and eb) else 0.0)

ks = sorted(F)
y = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in ks])
NAME = [k[0] for k in ks]
DIR = ["put_share", "put_ask", "call_ask", "ask_tilt", "mny_vw", "put_clip"]
MAG = ["iv_near", "clip_near", "ramp1", "os_near", "eq_ramp"]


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


print("  AMBUSH_DOWN vs AMBUSH_UP - both arms are events, both earnings-free")
print("  %d DOWN / %d UP   IV and event-likelihood held constant by construction\n"
      % (int(y.sum()), int(len(y) - y.sum())))
print("  SINGLE FEATURES (0.5 = no directional information)")
print("    %-14s%12s%10s" % ("feature", "in-sample", "CV"))
for j in DIR + MAG:
    tag = "  <- has a SIDE" if j in DIR else ""
    print("    %-14s%12.3f%10.3f%s" % (j, auc(np.array([F[k][j] for k in ks]), y), cv([j], y), tag))

print("\n  MODELS, fitted freely to the answer")
for keys, nm in ((DIR, "all 6 directional"), (MAG, "all 5 magnitude"),
                 (DIR + MAG, "ALL 11, full cheat")):
    X = design(keys)
    print("    %-24s in-sample %.3f   CV %.3f" % (nm, auc(X @ fit(X, y), y), cv(keys, y)))

Xa = design(DIR + MAG)
rp = random.Random(11); sh = y.copy(); nn = []
for _ in range(400):
    rp.shuffle(sh)
    nn.append(auc(Xa @ fit(Xa, sh), sh))
nn = np.sort(np.array(nn))
a = auc(Xa @ fit(Xa, y), y)
p = (int((nn >= a).sum()) + 1) / (len(nn) + 1)
print("\n  PERMUTED null for the full-cheat model, 400x:")
print("    median %.3f   95th %.3f   max %.3f" % (nn[200], nn[380], nn[-1]))
print("    full cheat %.3f  ->  p = %.3f" % (a, p))
print("\n  VERDICT: a directional spoor is %s"
      % ("PRESENT" if p <= 0.05 else "NOT DETECTABLE, even with full hindsight"))
