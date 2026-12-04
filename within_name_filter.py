"""ABSOLUTE IV was the stage-1 filter. How much of it was tautology?

The user: "what else then? You used IV as a filter later."

Correct. The two-stage filter used ABSOLUTE iv_near, and absolute IV separates
events from controls largely BY CONSTRUCTION - the control arm was selected for
the absence of a big move, and volatile names are the ones that have big moves
([[control-arm-not-independent]]).

The non-tautological version is the WITHIN-NAME lift: is IV high relative to
THIS name's own baseline? Event cases sit at ~1.05, controls at ~1.00
(relative_iv.py). That has never been used as a filter.

This measures how much discriminating power survives the switch, for IV and
for every other feature that has one, by computing each BOTH ways:
    absolute   the level in the measurement span
    lift       that level divided by the SAME case's own baseline span
Spans: measurement 1..7, baseline 8..17 (spoor-vocabulary).
"""
import csv, math, random, statistics as st
from collections import defaultdict
import numpy as np

MEAS_LO, MEAS_HI, BASE_LO, BASE_HI = 1, 7, 8, 17
agg = defaultdict(lambda: defaultdict(lambda: {"p": 0.0, "iv": 0.0, "n": 0,
                                               "v": 0.0, "a": 0.0, "t": 0.0}))
grp = {}
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    try:
        sb = int(r["sessions_before"])
        v, c, iv = float(r["volume"] or 0), float(r["close"] or 0), float(r["iv"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
    except ValueError:
        continue
    win = "meas" if MEAS_LO <= sb <= MEAS_HI else ("base" if BASE_LO <= sb <= BASE_HI else None)
    if win is None or v <= 0 or c <= 0:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    d = agg[k][win]; p = v * c * 100
    d["p"] += p; d["v"] += v; d["n"] += 1; d["a"] += a; d["t"] += a + b
    if 0.03 < iv < 6:
        d["iv"] += p * iv

F = {}
for k, w in agg.items():
    m, b = w["meas"], w["base"]
    if m["p"] <= 0 or b["p"] <= 0 or m["n"] == 0 or b["n"] == 0:
        continue
    f = {}
    f["iv_abs"] = m["iv"] / m["p"]
    f["iv_lift"] = (m["iv"] / m["p"]) / (b["iv"] / b["p"]) if b["iv"] > 0 else None
    f["prem_abs"] = math.log(m["p"])
    f["prem_lift"] = math.log(m["p"] / b["p"])
    f["clip_abs"] = math.log(m["p"] / m["n"])
    f["clip_lift"] = math.log((m["p"] / m["n"]) / (b["p"] / b["n"]))
    f["ask_abs"] = (m["a"] / m["t"]) if m["t"] > 0 else None
    f["ask_lift"] = ((m["a"] / m["t"]) - (b["a"] / b["t"])) if (m["t"] > 0 and b["t"] > 0) else None
    F[k] = f

EV = [k for k in F if grp[k] in ("AMBUSH_DOWN", "AMBUSH_UP")]
CT = [k for k in F if grp[k] == "CTRL"]
print("  %d event cases vs %d control cases\n" % (len(EV), len(CT)))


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
    return (rk[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(t) - n1))


def score(key):
    ks = [k for k in EV + CT if F[k].get(key) is not None]
    v = np.array([F[k][key] for k in ks])
    y = np.array([1.0 if grp[k] in ("AMBUSH_DOWN", "AMBUSH_UP") else 0.0 for k in ks])
    a = auc(v, y)
    rnd = random.Random(5); bs = []
    for _ in range(3000):
        ix = np.array([rnd.randrange(len(v)) for _ in range(len(v))])
        if 0 < y[ix].sum() < len(ix):
            bs.append(auc(v[ix], y[ix]))
    bs.sort()
    return a, bs[int(.025 * len(bs))], bs[int(.975 * len(bs))], len(ks)


print("  EVENT vs CONTROL, each feature computed BOTH ways")
print("    %-10s%22s%22s%12s" % ("feature", "ABSOLUTE (tautological)", "LIFT vs own baseline", "power lost"))
for base in ("iv", "prem", "clip", "ask"):
    a1, l1, h1, n1 = score(base + "_abs")
    a2, l2, h2, n2 = score(base + "_lift")
    d1, d2 = abs(a1 - 0.5), abs(a2 - 0.5)
    print("    %-10s%10.3f [%.3f,%.3f]%10.3f [%.3f,%.3f]%11.0f%%"
          % (base, a1, l1, h1, a2, l2, h2, 100 * (1 - d2 / d1) if d1 > 0 else 0))

print("\n  READING IT")
print("    'absolute' compares LEVELS between names, so it inherits the control")
print("    arm's selection for quietness. 'lift' asks whether the case rose")
print("    above ITS OWN baseline, which that selection cannot manufacture -")
print("    a quiet name sitting quietly scores 1.0, not low.")
