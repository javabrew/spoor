"""THE EARNINGS TEST on unselected cases: the precision bar, and the trace.

Two questions, on the 249 EARN5 cases just collected (116 DOWN / 133 UP), one
per company, NO gap filter - median move 4.1% against the 12.9% of the
gap-selected pool every earlier earnings number came from.

(1) THE BAR. The user: "we need best precision on earnings due to high IV
    (already priced in)." So price the put a bearish bet would buy at span 1
    and take its realised payoff at intrinsic on the anchor. Breakeven
    precision p* = 1 / E[mult | DOWN], because a miss loses the whole debit.
    Strike distance is SWEPT - 8% OTM was calibrated on a 13%-move population
    and would be a straw man here.

(2) THE TRACE. Does the five-clause 5-minute trace separate DOWN from UP on
    these cases, and does it still do so on the ones never seen before?
"""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date

MEAS_LO, MEAS_HI, PREM_MIN, ASK_MIN = 1, 7, 25000.0, 0.60


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


spot_at = defaultdict(dict); bars = defaultdict(list)
oi_by = defaultdict(lambda: defaultdict(dict))
grp = {}; gap = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    g = r["grp"]
    if g not in ("EARN5_DOWN", "EARN5_UP"):
        continue
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:
        continue
    grp[k] = g; gap[k] = f(r["gap"], 0.0); dates[k].add(r["date"])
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
    bars[k].append(dict(ts=r["ts"], date=r["date"], side=r["side"],
                        con=r["contract"], K=f(r["strike"], 0.0) or 0.0,
                        v=v, px=c, p=v * c * 100,
                        a=f(r["ask_volume"]), b=f(r["bid_volume"]),
                        exp=r["expiry"]))
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


DN = [k for k in bars if grp[k] == "EARN5_DOWN"]
UP = [k for k in bars if grp[k] == "EARN5_UP"]
print("  %d earnings cases: %d DOWN / %d UP   median |gap| %.1f%%\n"
      % (len(bars), len(DN), len(UP),
         st.median([abs(gap[k]) for k in bars])))

# ---------- (1) the precision bar, strike distance swept ------------------
print("  (1) THE BAR - realised payoff of a put bought at span 1, exit at")
print("      intrinsic on the anchor. A miss loses 100%% of the debit.\n")
print("    %-10s%7s%11s%11s%9s%9s%14s"
      % ("OTM target", "n DOWN", "median", "MEAN", ">=2x", ">=5x", "breakeven p*"))
for tgt in (0.00, 0.02, 0.04, 0.08, 0.12):
    ms = []
    for k in DN:
        anch = date.fromisoformat(k[1])
        best = None
        for x in bars[k]:
            if x["side"] != "P" or span.get((k, x["date"])) != 1:
                continue
            S = spot_at[k].get(x["ts"])
            if not S or x["px"] <= 0 or x["K"] > S * 1.02:
                continue
            try:
                if ed(x["exp"]) <= anch:
                    continue
            except Exception:
                continue
            d = abs((1 - x["K"] / S) - tgt)
            if best is None or d < best[0]:
                best = (d, x, S)
        if best:
            _, x, S = best
            ms.append(max(x["K"] - S * (1 + gap[k] / 100.0), 0.0) / x["px"])
    if len(ms) < 20:
        print("    %-10.0f%%  too few priceable" % (100 * tgt)); continue
    E = st.mean(ms)
    print("    %-10s%7d%10.2fx%10.2fx%9d%9d%13.0f%%"
          % ("%.0f%%" % (100 * tgt), len(ms), st.median(ms), E,
             sum(1 for x in ms if x >= 2), sum(1 for x in ms if x >= 5),
             100 / E if E > 0 else 999))
print("\n      base rate of DOWN in this pool: %.0f%%" % (100 * len(DN) / len(bars)))
print("      (gap-selected pool gave p* = 31%% because its median move was 12.9%%)")

# ---------- (2) the trace ------------------------------------------------
traces = defaultdict(list)
for k, bs in bars.items():
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    for ts, group in by_ts.items():
        S = spot_at[k].get(ts)
        for x in group:
            if x["side"] != "P":
                continue
            sp = span.get((k, x["date"]))
            if not sp or not (MEAS_LO <= sp <= MEAS_HI):
                continue
            if not S or x["K"] >= S or x["p"] < PREM_MIN:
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
            traces[k].append(x)

OPP = defaultdict(int)
for k, bs in bars.items():
    for x in bs:
        sp = span.get((k, x["date"]))
        if x["side"] == "P" and sp and MEAS_LO <= sp <= MEAS_HI \
           and (x["a"] or 0) + (x["b"] or 0) > 0:
            OPP[k] += 1
rate = lambda ks: sum(1 for k in ks if traces[k]) / len(ks) if ks else 0.0


def matched(A, B, nb=6000, seed=11):
    allk = A + B
    q = sorted(OPP[k] for k in allk)
    cuts = [q[int(x * len(q))] for x in (.25, .5, .75)]
    bnd = lambda k: sum(1 for c in cuts if OPP[k] >= c)
    strata = [(a, b, len(a)) for a, b in
              [([k for k in A if bnd(k) == g], [k for k in B if bnd(k) == g]) for g in range(4)]
              if len(a) >= 5 and len(b) >= 5]
    if not strata:
        return None
    pt = sum(w * (rate(a) - rate(b)) for a, b, w in strata) / sum(w for *_, w in strata)
    rnd = random.Random(seed); bs2 = []
    for _ in range(nb):
        n2 = d2 = 0.0
        for a, b, w in strata:
            x = [a[rnd.randrange(len(a))] for _ in a]
            y = [b[rnd.randrange(len(b))] for _ in b]
            n2 += w * (rate(x) - rate(y)); d2 += w
        bs2.append(n2 / d2)
    bs2.sort()
    return pt, bs2[int(.025 * nb)], bs2[int(.975 * nb)], strata


print("\n  (2) THE TRACE on unselected earnings cases")
print("      DOWN %.0f%% (%d of %d)   UP %.0f%% (%d of %d)   raw %+.1f pt"
      % (100 * rate(DN), sum(1 for k in DN if traces[k]), len(DN),
         100 * rate(UP), sum(1 for k in UP if traces[k]), len(UP),
         100 * (rate(DN) - rate(UP))))
m = matched(DN, UP)
if m:
    print("      opportunity-matched %+.1f pt   95%% CI [%+.1f, %+.1f]   %s"
          % (100 * m[0], 100 * m[1], 100 * m[2],
             "SURVIVES" if m[1] > 0 else "does NOT survive"))
    print("      strata n: %s" % ", ".join("%d/%d" % (len(a), len(b)) for a, b, _ in m[3]))
if rate(DN) > 0 and rate(UP) > 0:
    print("      likelihood ratio when a trace fires: %.2fx" % (rate(DN) / rate(UP)))
print("\n      the gap-selected pool gave +22.5 pt on 40 vs 47 cases")
