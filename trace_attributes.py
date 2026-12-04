"""What are the traces THEMSELVES like? Attributes, extremes, progression.

The user: "the traces you have distilled yourself, right? maybe some more
features will help?"

Fair. The trace definition is mine, and so far I have tested only how MANY
there are and WHEN they arrive. Each trace also carries a strike, a size, a
contract, an expiry and an ask share - and a case's traces form a SEQUENCE
that can tighten or loosen.

Every feature here is an EXTREME or a PROGRESSION across a case's traces, never
a mean - averaging is what destroyed the signal before.

  min_reach     the most aggressive strike any single trace bought, in implied
                moves. reach_w is the premium-weighted MEAN; this is the min.
  reach_trend   do later traces move CLOSER to the money? (conviction rising)
  max_prem      the single biggest trace
  prem_trend    do traces get bigger as the anchor approaches?
  conc_contract share of a case's trace premium in its single busiest contract
  n_contracts   how many distinct contracts the traces touch
  n_expiries    how many distinct expiries
  max_ask       the most one-sided single trace
  max_build     largest OI build relative to the trace's own volume
  last_reach    the reach of the LAST trace before the anchor
  front_share   share of trace premium in the nearest expiry

Max-statistic permutation over the whole set, because testing eleven features
and reporting the best is a search.
"""
import csv, math, random, statistics as st
from collections import defaultdict
from datetime import date, datetime
import numpy as np

MEAS_LO, MEAS_HI, PREM_MIN, ASK_MIN = 1, 7, 25000.0, 0.60


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def ed(x):
    """panel_parts stores expiry as YYMMDD, panel_signed as ISO. Handle both."""
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


spot_at = defaultdict(dict); bars = defaultdict(list)
oi_by = defaultdict(lambda: defaultdict(dict))
grp = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    if r["grp"] not in ("DOWN", "UP"):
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
                        iv=f(r["iv"], 0.0) or 0.0, exp=r["expiry"],
                        # panel_parts has no dte column - derive it, and do NOT
                        # swallow a bad parse (that silently voided a result
                        # on 2026-11-05)
                        dte=max((ed(r["expiry"]) - date.fromisoformat(r["date"])).days, 0)))
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i


traces = defaultdict(list)
for k, bs in bars.items():
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    anch = date.fromisoformat(k[1])
    for ts, group in by_ts.items():
        S = spot_at[k].get(ts)
        for x in group:
            if x["side"] != "P" or not S or x["K"] >= S or x["p"] < PREM_MIN:
                continue
            sp = span.get((k, x["date"]))
            if not sp or not (MEAS_LO <= sp <= MEAS_HI):
                continue
            tt = (x["a"] or 0) + (x["b"] or 0)
            if tt <= 0 or (x["a"] or 0) / tt <= ASK_MIN:
                continue
            off = False
            for y in group:
                if y["con"] == x["con"] or y["side"] != "P":
                    continue
                yt = (y["a"] or 0) + (y["b"] or 0)
                if yt > 0 and (y["b"] or 0) / yt > 0.60 and 0.4 <= y["v"] / x["v"] <= 2.5:
                    off = True; break
            if off:
                continue
            o = oi_by[k].get(x["con"], {})
            later = [d for d in o if d > x["date"]]
            if not later or o[max(later)] < o.get(x["date"], 0) + 0.5 * x["v"]:
                continue
            try:
                if ed(x["exp"]) <= anch:
                    continue
            except Exception:
                continue
            im = S * x["iv"] * math.sqrt(max(x["dte"], 1) / 365.0) if x["iv"] > 0.03 else None
            traces[k].append(dict(x, S=S, t=datetime.fromisoformat(x["ts"]),
                                  reach=((S - x["K"]) / im) if im else None,
                                  ask=(x["a"] or 0) / tt,
                                  build=(o[max(later)] - o.get(x["date"], 0)) / x["v"]))

