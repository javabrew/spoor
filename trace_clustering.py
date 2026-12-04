"""Do traces CLUSTER in time? Individual events, no averaging.

The user: "I specifically told you the trace is subtle, averages are not" -
after I proposed cumulative signed flow, which is an average under another
name. And earlier: a Kalman filter for direction.

The version that survives both points: a sequence of rare discrete events is a
POINT PROCESS, not a continuous state to filter. The natural one is
self-exciting - an actor working a large order leaves traces that CLUSTER,
while ambient flow leaves them spread out. The whale post said it plainly:
"repeated hits".

Every statistic here is computed on INTER-ARRIVAL TIMES between individual
traces. Nothing is averaged across contracts or across the span.

  n_traces     how many
  min_gap      shortest gap between consecutive traces, in minutes
  burst2       most traces inside any 60-minute rolling interval
  burst_day    most traces inside any single session
  same_min     traces sharing a 5-minute bar with another trace
  ks_poisson   how much tighter the inter-arrivals are than a Poisson process
               with the same rate (1 = Poisson, >1 = clustered)

A case with one trace has no inter-arrival, so the clustering tests run on
cases with >= 2 traces - stated explicitly because it changes the denominator.
"""
import csv, math, random, statistics as st
from collections import defaultdict
from datetime import date, datetime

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
    if g not in ("DOWN", "UP"):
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
    bars[k].append(dict(ts=r["ts"], date=r["date"], side=r["side"], con=r["contract"],
                        K=f(r["strike"], 0.0) or 0.0, v=v, p=v * c * 100,
                        a=f(r["ask_volume"]), b=f(r["bid_volume"]), exp=r["expiry"]))
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


traces = defaultdict(list)
for k, bs in bars.items():
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    anch = date.fromisoformat(k[1])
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
            try:
                if ed(x["exp"]) <= anch:
                    continue
            except Exception:
                continue
            traces[k].append(x)

M = {}
for k, ts in traces.items():
    if not ts:
        continue
    t = sorted(datetime.fromisoformat(x["ts"]) for x in ts)
    n = len(t)
    rec = dict(n=n, down=(grp[k] == "DOWN"))
    if n >= 2:
        gaps = [(t[i + 1] - t[i]).total_seconds() / 60.0 for i in range(n - 1)]
        rec["min_gap"] = min(gaps)
        rec["med_gap"] = st.median(gaps)
        best = 1
        for i in range(n):
            j = i
            while j + 1 < n and (t[j + 1] - t[i]).total_seconds() <= 3600:
                j += 1
            best = max(best, j - i + 1)
        rec["burst60"] = best
        byday = defaultdict(int)
        for x in ts:
            byday[x["date"]] += 1
        rec["burst_day"] = max(byday.values())
        rec["ndays"] = len(byday)
        span_min = (t[-1] - t[0]).total_seconds() / 60.0
        rate = span_min / (n - 1) if n > 1 and span_min > 0 else None
        rec["tightness"] = (rate / st.median(gaps)) if (rate and st.median(gaps) > 0) else None
    M[k] = rec

D = [k for k in M if M[k]["down"]]; U = [k for k in M if not M[k]["down"]]
print("  %d cases with >=1 trace: %d DOWN / %d UP" % (len(M), len(D), len(U)))
D2 = [k for k in D if M[k]["n"] >= 2]; U2 = [k for k in U if M[k]["n"] >= 2]
print("  %d cases with >=2 traces (clustering measurable): %d DOWN / %d UP\n"
      % (len(D2) + len(U2), len(D2), len(U2)))


def boot(A, B, fn, nb=6000, seed=5):
    rnd = random.Random(seed); o = []
    for _ in range(nb):
        o.append(fn([A[rnd.randrange(len(A))] for _ in A])
                 - fn([B[rnd.randrange(len(B))] for _ in B]))
    o.sort()
    return fn(A) - fn(B), o[int(.025 * nb)], o[int(.975 * nb)]


print("  TRACE COUNT (not clustering - the baseline comparison)")
mn = lambda ks: st.median([M[k]["n"] for k in ks])
d, lo, hi = boot(D, U, mn)
print("    median traces   DOWN %.0f   UP %.0f   diff %+.1f  [%+.1f, %+.1f]  %s"
      % (mn(D), mn(U), d, lo, hi, "SEPARATES" if (lo > 0 or hi < 0) else "flat"))

print("\n  CLUSTERING, on cases with >=2 traces - inter-arrival properties only")
for key, lab, better in (("min_gap", "shortest gap (min)", "lower"),
                         ("med_gap", "median gap (min)", "lower"),
                         ("burst60", "most traces in 60 min", "higher"),
                         ("burst_day", "most traces in a session", "higher"),
                         ("ndays", "sessions with a trace", "higher"),
                         ("tightness", "tightness vs even spacing", "higher")):
    A = [k for k in D2 if M[k].get(key) is not None]
    B = [k for k in U2 if M[k].get(key) is not None]
    if len(A) < 8 or len(B) < 8:
        continue
    fn = lambda ks: st.median([M[k][key] for k in ks])
    d, lo, hi = boot(A, B, fn, seed=hash(key) % 1000)
    print("    %-26s DOWN %8.1f   UP %8.1f   diff %+8.1f  [%+.1f, %+.1f]%s"
          % (lab, fn(A), fn(B), d, lo, hi,
             "   SEPARATES" if (lo > 0 or hi < 0) else ""))

print("\n  THE CLUSTERED SUBSET - cases with >=3 traces inside one 60-minute interval")
hot = lambda ks: sum(1 for k in ks if M[k].get("burst60", 0) >= 3) / len(ks)
d, lo, hi = boot(D, U, hot, seed=31)
print("    DOWN %.0f%%   UP %.0f%%   diff %+.1f pt  [%+.1f, %+.1f]  %s"
      % (100 * hot(D), 100 * hot(U), 100 * d, 100 * lo, 100 * hi,
         "SEPARATES" if lo > 0 else "flat"))
