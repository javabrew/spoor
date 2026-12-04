"""If the 5x ramp filter were real (no hindsight), would it pay?

The 85 "false alarms" at 5x are not all losses. They split into AMBUSH_UP -
which pays a straddle buyer - and CTRL, which does not. And the test is not
"did the stock move" but "did it move MORE THAN THE MARKET CHARGED". So each
fire is priced against its own implied move at the moment of firing:

    implied move % = IV(T-1, nearest the money) * sqrt(dte/365) * 100

A long straddle bought at T-1 is roughly profitable when |realised gap| exceeds
that. No premium model is invented; the IV in the panel is the market's price.

The pool is CONSTRUCTED - 88 DOWN, 109 UP, 191 quiet - so its hit rate is not
the real-world one. Both are reported.
"""
import csv, math, statistics as st
from collections import defaultdict

BASE_LO, BASE_HI, THR = 11, 20, 5.0
prem = defaultdict(lambda: defaultdict(float))
ivs = defaultdict(list); grp = {}; gap = {}
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if v > 0 and c > 0:
        prem[k][sb] += v * c * 100
    if sb == 1:
        try:
            iv, K, S, dte = (float(r["iv"]), float(r["strike"]),
                             float(r["spot"]), float(r["dte"]))
        except (TypeError, ValueError):
            continue
        if 0.03 < iv < 6 and S > 0 and dte > 1 and abs(K / S - 1) < 0.10:
            ivs[k].append((abs(K / S - 1), iv, dte))

fires = []
for k, d in prem.items():
    bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
    if bm <= 0 or not ivs[k]:
        continue
    if d.get(1, 0.0) / bm < THR:
        continue
    _, iv, dte = sorted(ivs[k])[0]
    fires.append(dict(arm=grp[k], gap=gap[k],
                      imp=iv * math.sqrt(dte / 365.0) * 100))

n = len(fires)
print("  FIRES at ramp >= %.0fx, with a usable implied move: %d\n" % (THR, n))
print("    %-14s%7s%16s%18s%12s" % ("arm", "n", "median |gap|", "median implied", "beat it"))
for a in ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL"):
    f = [x for x in fires if x["arm"] == a]
    if not f:
        continue
    beat = sum(1 for x in f if abs(x["gap"]) > x["imp"])
    print("    %-14s%7d%15.1f%%%17.1f%%%9d/%d"
          % (a, len(f), st.median([abs(x["gap"]) for x in f]),
             st.median([x["imp"] for x in f]), beat, len(f)))

beat = sum(1 for x in fires if abs(x["gap"]) > x["imp"])
print("\n    ALL FIRES: %d of %d beat their own implied move  (%.0f%%)"
      % (beat, n, 100 * beat / n))
edge = [abs(x["gap"]) - x["imp"] for x in fires]
print("    median |gap| minus implied move: %+.1f pt   mean %+.1f pt"
      % (st.median(edge), st.mean(edge)))
print("    NOTE: CTRL gap is recorded as 0.0 by construction, so CTRL fires")
print("    count as full losses - correct for a straddle, since CTRL was drawn")
print("    with no big move in the surrounding window.")

print("\n  THE POOL IS NOT THE WORLD")
tot = n
big = sum(1 for x in fires if x["arm"] != "CTRL")
print("    this pool: %d of %d fires are real movers (%.0f%%)" % (big, tot, 100 * big / tot))
print("    real ambush frequency is ~0.9 per 100 windows, not %.0f per 100" % (100 * big / tot))
