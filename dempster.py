"""DEMPSTER-SHAFER over {DOWN, UP, QUIET}. Detection and direction together.

The user: "detection and direction: Dempster-Shafer".

Why it fits. Every marker in this project speaks about MAGNITUDE and is mute on
side. Probability forces that onto singletons; DS does not. A magnitude marker
puts mass on the SET {D,U} - "an event is coming, which way unknown" - and a
directional marker puts mass on a singleton. Detection is then Bel({D,U}) and
direction is the split between m({D}) and m({U}), read off ONE belief function.

And the property that matters most here: a SILENT marker contributes
IGNORANCE, mass on the full frame, not a vote for the other side. Every earlier
model imputed the median for a missing feature, which makes absent look
average. 49% of positions are a single trace and many cases have no qualifying
flow at all, so that imputation was diluting sparse markers with hundreds of
cases where nothing was ever observed.

MASS LEVELS ARE FIXED IN ADVANCE, not fitted - otherwise this is just a
differently-shaped regression. Strong evidence 0.45, moderate 0.30, weak 0.18,
with the remainder to ignorance. Stated here before any number is read.

Frame: D = down event, U = up event, Q = quiet. 2^Theta minus the empty set.
"""
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date
import numpy as np

MEAS_LO, MEAS_HI, BASE_LO, BASE_HI = 1, 7, 8, 17
PREM_MIN, ASK_MIN = 25000.0, 0.60
STRONG, MODERATE, WEAK = 0.45, 0.30, 0.18
FRAME = ("D", "U", "Q")
SETS = ["D", "U", "Q", "DU", "DQ", "UQ", "DUQ"]


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


# ---------- load the 5-minute panel: it has all three classes ----------------
spot_at = defaultdict(dict); bars = defaultdict(list)
oi_by = defaultdict(lambda: defaultdict(dict))
grp = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    if r["grp"] not in ("DOWN", "UP", "CTRL"):
        continue
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:
        continue
    grp[k] = r["grp"]; dates[k].add(r["date"])
    if r["side"] == "EQ":
        c = f(r["close"])
        if c:
            spot_at[k][r["ts"]] = c
        continue
    v, c = f(r["volume"], 0.0) or 0.0, f(r["close"], 0.0) or 0.0
    oi = f(r["open_interest"], 0.0) or 0.0
    if oi > 0:
        oi_by[k][r["contract"]][r["date"]] = oi
    if v <= 0 or c <= 0:
        continue
    bars[k].append(dict(ts=r["ts"], date=r["date"], side=r["side"], con=r["contract"],
                        K=f(r["strike"], 0.0) or 0.0, v=v, p=v * c * 100,
                        a=f(r["ask_volume"]), b=f(r["bid_volume"]),
                        iv=f(r["iv"], 0.0) or 0.0, exp=r["expiry"]))
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i

# ---------- evidence sources -------------------------------------------------
PUT, CALL = defaultdict(list), defaultdict(list)
LIFT = {}
for k, bs in bars.items():
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    anch = date.fromisoformat(k[1])
    for ts, group in by_ts.items():
        S = spot_at[k].get(ts)
        if not S:
            continue
        for x in group:
            sp = span.get((k, x["date"]))
            if not sp or not (MEAS_LO <= sp <= MEAS_HI) or x["p"] < PREM_MIN:
                continue
            tt = (x["a"] or 0) + (x["b"] or 0)
            if tt <= 0 or (x["a"] or 0) / tt <= ASK_MIN:
                continue
            try:
                dte = max((ed(x["exp"]) - date.fromisoformat(x["date"])).days, 1)
                if ed(x["exp"]) <= anch:
                    continue
            except Exception:
                continue
            o = oi_by[k].get(x["con"], {})
            later = [d for d in o if d > x["date"]]
            if not later or o[max(later)] < o.get(x["date"], 0) + 0.5 * x["v"]:
                continue
            im = S * x["iv"] * math.sqrt(dte / 365.0) if x["iv"] > 0.03 else None
            if x["side"] == "P" and x["K"] < S:
                off = any(y["con"] != x["con"] and y["side"] == "P"
                          and (y["a"] or 0) + (y["b"] or 0) > 0
                          and (y["b"] or 0) / ((y["a"] or 0) + (y["b"] or 0)) > 0.60
                          and 0.4 <= y["v"] / x["v"] <= 2.5 for y in group)
                if not off:
                    PUT[k].append(x)
            elif x["side"] == "C" and x["K"] > S and im and (x["K"] - S) / im <= 0.5:
                CALL[k].append(x)
    # within-case lifts: premium and IV, measurement span over baseline span
    m = b_ = 0.0; miv = biv = 0.0
    for x in bs:
        sp = span.get((k, x["date"]))
        if not sp:
            continue
        if MEAS_LO <= sp <= MEAS_HI:
            m += x["p"]
            if 0.03 < x["iv"] < 6:
                miv += x["p"] * x["iv"]
        elif BASE_LO <= sp <= BASE_HI:
            b_ += x["p"]
            if 0.03 < x["iv"] < 6:
                biv += x["p"] * x["iv"]
    if m > 0 and b_ > 0:
        LIFT[k] = dict(prem=math.log(m / b_),
                       iv=(miv / m) / (biv / b_) if biv > 0 and miv > 0 else None)

