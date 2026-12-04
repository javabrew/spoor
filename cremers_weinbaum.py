"""CREMERS & WEINBAUM: deviations from put-call parity.

The user: "Test Cremers & Weinbaum then" - after I was caught appealing to
"the literature" when what I meant was a Google AI summary the user had
themselves pasted. This is the one named, real paper in my notes with a
directional prediction we have never tested.

Construction, as published (JFQA 2010), NOT as I would have designed it:

    for each matched (strike, expiry) PAIR holding both a call and a put,
        spread_i = IV(call_i) - IV(put_i)
    VS = open-interest-weighted mean of spread_i

Under put-call parity with no frictions the two implied vols are equal. A gap
means demand is pressing one side. Their finding: stocks whose CALLS are
relatively expensive (VS > 0) outperform those whose PUTS are relatively
expensive (VS < 0).

PREDICTION HERE, stated before running: VS < 0 (puts expensive) precedes DOWN.
Also tested is dVS, the change from the baseline span to the measurement span,
which the paper finds informative in its own right.

WHY IT IS A DIFFERENT KIND OF TEST. Every one of our 24 direction nulls
measured FLOW - who traded, how much, at which side of the quote. This
measures PRICE. A dealer who has absorbed informed demand marks that strike up
whether or not we can see the trade, so the signal survives in the quote even
when the print is invisible to us. It is also directional by construction
rather than by our interpretation.

Spans per spoor-vocabulary: measurement 1..7, baseline 8..17.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict
import numpy as np

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"
MEAS_LO, MEAS_HI, BASE_LO, BASE_HI = 1, 7, 8, 17


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# (case, span, expiry, strike) -> {side: (iv, oi)}
pair = defaultdict(dict)
grp = {}
for r in csv.DictReader(open(PANEL)):
    sd = r["side"]
    if sd not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < MEAS_LO or sb > BASE_HI:
        continue
    iv = f(r["iv"], 0.0) or 0.0
    if not (0.03 < iv < 6):
        continue
    oi = f(r["open_interest"], 0.0) or 0.0
    K = f(r["strike"], 0.0) or 0.0
    S = f(r["spot"], 0.0) or 0.0
    if K <= 0 or S <= 0:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    pair[(k, sb, r["expiry"], K)][sd] = (iv, oi, S)

# collapse to one VS per (case, span)
vs_span = defaultdict(list)
npairs = defaultdict(int)
for (k, sb, exp, K), d in pair.items():
    if "C" not in d or "P" not in d:
        continue
    ivc, oic, S = d["C"]
    ivp, oip, _ = d["P"]
    # the paper weights by open interest; require some to avoid stale strikes
    w = min(oic, oip)
    if w <= 0:
        continue
    # near-the-money pairs only: parity deviations at deep strikes are noise
    if not (0.80 <= K / S <= 1.20):
        continue
    vs_span[(k, sb)].append((ivc - ivp, w))
    npairs[k] += 1

F = {}
for k in set(kk for kk, _ in vs_span):
    def agg(lo, hi):
        num = den = 0.0
        for sb in range(lo, hi + 1):
            for sp, w in vs_span.get((k, sb), []):
                num += sp * w; den += w
        return (num / den) if den > 0 else None
    m, b = agg(MEAS_LO, MEAS_HI), agg(BASE_LO, BASE_HI)
    if m is None:
        continue
    F[k] = dict(vs=m, dvs=(m - b) if b is not None else None, n=npairs[k])

ARMS = {"AMBUSH_DOWN": "DOWN", "AMBUSH_UP": "UP", "DOWN": "DOWN", "UP": "UP"}
ev = [k for k in F if grp[k] in ARMS]
if not ev:
    raise SystemExit("  no event cases in %s" % PANEL)
print("  %s" % PANEL)
print("  %d cases with a matched put/call pair near the money" % len(ev))
print("  median matched pairs per case: %d\n" % st.median([F[k]["n"] for k in ev]))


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


def ci(v, y, seed=5, nb=4000):
    rnd = random.Random(seed); bs = []
    for _ in range(nb):
        ix = np.array([rnd.randrange(len(v)) for _ in range(len(v))])
        if 0 < y[ix].sum() < len(ix):
            a = auc(v[ix], y[ix])
            if a:
                bs.append(a)
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


print("  VOLATILITY SPREAD by outcome   (VS = IV_call - IV_put, OI-weighted)")
print("    %-10s%8s%14s%14s" % ("outcome", "n", "median VS", "median dVS"))
for out in ("DOWN", "UP"):
    ks = [k for k in ev if ARMS[grp[k]] == out]
    dv = [F[k]["dvs"] for k in ks if F[k]["dvs"] is not None]
    print("    %-10s%8d%14.4f%14.4f"
          % (out, len(ks), st.median([F[k]["vs"] for k in ks]),
             st.median(dv) if dv else float("nan")))

print("\n  THE PREDICTION: VS < 0 (puts expensive) precedes DOWN")
print("  so AUC for DOWN should be BELOW 0.5 on VS\n")
for key, lab in (("vs", "volatility spread"), ("dvs", "change in VS")):
    ks = [k for k in ev if F[k].get(key) is not None]
    if len(ks) < 40:
        continue
    v = np.array([F[k][key] for k in ks])
    y = np.array([1.0 if ARMS[grp[k]] == "DOWN" else 0.0 for k in ks])
    a = auc(v, y); lo, hi = ci(v, y, seed=hash(key) % 997)
    sign = "AS PREDICTED" if a < 0.5 else "WRONG SIGN"
    sig = "   SEPARATES" if (lo > 0.5 or hi < 0.5) else ""
    print("    %-20s n=%d  AUC %.3f  95%% CI [%.3f, %.3f]   %s%s"
          % (lab, len(ks), a, lo, hi, sign, sig))
