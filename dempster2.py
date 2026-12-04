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


def canon(s):
    """DUQ and DQU name the same set; canonical order keeps focal elements
    from splitting across two keys."""
    return "".join(c for c in "DUQ" if c in s)


def belief(m, hyp):
    """Bel(A) = total mass on subsets of A."""
    return sum(v for s, v in m.items() if set(s) <= set(hyp))


def squash(z):
    return max(0.0, min(0.95, abs(z) / 3.0))


# ---------- PER-TRACE MASS. No case-level aggregate anywhere. --------------
# The user: "Because you are using averages and aggregates, and we were not
# smart enough to see the informed." Both true. dempster.py used premium lift
# and IV lift - case-level ratios of sums - for two of its four sources. That
# is a regression in DS notation.
#
# The proper formulation: EACH TRACE IS ITS OWN EVIDENCE SOURCE, with mass set
# by ITS OWN attributes, and Dempster's rule combines them explicitly. A case
# with one emphatic trace and twenty weak ones then differs from a case with
# the average of those - which is the whole point.
#
# And it yields a quantity probability has no analogue for: CONFLICT MASS K,
# how much the evidence inside a case contradicts itself. One actor should
# leave consistent evidence; a crowd should leave contradictory evidence.
import sys as _sys
DORM = "--dormant" in _sys.argv
CASES = [k for k in bars if (dormant(k) if DORM else True)]
print("  %s" % ("DORMANT CASES ONLY" if DORM else "ALL CASES"))


def trace_mass(x, S, wing):
    """mass for ONE trace, from ITS OWN attributes - never a case average.
    Strength rises with dollars, with ask dominance, and with the strike
    sitting INSIDE the implied move (an informed buyer sizes the move; a
    hedger buys a fixed percentage out)."""
    tt = (x["a"] or 0) + (x["b"] or 0)
    ask = (x["a"] or 0) / tt if tt else 0.5
    dollars = min(math.log1p(x["p"]) / math.log1p(2_000_000.0), 1.0)
    aggress = max(0.0, (ask - 0.60) / 0.40)
    try:
        dte = max((ed(x["exp"]) - date.fromisoformat(x["date"])).days, 1)
    except Exception:
        dte = 30
    im = S * x["iv"] * math.sqrt(dte / 365.0) if x["iv"] > 0.03 else None
    inside = 0.5
    if im:
        reach = abs(x["K"] - S) / im
        inside = max(0.0, min(1.0, 1.0 - reach))      # 1 = at the money
    strength = (dollars * 0.5 + aggress * 0.3 + inside * 0.2)
    s_dir = STRONG * strength
    s_mag = MODERATE * strength
    rest = 1.0 - s_dir - s_mag
    if rest < 0.05:
        s_dir, s_mag, rest = s_dir * 0.9, s_mag * 0.9, 1 - 0.9 * (s_dir + s_mag)
    return {wing: s_dir, canon("DU"): s_mag, canon("DUQ"): rest}


def combine_k(m1, m2):
    """Dempster's rule, returning the combined masses AND the conflict K."""
    out, K = defaultdict(float), 0.0
    for a, va in m1.items():
        for b, vb in m2.items():
            inter = canon(set(a) & set(b))
            if inter:
                out[inter] += va * vb
            else:
                K += va * vb
    if K >= 0.999:
        return {canon("DUQ"): 1.0}, K
    return {k: v / (1 - K) for k, v in out.items()}, K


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



rows = []
for k in CASES:
    evid = []
    for x in PUT[k]:
        S = spot_at[k].get(x["ts"])
        if S:
            evid.append(trace_mass(x, S, "D"))
    for x in CALL[k]:
        S = spot_at[k].get(x["ts"])
        if S:
            evid.append(trace_mass(x, S, "U"))
    if not evid:
        rows.append(dict(case=k, grp=grp[k], n=0, bel_down=0.0, bel_up=0.0,
                         bel_event=0.0, ign=1.0, conflict=0.0))
        continue
    cur, ks = evid[0], []
    for nxt in evid[1:]:
        cur, K = combine_k(cur, nxt)
        ks.append(K)
    rows.append(dict(case=k, grp=grp[k], n=len(evid),
                     bel_down=belief(cur, "D"), bel_up=belief(cur, "U"),
                     bel_event=belief(cur, "DU"), ign=cur.get(canon("DUQ"), 0.0),
                     conflict=(st.mean(ks) if ks else 0.0)))