# ---------- mass assignment --------------------------------------------------
def squash(z):
    """evidence strength in [0,1) from a z-score, saturating - never certainty"""
    return max(0.0, min(0.95, abs(z) / 3.0))


# DORMANCY. 55% of event cases had a >=8% session INSIDE the baseline span, so
# their measurement/baseline lift is shrunk by a contaminated denominator while
# controls - screened for stillness - get a clean one. That biases detection
# AGAINST events, which is why the first run inverted (AUC 0.412).
import json as _json
_px = _json.loads(pathlib.Path("broad_daily.json").read_text()) if False else None
import json
_pxd = json.loads(open("broad_daily.json").read())
_sess = sorted({d for v in _pxd.values() for d in v})
_idx = {d: i for i, d in enumerate(_sess)}


def dormant(k, thr=8.0, lo=1, hi=17):
    sym, anch = k
    p = _pxd.get(sym) or {}
    i = _idx.get(anch)
    if i is None:
        return False
    for j in range(i - hi, i - lo + 1):
        if j < 1 or j >= len(_sess):
            continue
        d, pv = _sess[j], _sess[j - 1]
        if d in p and pv in p and p[pv] and abs(100 * (p[d] / p[pv] - 1)) >= thr:
            return False
    return True


import sys as _sys
DORM = "--dormant" in _sys.argv
CASES = [k for k in bars if k in LIFT and (dormant(k) if DORM else True)]
print("  %s\n" % ("DORMANT CASES ONLY" if DORM else "ALL CASES"))
pz = [LIFT[k]["prem"] for k in CASES]
pm, ps = st.mean(pz), st.pstdev(pz) or 1.0
iz = [LIFT[k]["iv"] for k in CASES if LIFT[k]["iv"] is not None]
im_, isd = st.mean(iz), st.pstdev(iz) or 1.0


def masses(k):
    """list of mass functions, one per evidence source. A SILENT source
    contributes nothing (pure ignorance) and is simply omitted."""
    out = []
    # 1. premium lift -> an event is coming, side unknown: mass on {D,U}
    z = (LIFT[k]["prem"] - pm) / ps
    if z > 0:
        s = squash(z) * STRONG / 0.45 * MODERATE
        out.append({canon("DU"): s, canon("DUQ"): 1 - s})
    # 2. IV lift -> same, magnitude only
    if LIFT[k]["iv"] is not None:
        z = (LIFT[k]["iv"] - im_) / isd
        if z > 0:
            s = squash(z) * MODERATE
            out.append({canon("DU"): s, canon("DUQ"): 1 - s})
    # 3. put trace present -> directional, mass on {D}; part to {D,U}
    if PUT[k]:
        n = min(len(PUT[k]), 3) / 3.0
        out.append({"D": WEAK * n, canon("DU"): MODERATE * n,
                    canon("DUQ"): 1 - WEAK * n - MODERATE * n})
    # 4. call trace present -> mass on {U}
    if CALL[k]:
        n = min(len(CALL[k]), 3) / 3.0
        out.append({"U": WEAK * n, canon("DU"): MODERATE * n,
                    canon("DUQ"): 1 - WEAK * n - MODERATE * n})
    # 5. NO trace on either wing -> weak evidence of quiet
    if not PUT[k] and not CALL[k]:
        out.append({"Q": WEAK, canon("DUQ"): 1 - WEAK})
    return out


