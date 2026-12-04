"""THE REAL TRACE FILTER, at 5 minutes, as defined in spoor-vocabulary.

The user: "The spoor filter is on 5 min, right?" Yes - and today I ran a daily
approximation of it and then built a daily control arm for it. Wrong object.

TRACE, the agreed definition, all five clauses on ONE 5-MINUTE BAR:
  1  an OTM put traded
  2  >= $25,000 of PREMIUM went through      (a DOLLAR test, never a contract
                                              count)
  3  most of it at the ASK
  4  NO offsetting sale in another strike that same bar - i.e. not a spread
     leg. This clause is IMPOSSIBLE at daily resolution, and it matters:
     87% of large pre-crash put purchases are vertical legs.
  5  it created OI still present at the event

Clauses 3 and 4 are what daily data cannot test. A day's net ask share is not
"most of this order at the ask", and a same-bar offsetting sale cannot be seen
at all once a session is summed into one row.

Spans per spoor-vocabulary: measurement 1..7, baseline 8..17, anchor excluded.
Pool: panel_parts.csv, which has DOWN and UP arms only - no innocent arm exists
at 5 minutes, so this is the DIRECTIONAL test.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_parts.csv"
PREM_MIN, ASK_MIN = 25000.0, 0.60
MEAS_LO, MEAS_HI = 1, 7


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# the underlying at the SAME 5-minute bar: moneyness must use spot AT THE TIME
spot_at = defaultdict(dict)
bars = defaultdict(list)
oi_by = defaultdict(lambda: defaultdict(dict))
grp = {}; gap = {}; dates = defaultdict(set)
for r in csv.DictReader(open(PANEL)):
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:            # anchor and after: the outcome
        continue
    grp[k] = r["grp"]; gap[k] = f(r["gap"], 0.0)
    dates[k].add(r["date"])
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
                        a=f(r["ask_volume"]), b=f(r["bid_volume"])))

# span index: 1 = session immediately before the anchor
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i

traces = defaultdict(list)
rej = defaultdict(int)
for k, bs in bars.items():
    # group every bar by timestamp so clause 4 can look across strikes
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    last_date = max(dates[k])
    for ts, group in by_ts.items():
        S = spot_at[k].get(ts)
        for x in group:
            if x["side"] != "P":
                continue
            sp = span.get((k, x["date"]))
            if sp is None or not (MEAS_LO <= sp <= MEAS_HI):
                continue
            rej["considered"] += 1
            if not S or x["K"] >= S:                      # 1  OTM put
                rej["not OTM"] += 1; continue
            if x["p"] < PREM_MIN:                         # 2  dollar test
                rej["under $25k"] += 1; continue
            tt = (x["a"] or 0) + (x["b"] or 0)
            if tt <= 0 or (x["a"] or 0) / tt <= ASK_MIN:  # 3  most at the ASK
                rej["not at ask"] += 1; continue
            # 4  no offsetting SALE in another strike, same bar
            off = False
            for y in group:
                if y["con"] == x["con"] or y["side"] != "P":
                    continue
                yt = (y["a"] or 0) + (y["b"] or 0)
                if yt <= 0:
                    continue
                if (y["b"] or 0) / yt > 0.60 and 0.4 <= y["v"] / x["v"] <= 2.5:
                    off = True; break
            if off:
                rej["spread leg"] += 1; continue
            # 5  created OI still present at the event
            o = oi_by[k].get(x["con"], {})
            later = [d for d in o if d > x["date"]]
            if not later or o[max(later)] < o.get(x["date"], 0) + 0.5 * x["v"]:
                rej["OI not persisting"] += 1; continue
            traces[k].append(dict(x, span=sp, S=S,
                                  otm=100 * (1 - x["K"] / S),
                                  ask=(x["a"] or 0) / tt))

ARMS = sorted({grp[k] for k in grp})
pool = {a: [k for k in bars if grp[k] == a] for a in ARMS}
print("  %s   spans %d..%d, anchor excluded\n" % (PANEL, MEAS_LO, MEAS_HI))
print("  CLAUSE ATTRITION, put bars in the measurement span")
for key in ("considered", "not OTM", "under $25k", "not at ask", "spread leg",
            "OI not persisting"):
    print("    %-22s%10s" % (key, f"{rej[key]:,}"))
print("    %-22s%10s" % ("TRACES", f"{sum(len(v) for v in traces.values()):,}"))
print("\n  %-10s%8s%12s%12s%14s" % ("arm", "cases", "with trace", "% of cases", "traces"))
for a in ARMS:
    ks = pool[a]; w = [k for k in ks if traces[k]]
    print("  %-10s%8d%12d%11.0f%%%14d"
          % (a, len(ks), len(w), 100 * len(w) / len(ks) if ks else 0,
             sum(len(traces[k]) for k in w)))

if len(ARMS) >= 2 and all(pool[a] for a in ("DOWN", "UP") if a in pool):
    A, B = pool["DOWN"], pool["UP"]
    rate = lambda ks: sum(1 for k in ks if traces[k]) / len(ks)
    rnd = random.Random(7); bs2 = []
    for _ in range(6000):
        bs2.append(rate([A[rnd.randrange(len(A))] for _ in A])
                   - rate([B[rnd.randrange(len(B))] for _ in B]))
    bs2.sort()
    print("\n  DOWN - UP  %+.1f pt   95%% CI [%+.1f, %+.1f]%s"
          % (100 * (rate(A) - rate(B)), 100 * bs2[150], 100 * bs2[5849],
             "   CI excludes 0" if bs2[150] > 0 or bs2[5849] < 0 else ""))

if sum(len(v) for v in traces.values()):
    print("\n  EVERY TRACE FOUND, no aggregation")
    print("    %-7s%-7s%-22s%5s%9s%7s%11s%6s" %
          ("sym", "arm", "5-min bar", "span", "strike", "OTM%", "premium$", "ask%"))
    for k in sorted(traces, key=lambda z: (grp[z], z[0])):
        for x in sorted(traces[k], key=lambda z: -z["p"])[:3]:
            print("    %-7s%-7s%-22s%5d%9.2f%6.1f%%%11s%6.0f"
                  % (k[0], grp[k], x["ts"][:16].replace("T", " "), x["span"],
                     x["K"], x["otm"], f"{int(x['p']):,}", 100 * x["ask"]))

# ---- the control that halved the daily equivalent -------------------------
# A case with more put bars in the measurement span has more chances to contain
# a trace. So stratify on OPPORTUNITY = the number of signed put bars in spans
# 1..7. And screen earnings out of the legacy DOWN/UP labels, which predate the
# earnings split in parts.py and are therefore a MIXTURE.
import json, pathlib
from datetime import date as _d

OPP = defaultdict(int)
for k, bs in bars.items():
    for x in bs:
        sp = span.get((k, x["date"]))
        if x["side"] == "P" and sp and MEAS_LO <= sp <= MEAS_HI \
           and (x["a"] or 0) + (x["b"] or 0) > 0:
            OPP[k] += 1

cal = json.loads(pathlib.Path("data/earn_cal.json").read_text())
edates = {s: {d for d, _ in v["ev"] if d}
          for s, v in cal.items() if isinstance(v, dict) and v.get("ev")}


def near_earn(k, pad=4):
    ds = edates.get(k[0])
    if not ds:
        return None                      # unknown, not "clean"
    a = _d.fromisoformat(k[1])
    for x in ds:
        try:
            if abs((_d.fromisoformat(x) - a).days) <= pad:
                return True
        except ValueError:
            pass
    return False


rate = lambda ks: sum(1 for k in ks if traces[k]) / len(ks) if ks else 0.0


def matched(A, B, nb=6000, seed=11):
    allk = A + B
    q = sorted(OPP[k] for k in allk)
    cuts = [q[int(f * len(q))] for f in (.25, .5, .75)]
    bnd = lambda k: sum(1 for c in cuts if OPP[k] >= c)
    strata = []
    for g in range(4):
        a_ = [k for k in A if bnd(k) == g]; b_ = [k for k in B if bnd(k) == g]
        if len(a_) >= 5 and len(b_) >= 5:
            strata.append((a_, b_, len(a_)))
    if not strata:
        return None
    pt = sum(w * (rate(a_) - rate(b_)) for a_, b_, w in strata) / sum(w for *_, w in strata)
    rnd = random.Random(seed); bs2 = []
    for _ in range(nb):
        n2 = d2 = 0.0
        for a_, b_, w in strata:
            x = [a_[rnd.randrange(len(a_))] for _ in a_]
            y = [b_[rnd.randrange(len(b_))] for _ in b_]
            n2 += w * (rate(x) - rate(y)); d2 += w
        bs2.append(n2 / d2)
    bs2.sort()
    return pt, bs2[int(.025 * nb)], bs2[int(.975 * nb)], strata, cuts, bnd


D = [k for k in bars if grp[k] == "DOWN"]
U = [k for k in bars if grp[k] == "UP"]
print("\n\n  OPPORTUNITY = signed put bars in spans %d..%d" % (MEAS_LO, MEAS_HI))
m = matched(D, U)
if m:
    pt, lo, hi, strata, cuts, bnd = m
    print("    %-12s%9s%9s%9s%9s" % ("quartile", "nDOWN", "DOWN%", "nUP", "UP%"))
    for i, (a_, b_, w) in enumerate(strata, 1):
        print("    Q%-11d%9d%8.0f%%%9d%8.0f%%" % (i, len(a_), 100 * rate(a_), len(b_), 100 * rate(b_)))
    print("    raw             %+.1f pt" % (100 * (rate(D) - rate(U))))
    print("    opportunity-matched %+.1f pt   95%% CI [%+.1f, %+.1f]%s"
          % (100 * pt, 100 * lo, 100 * hi,
             "   SURVIVES" if lo > 0 else "   does not survive"))

print("\n  EARNINGS SCREEN on the legacy DOWN/UP labels (they are a MIXTURE)")
cells = {}
for nm, ks in (("DOWN", D), ("UP", U)):
    amb = [k for k in ks if near_earn(k) is False]
    ear = [k for k in ks if near_earn(k) is True]
    unk = [k for k in ks if near_earn(k) is None]
    cells[nm] = (amb, ear, unk)
    print("    %-6s ambush %3d (%2.0f%% w/ trace)   earnings %3d (%2.0f%%)   unknown %3d (%2.0f%%)"
          % (nm, len(amb), 100 * rate(amb), len(ear), 100 * rate(ear),
             len(unk), 100 * rate(unk)))
ma = matched(cells["DOWN"][0], cells["UP"][0])
if ma:
    print("\n    AMBUSH ONLY, opportunity-matched  %+.1f pt   95%% CI [%+.1f, %+.1f]%s"
          % (100 * ma[0], 100 * ma[1], 100 * ma[2],
             "   SURVIVES" if ma[1] > 0 else "   does not survive"))
me = matched(cells["DOWN"][1], cells["UP"][1])
if me:
    print("    EARNINGS ONLY, opportunity-matched %+.1f pt   95%% CI [%+.1f, %+.1f]"
          % (100 * me[0], 100 * me[1], 100 * me[2]))
