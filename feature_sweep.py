"""SYSTEMATIC FEATURE SWEEP - generated, not hand-picked.

The user, 2026-11-05: "the feature set was constructed manually by intuition,
maybe there are more hidden features/properties."

Each case is a 4-D object - contracts x strikes x expiries x sessions (median
15 / 10 / 2 / 20) - and every feature so far collapsed it to one scalar by
intuition. Here the features are ENUMERATED along those dimensions instead.

RULES, all learned the hard way today:
  - one row per (stock, event)                       feedback-one-stock-per-event
  - pre-event rows only, sessions_before >= 1        feedback-drop-anchor-day-rows
  - open_interest <= 0 is MISSING                    oi-zeros-are-missing
  - every feature is a RATIO, SHARE or WITHIN-CASE multiple, never a dollar
    level, so busyness cannot produce it             spoor-trace-is-busyness
  - the honest threshold is the MAX-STAT permutation over the whole feature
    set, not the per-feature p                       search-noise-floor
  - `activity` is carried as a benchmark column: a feature only counts if it
    beats it                                         iv-is-the-benchmark

THE BAR: to be tradeable we need FPR <= 3.6% at 55% recall, i.e. AUC ~0.85.
The best hand-built marker is 0.66. So this sweep is looking for a large
effect, not a marginal one.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 3
PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


rowsby = defaultdict(list); grp = {}
for r in csv.DictReader(open(PANEL)):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    v, c = f(r["volume"], 0.0), f(r["close"], 0.0)
    if not v or not c or v <= 0 or c <= 0:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    oi = f(r["open_interest"], 0.0)
    rowsby[k].append(dict(
        sb=sb, side=r["side"], con=r["contract"], exp=r["expiry"],
        K=f(r["strike"], 0.0), S=f(r["spot"], 0.0), dte=f(r["dte"], 0.0),
        v=v, c=c, p=v * c * 100, vw=f(r["vwap"], c),
        a=f(r["ask_volume"], 0.0) or 0.0, b=f(r["bid_volume"], 0.0) or 0.0,
        oi=(oi if oi and oi > 0 else None), iv=f(r["iv"], 0.0) or 0.0))


def hhi(xs):
    t = sum(xs)
    return sum((x / t) ** 2 for x in xs) if t > 0 else 0.0


def safe(n, d, cap=1e4):
    if d is None or d <= 0:
        return None
    return min(n / d, cap)


FEAT = {}
for k, rs in rowsby.items():
    near = [x for x in rs if x["sb"] <= NEAR]
    base = [x for x in rs if BASE_LO <= x["sb"] <= BASE_HI]
    if not near or not base:
        continue
    F = {}
    bp = st.median([sum(x["p"] for x in rs if x["sb"] == s)
                    for s in range(BASE_LO, BASE_HI + 1)])
    F["activity"] = sum(x["p"] for x in rs)          # benchmark column only

    def agg(sel, tag):
        """every statistic that is a share, ratio or concentration"""
        if not sel:
            return
        P = sum(x["p"] for x in sel); V = sum(x["v"] for x in sel)
        A = sum(x["a"] for x in sel); B = sum(x["b"] for x in sel)
        F["ask_" + tag] = safe(A, A + B)
        F["put_" + tag] = safe(sum(x["p"] for x in sel if x["side"] == "P"), P)
        # concentration along each dimension
        for dim, key in (("strike", lambda x: x["K"]), ("exp", lambda x: x["exp"]),
                         ("con", lambda x: x["con"]), ("sess", lambda x: x["sb"])):
            g = defaultdict(float)
            for x in sel:
                g[key(x)] += x["p"]
            F["hhi_%s_%s" % (dim, tag)] = hhi(list(g.values()))
            F["n_%s_%s" % (dim, tag)] = float(len(g))
        # top-slice shares
        ps = sorted((x["p"] for x in sel), reverse=True)
        F["top1_" + tag] = safe(ps[0], P)
        F["top3_" + tag] = safe(sum(ps[:3]), P)
        # premium-weighted descriptors
        if P > 0:
            F["mny_" + tag] = sum(x["p"] * (1 - x["K"] / x["S"])
                                  for x in sel if x["S"] > 0) / P
            F["dte_" + tag] = sum(x["p"] * x["dte"] for x in sel) / P
            F["iv_" + tag] = sum(x["p"] * x["iv"] for x in sel) / P
            # strike distance in IMPLIED MOVES, not percent (reach_w)
            rr = [x["p"] * ((x["S"] - x["K"]) / (x["S"] * x["iv"] * math.sqrt(max(x["dte"], 1) / 365)))
                  for x in sel if x["S"] > 0 and x["iv"] > 0.03]
            if rr:
                F["reach_" + tag] = sum(rr) / P
            # vwap pressure: traded above or below the close
            F["vwap_" + tag] = sum(x["p"] * (x["vw"] - x["c"]) / x["c"] for x in sel) / P
        F["clip_" + tag] = safe(P, len(sel))         # premium per contract-day
        F["vol_per_con_" + tag] = safe(V, len({x["con"] for x in sel}))

    agg(near, "near"); agg(base, "base")
    for sd, tag in (("P", "put"), ("C", "call")):
        agg([x for x in near if x["side"] == sd], tag)

    # ---- within-case ratios: near vs that case's own baseline --------------
    for key in list(F):
        if key.endswith("_near") and key[:-5] + "_base" in F:
            n_, b_ = F[key], F[key[:-5] + "_base"]
            if n_ is not None and b_ not in (None, 0):
                F["R_" + key[:-5]] = min(n_ / b_, 1e4) if b_ > 0 else None
    # the ramp itself, at several lags
    for lag in (1, 2, 3, 5):
        F["ramp%d" % lag] = safe(st.median([sum(x["p"] for x in rs if x["sb"] == s)
                                            for s in range(1, lag + 1)]), bp)
    # ---- dimensions no scalar captured -----------------------------------
    bcons = {x["con"] for x in base}
    F["repeat"] = safe(sum(x["p"] for x in near if x["con"] in bcons),
                       sum(x["p"] for x in near))
    F["virgin_oi"] = safe(sum(x["p"] for x in near if x["oi"] is None or x["oi"] == 0),
                          sum(x["p"] for x in near))
    bld = defaultdict(dict)
    for x in rs:
        if x["oi"] is not None:
            bld[x["con"]][x["sb"]] = x["oi"]
    nb = 0.0
    for x in near:
        o = bld.get(x["con"], {})
        if x["sb"] - 1 in o and x["sb"] in o and o[x["sb"] - 1] > o[x["sb"]]:
            nb += x["p"]
    F["build_share"] = safe(nb, sum(x["p"] for x in near))
    # shape of the path: slope of log premium over sessions 10..1
    ys = [math.log1p(sum(x["p"] for x in rs if x["sb"] == s)) for s in range(10, 0, -1)]
    mx = sum(range(10)) / 10.0; my = sum(ys) / 10.0
    den = sum((i - mx) ** 2 for i in range(10))
    F["path_slope"] = sum((i - mx) * (ys[i] - my) for i in range(10)) / den if den else 0.0
    # IV term slope and put skew within the near window
    fr = [x for x in near if x["iv"] > 0.03]
    if len(fr) > 3:
        d1 = [x for x in fr if x["dte"] <= st.median([y["dte"] for y in fr])]
        d2 = [x for x in fr if x["dte"] > st.median([y["dte"] for y in fr])]
        if d1 and d2:
            F["iv_term"] = st.median([x["iv"] for x in d1]) - st.median([x["iv"] for x in d2])
        o1 = [x for x in fr if x["side"] == "P" and x["S"] > 0 and x["K"] / x["S"] < 0.93]
        o2 = [x for x in fr if x["side"] == "P" and x["S"] > 0 and 0.97 <= x["K"] / x["S"] <= 1.03]
        if o1 and o2:
            F["iv_skew"] = st.median([x["iv"] for x in o1]) - st.median([x["iv"] for x in o2])
    FEAT[k] = F

KEYS = sorted({kk for F in FEAT.values() for kk in F} - {"activity"})
cases = [k for k in FEAT if grp[k] in ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")]
print("  %s   %d cases   %d generated features" % (PANEL, len(cases), len(KEYS)))
print("  %s\n" % ", ".join("%s %d" % (g, sum(1 for k in cases if grp[k] == g))
                           for g in ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")))


def auc(sv, yv):
    o = np.argsort(sv, kind="mergesort"); rk = np.empty(len(sv)); rk[o] = np.arange(1, len(sv) + 1)
    ss = sv[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = yv.sum()
    if n1 == 0 or n1 == len(yv):
        return None
    return (rk[yv == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(yv) - n1))


def run(label, negs):
    ks = [k for k in cases if grp[k] == "AMBUSH_DOWN" or grp[k] in negs]
    y = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in ks])
    cols = {}
    for key in KEYS + ["activity"]:
        vals = [FEAT[k].get(key) for k in ks]
        ok = [i for i, v in enumerate(vals) if v is not None and not math.isnan(v)]
        if len(ok) < 0.7 * len(ks):
            continue
        med = st.median([vals[i] for i in ok])
        cols[key] = np.array([vals[i] if (vals[i] is not None and not math.isnan(vals[i]))
                              else med for i in range(len(ks))])
    res = []
    for key, sv in cols.items():
        a = auc(sv, y)
        if a is not None:
            res.append((abs(a - 0.5), a, key))
    res.sort(reverse=True)
    # MAX-STAT permutation: the largest |AUC-0.5| any feature reaches on noise
    rnd = random.Random(7); sh = y.copy(); mx = []
    for _ in range(600):
        rnd.shuffle(sh)
        mx.append(max(abs(auc(sv, sh) - 0.5) for sv in cols.values()))
    mx = np.sort(np.array(mx))
    print("\n  %s   %d events vs %d others   %d features scored"
          % (label, int(y.sum()), int(len(y) - y.sum()), len(cols)))
    print("    MAX-STAT null (best of %d features on shuffled labels, 600x):" % len(cols))
    print("      median %.3f   95th %.3f   99th %.3f  (as |AUC-0.5|)"
          % (mx[300], mx[570], mx[594]))
    print("      -> a feature needs AUC outside %.3f-%.3f to mean anything"
          % (0.5 - mx[570], 0.5 + mx[570]))
    abench = auc(cols["activity"], y) if "activity" in cols else None
    print("      activity benchmark AUC %.3f" % abench if abench else "")
    print("\n    %-22s%9s%12s%10s" % ("feature", "AUC", "|AUC-0.5|", "max-stat p"))
    for d, a, key in res[:14]:
        p = (int((mx >= d).sum()) + 1) / (len(mx) + 1)
        print("    %-22s%9.3f%12.3f%10.3f%s"
              % (key, a, d, p, "  <- CLEARS" if p <= 0.05 else ""))
    return res, mx


run("DOWN vs INNOCENT only", ("CTRL",))
run("DOWN vs MIXTURE (UP+CTRL)", ("AMBUSH_UP", "CTRL"))