n = {g: sum(1 for r in rows if r["grp"] == g) for g in ("DOWN", "UP", "CTRL")}
print("  %d cases  DOWN %d / UP %d / CTRL %d   evidence = INDIVIDUAL TRACES\n"
      % (len(rows), n["DOWN"], n["UP"], n["CTRL"]))
print("  %-8s%7s%10s%10s%12s%11s%11s"
      % ("class", "n ev", "Bel(D)", "Bel(U)", "Bel({D,U})", "ignorance", "CONFLICT"))
for g in ("DOWN", "UP", "CTRL"):
    rr = [r for r in rows if r["grp"] == g]
    if not rr:
        continue
    print("  %-8s%7.1f%10.3f%10.3f%12.3f%11.3f%11.3f"
          % (g, st.median([r["n"] for r in rr]),
             st.median([r["bel_down"] for r in rr]), st.median([r["bel_up"] for r in rr]),
             st.median([r["bel_event"] for r in rr]), st.median([r["ign"] for r in rr]),
             st.median([r["conflict"] for r in rr])))

ev = [r for r in rows if r["grp"] in ("DOWN", "UP") and r["n"] > 0]
ct = [r for r in rows if r["grp"] == "CTRL" and r["n"] > 0]
print("\n  DIRECTION  Bel(D) - Bel(U), events only, cases with >=1 trace")
v2 = np.array([r["bel_down"] - r["bel_up"] for r in ev])
y2 = np.array([1.0 if r["grp"] == "DOWN" else 0.0 for r in ev])
a2 = auc(v2, y2); lo2, hi2 = ci(v2, y2, seed=9)
print("    n=%d   AUC %.3f   95%% CI [%.3f, %.3f]%s"
      % (len(ev), a2, lo2, hi2, "   SEPARATES" if lo2 > 0.5 else ""))

print("\n  CONFLICT - does consistent evidence mark the informed?")
print("  (one actor should leave agreeing traces; a crowd should disagree)")
for lab, pool, pos in (("DOWN vs UP", ev, lambda r: r["grp"] == "DOWN"),
                       ("event vs CTRL", ev + ct, lambda r: r["grp"] != "CTRL")):
    vv = np.array([r["conflict"] for r in pool])
    yy = np.array([1.0 if pos(r) else 0.0 for r in pool])
    a = auc(vv, yy)
    if a is None:
        continue
    lo, hi = ci(vv, yy, seed=21)
    print("    %-16s AUC %.3f  95%% CI [%.3f, %.3f]%s"
          % (lab, a, lo, hi, "   SEPARATES" if (lo > 0.5 or hi < 0.5) else ""))

low = [r for r in ev if r["n"] >= 2 and r["conflict"] <= 0.15]
hi_ = [r for r in ev if r["n"] >= 2 and r["conflict"] > 0.15]
if len(low) >= 10 and len(hi_) >= 10:
    print("\n    LOW-conflict cases (>=2 traces, K<=0.15): %d, %.0f%% DOWN"
          % (len(low), 100 * sum(1 for r in low if r["grp"] == "DOWN") / len(low)))
    print("    HIGH-conflict cases:                      %d, %.0f%% DOWN"
          % (len(hi_), 100 * sum(1 for r in hi_ if r["grp"] == "DOWN") / len(hi_)))
    vv = np.array([r["bel_down"] - r["bel_up"] for r in low])
    yy = np.array([1.0 if r["grp"] == "DOWN" else 0.0 for r in low])
    a = auc(vv, yy)
    if a:
        lo, hi = ci(vv, yy, seed=33)
        print("    direction WITHIN low-conflict cases: AUC %.3f  [%.3f, %.3f]%s"
              % (a, lo, hi, "   SEPARATES" if lo > 0.5 else ""))