def canon(s):
    """DUQ and DQU are the same set. Dempster's rule produced sorted keys while
    the priors used DUQ, so ignorance mass split across two focal elements -
    cosmetic only, since belief() is set-based, but it made the mass table lie."""
    return "".join(c for c in "DUQ" if c in s)


def combine(m1, m2):
    """Dempster's rule, with the conflict mass K renormalised away."""
    out, K = defaultdict(float), 0.0
    for a, va in m1.items():
        for b, vb in m2.items():
            inter = canon(set(a) & set(b))
            if inter:
                out[inter] += va * vb
            else:
                K += va * vb
    if K >= 1.0:
        return {canon("DUQ"): 1.0}
    return {k: v / (1 - K) for k, v in out.items()}


def belief(m, hyp):
    """Bel(A) = sum of mass on every subset of A"""
    return sum(v for s, v in m.items() if set(s) <= set(hyp))


rows = []
for k in CASES:
    ms = masses(k)
    if not ms:
        continue
    cur = ms[0]
    for nxt in ms[1:]:
        cur = combine(cur, nxt)
    rows.append(dict(case=k, grp=grp[k], m=cur,
                     bel_event=belief(cur, "DU"),
                     bel_down=belief(cur, "D"), bel_up=belief(cur, "U"),
                     ignorance=cur.get(canon("DUQ"), 0.0)))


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


n = {g: sum(1 for r in rows if r["grp"] == g) for g in ("DOWN", "UP", "CTRL")}
print("  %d cases   DOWN %d / UP %d / CTRL %d" % (len(rows), n["DOWN"], n["UP"], n["CTRL"]))
print("  frame {D,U,Q}, masses fixed in advance at %.2f/%.2f/%.2f, never fitted\n"
      % (STRONG, MODERATE, WEAK))
print("  MASS ASSIGNED, median by class")
print("    %-8s%10s%10s%10s%12s" % ("class", "Bel(D)", "Bel(U)", "Bel({D,U})", "ignorance"))
for g in ("DOWN", "UP", "CTRL"):
    rr = [r for r in rows if r["grp"] == g]
    if not rr:
        continue
    print("    %-8s%10.3f%10.3f%10.3f%12.3f"
          % (g, st.median([r["bel_down"] for r in rr]), st.median([r["bel_up"] for r in rr]),
             st.median([r["bel_event"] for r in rr]), st.median([r["ignorance"] for r in rr])))

ev = [r for r in rows if r["grp"] in ("DOWN", "UP")]
ct = [r for r in rows if r["grp"] == "CTRL"]
print("\n  DETECTION - Bel({D,U}) separating events from quiet")
v = np.array([r["bel_event"] for r in ev + ct])
y = np.array([1.0] * len(ev) + [0.0] * len(ct))
a = auc(v, y); lo, hi = ci(v, y)
print("    AUC %.3f   95%% CI [%.3f, %.3f]%s" % (a, lo, hi, "   SEPARATES" if lo > 0.5 else ""))

print("\n  DIRECTION - Bel(D) - Bel(U) separating DOWN from UP among events")
v2 = np.array([r["bel_down"] - r["bel_up"] for r in ev])
y2 = np.array([1.0 if r["grp"] == "DOWN" else 0.0 for r in ev])
a2 = auc(v2, y2); lo2, hi2 = ci(v2, y2, seed=9)
print("    AUC %.3f   95%% CI [%.3f, %.3f]%s" % (a2, lo2, hi2, "   SEPARATES" if lo2 > 0.5 else ""))

print("\n  WHERE THE MASS ACTUALLY WENT (all cases)")
tot = defaultdict(float)
for r in rows:
    for s_, vv in r["m"].items():
        tot[s_] += vv
T = sum(tot.values())
for s_ in sorted(tot, key=lambda z: -tot[z]):
    print("    m(%-4s) %6.1f%%" % ("{" + ",".join(s_) + "}", 100 * tot[s_] / T))
print("\n  the singletons {D} and {U} are what direction needs; {D,U} and {D,U,Q}")
print("  are magnitude and ignorance respectively.")