F = {}
for k, ts in traces.items():
    if not ts:
        continue
    ts = sorted(ts, key=lambda z: z["t"])
    rr = [x["reach"] for x in ts if x["reach"] is not None]
    tot = sum(x["p"] for x in ts)
    bycon = defaultdict(float)
    for x in ts:
        bycon[x["con"]] += x["p"]
    d = dict(n=len(ts),
             max_prem=math.log(max(x["p"] for x in ts)),
             conc_contract=max(bycon.values()) / tot if tot else 0,
             n_contracts=float(len({x["con"] for x in ts})),
             n_expiries=float(len({x["exp"] for x in ts})),
             max_ask=max(x["ask"] for x in ts),
             max_build=max(x["build"] for x in ts),
             front_share=sum(x["p"] for x in ts if x["dte"] == min(y["dte"] for y in ts)) / tot if tot else 0)
    if rr:
        d["min_reach"] = min(rr)
        d["last_reach"] = ts[-1]["reach"] if ts[-1]["reach"] is not None else rr[-1]
    if len(ts) >= 3:
        n = len(ts)
        xs = list(range(n)); mx = sum(xs) / n
        ps = [math.log(x["p"]) for x in ts]
        my = sum(ps) / n
        den = sum((i - mx) ** 2 for i in xs)
        d["prem_trend"] = sum((i - mx) * (ps[i] - my) for i in xs) / den if den else 0.0
        rs = [x["reach"] for x in ts if x["reach"] is not None]
        if len(rs) >= 3:
            m2 = sum(range(len(rs))) / len(rs); my2 = sum(rs) / len(rs)
            d2 = sum((i - m2) ** 2 for i in range(len(rs)))
            d["reach_trend"] = sum((i - m2) * (rs[i] - my2) for i in range(len(rs))) / d2 if d2 else 0.0
    F[k] = d

KEYS = ["min_reach", "last_reach", "reach_trend", "max_prem", "prem_trend",
        "conc_contract", "n_contracts", "n_expiries", "max_ask", "max_build",
        "front_share"]
D = [k for k in F if grp[k] == "DOWN"]; U = [k for k in F if grp[k] == "UP"]
print("  %d cases with >=1 trace: %d DOWN / %d UP" % (len(F), len(D), len(U)))
print("  all features are EXTREMES or PROGRESSIONS across a case's traces,")
print("  never a mean\n")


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


cols = {}
for key in KEYS:
    ks = [k for k in F if key in F[k]]
    if len(ks) < 40:
        continue
    cols[key] = (np.array([F[k][key] for k in ks]),
                 np.array([1.0 if grp[k] == "DOWN" else 0.0 for k in ks]), ks)
rnd = random.Random(7); mx = []
for _ in range(2000):
    best = 0.0
    for key, (v, y, ks) in cols.items():
        sh = y.copy(); rnd.shuffle(sh)
        a = auc(v, sh)
        if a:
            best = max(best, abs(a - 0.5))
    mx.append(best)
mx = np.sort(np.array(mx))
print("  MAX-STAT null over %d features: median %.3f  95th %.3f  (as |AUC-0.5|)"
      % (len(cols), np.median(mx), np.percentile(mx, 95)))
print("  -> a feature needs AUC outside %.3f-%.3f\n"
      % (0.5 - np.percentile(mx, 95), 0.5 + np.percentile(mx, 95)))
print("    %-16s%7s%10s%12s%12s" % ("feature", "n", "AUC", "|AUC-0.5|", "max-stat p"))
res = []
for key, (v, y, ks) in cols.items():
    a = auc(v, y)
    if a is None:
        continue
    dd = abs(a - 0.5)
    p = (int((mx >= dd).sum()) + 1) / (len(mx) + 1)
    res.append((dd, a, key, len(ks), p))
for dd, a, key, n, p in sorted(res, reverse=True):
    print("    %-16s%7d%10.3f%12.3f%12.3f%s"
          % (key, n, a, dd, p, "   CLEARS" if p <= 0.05 else ""))
