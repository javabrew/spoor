"""EVERY SPOOR TEST, AT 5-MINUTE RESOLUTION ONLY.

Why 5 minutes is the one place left: at daily resolution one order is pooled
into a bar with everything else that traded, so every existence- or size-style
marker collapses onto how busy the name is (12.85x gap, spoor-trace-is-busyness).
At 5 minutes a single order is visible as itself.

WHAT THIS PANEL CAN AND CANNOT ANSWER
  panel_parts.csv has 200 DOWN and 200 UP cases and NO innocent control arm.
  So this tests DIRECTION (down vs up), not EXISTENCE (event vs nothing).
  It has no `count` column, so clip size is unavailable.

ORDER OF TESTS is the activity gate first, per iv-is-the-benchmark: if the arms
differ in busyness, nothing built on existence or size means anything until it
is matched.

Rows on or after the anchor are dropped - they are the outcome.
open_interest <= 0 is MISSING data. Blank ask/bid volume is missing, not zero.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict
import numpy as np

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_parts.csv"


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# ---- one streaming pass ----------------------------------------------------
bars = defaultdict(list)          # case -> list of put bars
act = defaultdict(float)          # case -> total pre-event option premium (both sides)
oi = defaultdict(dict)            # (case, contract) -> {date: oi}
grp, gapv = {}, {}
for r in csv.DictReader(open(PANEL)):
    if r["date"] >= r["anchor"]:                     # anchor day and after: outcome
        continue
    k = (r["sym"], r["anchor"])
    grp[k] = r["grp"]; gapv[k] = f(r["gap"], 0.0)
    if r["side"] == "EQ":
        continue
    v = f(r["volume"], 0.0) or 0.0
    c = f(r["close"], 0.0) or 0.0
    if v > 0 and c > 0:
        act[k] += v * c * 100
    o = f(r["open_interest"], 0.0) or 0.0
    if o > 0:
        oi[(k, r["contract"])][r["date"]] = o
    if r["side"] != "P" or v <= 0 or c <= 0:
        continue
    bars[k].append((r["ts"], r["date"], r["contract"], v, c,
                    f(r["ask_volume"]), f(r["bid_volume"]), f(r["strike"], 0.0)))

CASES = sorted(grp)
DOWN = [k for k in CASES if grp[k] == "DOWN"]
UP = [k for k in CASES if grp[k] == "UP"]
print("  %s   %d cases: %d DOWN / %d UP   (no innocent arm -> DIRECTION only)\n"
      % (PANEL, len(CASES), len(DOWN), len(UP)))


def bootratio(A, B, g, n=4000, seed=3):
    rnd = random.Random(seed); out = []
    for _ in range(n):
        a = st.median([g[A[rnd.randrange(len(A))]] for _ in A])
        b = st.median([g[B[rnd.randrange(len(B))]] for _ in B])
        out.append(a / max(b, 1e-9))
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


# ============ STEP 0 - THE ACTIVITY GATE ====================================
print("  STEP 0 - ACTIVITY GATE (run first; everything else depends on it)")
print("  median total pre-event option premium per case, both sides\n")
for nm, ks in (("DOWN", DOWN), ("UP", UP)):
    print("    %-6s $%s" % (nm, f"{int(st.median([act[k] for k in ks])):,}"))
rat = st.median([act[k] for k in DOWN]) / max(st.median([act[k] for k in UP]), 1e-9)
lo, hi = bootratio(DOWN, UP, act)
print("\n    DOWN / UP ratio %.2fx   95%% CI [%.2f, %.2f]" % (rat, lo, hi))
print("    %s" % ("ARMS ARE COMPARABLE - CI spans 1" if lo <= 1 <= hi else
                  "ARMS DIFFER - every size/existence marker must be matched"))

# octile bands on activity, used by every later step
pool = sorted(act[k] for k in CASES)
cuts = [pool[int(q * len(pool) / 8)] for q in range(1, 8)]
band = lambda v: sum(1 for c in cuts if v >= c)


def matched(ks_a, ks_b, fn, n=4000, seed=11):
    """activity-stratified difference in fn between two arms, with a CI"""
    strata = []
    for b in range(8):
        A = [k for k in ks_a if band(act[k]) == b]
        B = [k for k in ks_b if band(act[k]) == b]
        if len(A) >= 5 and len(B) >= 5:
            strata.append((A, B, len(A)))
    if not strata:
        return None
    pt = sum(w * (fn(A) - fn(B)) for A, B, w in strata) / sum(w for _, _, w in strata)
    rnd = random.Random(seed); bs = []
    for _ in range(n):
        num = den = 0.0
        for A, B, w in strata:
            a = [A[rnd.randrange(len(A))] for _ in A]
            b = [B[rnd.randrange(len(B))] for _ in B]
            num += w * (fn(a) - fn(b)); den += w
        bs.append(num / den)
    bs.sort()
    return pt, bs[int(.025 * n)], bs[int(.975 * n)], len(strata)


# ============ STEP 1 - EXISTENCE MARKER AT 5 MINUTES ========================
# A qualifying ORDER, not a qualifying day: one 5-minute bar, bought at the ask,
# >= $5k, in a contract whose open interest builds by the next session.
FLOOR = 5000.0
fired = {}
for k, bs in bars.items():
    hit = False
    for ts, d, con, v, c, a, b, K in bs:
        if a is None or b is None or (a + b) <= 0:
            continue
        if a / (a + b) < 0.65 or v * c * 100 < FLOOR:
            continue
        o = oi.get((k, con), {})
        nd = sorted(x for x in o if x > d)
        if not nd or o[nd[0]] - o.get(d, 0) <= 0:
            continue
        hit = True; break
    fired[k] = hit
rfn = lambda ks: sum(1 for k in ks if fired.get(k)) / len(ks)
print("\n\n  STEP 1 - EXISTENCE MARKER on single 5-minute ORDERS")
print("  (one bar, ask share >=65%%, >=$%s, OI builds next session)\n" % f"{int(FLOOR):,}")
print("    DOWN %.0f%%    UP %.0f%%    raw difference %+.0f pt"
      % (100 * rfn(DOWN), 100 * rfn(UP), 100 * (rfn(DOWN) - rfn(UP))))
m = matched(DOWN, UP, rfn)
if m:
    print("    activity-matched  %+.0f pt   95%% CI [%+.0f, %+.0f] pt   (%d strata)"
          % (100 * m[0], 100 * m[1], 100 * m[2], m[3]))
    print("    %s" % ("SURVIVES matching" if m[1] > 0 else "does NOT survive matching"))

# ============ build the intraday feature set ================================
feat = {}
for k, bs in bars.items():
    byts = defaultdict(float); byts_a = defaultdict(float); byts_b = defaultdict(float)
    tot = 0.0; av = bv = 0.0; prem_max = 0.0
    for ts, d, con, v, c, a, b, K in bs:
        byts[ts] += v; tot += v
        prem_max = max(prem_max, v * c * 100)
        if a is not None and b is not None:
            byts_a[ts] += a; byts_b[ts] += b; av += a; bv += b
    if tot <= 0 or len(byts) < 5:
        continue
    ordered = sorted(byts.values(), reverse=True)
    top = max(byts, key=byts.get)
    ta, tb = byts_a[top], byts_b[top]
    last = max(d for _, d, *_ in bs)
    lb = sorted({ts for ts, d, *_ in bs if d == last})
    lateset = set(lb[-12:])
    feat[k] = dict(
        burst=ordered[0] / tot,
        conc=sum(ordered[:3]) / tot,
        late=sum(v for ts, d, con, v, *_ in bs if ts in lateset) / tot,
        asksh=(av / (av + bv)) if av + bv else 0.5,
        topask=((ta / (ta + tb)) if ta + tb else 0.5) - ((av / (av + bv)) if av + bv else 0.5),
        nbars=float(len(byts)),
        maxprem=prem_max,
        activity=act[k])

rows = [dict(feat[k], case=k, down=(grp[k] == "DOWN")) for k in sorted(feat)]
y = np.array([1.0 if r["down"] else 0.0 for r in rows])
NAME = [r["case"][0] for r in rows]
INTRA = ["burst", "conc", "late", "asksh", "topask", "nbars", "maxprem"]
HEAVY = {"nbars", "maxprem", "activity"}
rnd = random.Random(42)
for i, r in enumerate(rows):
    d = float(y[i])
    r["p_perfect"] = d; r["p_strong"] = d + rnd.gauss(0, 0.55)
    r["p_none"] = rnd.gauss(0, 1.0)


def design(keys):
    X = np.array([[math.log1p(max(r[k], 0.0)) if k in HEAVY else float(r[k])
                   for k in keys] for r in rows])
    X = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
    return np.hstack([X, np.ones((len(X), 1))])


def lfit(X, t, iters=1500, lr=0.6, l2=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        g = X.T @ (1 / (1 + np.exp(-np.clip(X @ w, -30, 30))) - t) / len(X)
        g[:-1] += l2 * w[:-1]; w -= lr * g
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
    n1 = t.sum(); return (r[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(t) - n1))


def ceil_(X, t):
    return auc(X @ lfit(X, t), t)


def cv_auc(X, t, folds=5, seed=7):
    g = sorted(set(NAME)); random.Random(seed).shuffle(g)
    bk = {n: i % folds for i, n in enumerate(g)}
    fo = np.array([bk[n] for n in NAME]); s = np.empty(len(t))
    for kk in range(folds):
        tr, te = fo != kk, fo == kk
        if t[tr].sum() in (0, tr.sum()):
            s[te] = 0.0; continue
        s[te] = X[te] @ lfit(X[tr], t[tr])
    return auc(s, t)


print("\n\n  STEP 2 - CEILING on 5-minute-only features, %d cases" % len(rows))
print("  single-feature in-sample AUC (0.5 = nothing; >0.5 means DOWN)\n")
for k in INTRA + ["activity"]:
    print("    %-10s%8.3f" % (k, auc(np.array([float(r[k]) for r in rows]), y)))

Xi = design(INTRA)
rp = random.Random(5); sh = y.copy(); null = []
for _ in range(400):
    rp.shuffle(sh); null.append(ceil_(Xi, sh))
null = np.sort(np.array(null))
print("\n  noise floor, same %d features, labels shuffled 400x: median %.3f  95th %.3f"
      % (len(INTRA), null[200], null[380]))
print("\n  harness check - plant as an extra feature")
for p in ("p_perfect", "p_strong", "p_none"):
    Xp = design(INTRA + [p])
    print("    %-10s in-sample %.3f   cross-validated %.3f" % (p, ceil_(Xp, y), cv_auc(Xp, y)))

a = ceil_(Xi, y); cv = cv_auc(Xi, y)
pv = (int((null >= a).sum()) + 1) / (len(null) + 1)
print("\n    intraday features   in-sample %.3f  (p=%.3f)   cross-validated %.3f"
      % (a, pv, cv))

# the residual test the rule demands: does anything beat ACTIVITY ALONE?
Xa = design(["activity"]); Xb = design(["activity"] + INTRA)
print("\n  RESIDUAL TEST - do the intraday features add anything beyond busyness?")
print("    activity alone            in-sample %.3f   cross-validated %.3f"
      % (ceil_(Xa, y), cv_auc(Xa, y)))
print("    activity + intraday       in-sample %.3f   cross-validated %.3f"
      % (ceil_(Xb, y), cv_auc(Xb, y)))

# ============ STEP 3 - BUILD-SIGNING, the one off-axis marker ===============
# ask share OF THE OI BUILD, puts only. A ratio, so busyness cancels by
# construction - this is the marker the activity confound cannot reach.
bsg = {}
for k, bs in bars.items():
    num = den = 0.0
    for ts, d, con, v, c, a, b, K in bs:
        if a is None or b is None or (a + b) <= 0:
            continue
        o = oi.get((k, con), {})
        nd = sorted(x for x in o if x > d)
        if not nd or o[nd[0]] - o.get(d, 0) <= 0:   # only BUILDING contracts
            continue
        num += a; den += a + b
    if den > 0:
        bsg[k] = num / den
kk = [k for k in sorted(bsg) if grp[k] in ("DOWN", "UP")]
print("\n\n  STEP 3 - BUILD-SIGNING at 5 minutes (ask share OF the OI build, puts)")
print("  a ratio, so the activity confound cannot produce it\n")
print("    %d of %d cases have a building put contract" % (len(kk), len(CASES)))
for nm, ks in (("DOWN", [k for k in kk if grp[k] == "DOWN"]),
               ("UP", [k for k in kk if grp[k] == "UP"])):
    print("    %-6s median ask share of build %.3f   (n=%d)"
          % (nm, st.median([bsg[k] for k in ks]), len(ks)))
sv = np.array([bsg[k] for k in kk]); sy = np.array([1.0 if grp[k] == "DOWN" else 0.0 for k in kk])
abs_ = auc(sv, sy)
rb = random.Random(17); nn = []
shy = sy.copy()
for _ in range(2000):
    rb.shuffle(shy); nn.append(auc(sv, shy))
nn = np.sort(np.array(nn))
p3 = (int((np.abs(nn - .5) >= abs(abs_ - .5)).sum()) + 1) / (len(nn) + 1)
print("\n    AUC %.3f  (0.5 = no information)   permuted two-sided p = %.3f" % (abs_, p3))
mf = matched([k for k in kk if grp[k] == "DOWN"], [k for k in kk if grp[k] == "UP"],
             lambda ks: st.median([bsg[k] for k in ks]))
if mf:
    print("    activity-matched DOWN-UP difference %+.3f  95%% CI [%+.3f, %+.3f]"
          % (mf[0], mf[1], mf[2]))
    print("    %s" % ("SURVIVES" if (mf[1] > 0 or mf[2] < 0) else "does NOT survive"))

# ============ STEP 4 - THE FILTER, as a confusion matrix ====================
# Fitted freely to the answer AND thresholded on the answer: the ceiling for a
# filter. Reported beside the same filter built from ACTIVITY ALONE, because
# that is what it has to beat.
def at_n(X, t, n):
    s = X @ lfit(X, t)
    fr = s >= np.sort(s)[-n]
    return int(fr.sum()), int((fr & (t == 1)).sum())


nP = int(y.sum()); tot = len(rows)
print("\n\n  STEP 4 - BEST CHEATING FILTER, DOWN as positives")
print("  %d cases, %d DOWN -> firing at random is right %.0f%% of the time\n"
      % (tot, nP, 100 * nP / tot))
print("    fires   true  false  precision   intraday   activity-only   noise 95th")
rs = random.Random(9)
for n in (20, 40, 80, 120, nP):
    if n > tot:
        continue
    nf, tp = at_n(Xi, y, n)
    _, tpa = at_n(Xa, y, n)
    nn = []
    sh2 = y.copy()
    for _ in range(100):
        rs.shuffle(sh2); nn.append(at_n(Xi, sh2, n)[1] / n)
    nn = np.sort(np.array(nn))
    print("    %5d  %5d  %5d     %5.1f%%     %5.1f%%          %5.1f%%        %5.1f%%"
          % (nf, tp, nf - tp, 100 * tp / nf, 100 * tp / nf, 100 * tpa / nf, 100 * nn[95]))
print("\n  'activity-only' is the SAME procedure using nothing but total premium.")
print("  if the intraday column does not beat it, 5-minute structure adds nothing.")
