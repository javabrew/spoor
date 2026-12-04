"""Is d_persist a MAGNITUDE signal rather than a directional one?

The user spotted it: the "signal quiet" rallies - the ones the call test does
NOT fire on - paid +2343% with a median gap of 31.6%. But "quiet" for the call
test means d_persist ABOVE the median, i.e. the BEARISH-looking half. So the
biggest rallies happened where the flow looked most bearish.

Set against the put side, high d_persist goes with bigger moves BOTH ways:
    crashes  fired(high) |gap| 22.0%   quiet(low)  15.7%
    rallies  fired(low)  |gap| 22.7%   quiet(high) 31.6%

If that is real, d_persist predicts SIZE, not SIGN - and the puts-only result
is a magnitude effect in directional clothing. A straddle would then dominate,
because it collects both tails instead of betting on one.

A mechanism exists: persistent call SELLING leaves dealers short calls, and a
gap up forces them to buy stock to hedge, amplifying the move. Pre-existing
one-sided flow mechanically enlarges whatever happens next.

Usage:  python3.12 study/spoor/magnitude_test.py [win] [cost]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, importlib.util, pathlib, random, statistics as st, sys

H = pathlib.Path(SPOOR_HOME)
sys.argv = ["et"] + sys.argv[1:]
spec = importlib.util.spec_from_file_location("et", H / "edge_test.py")
et = importlib.util.module_from_spec(spec)
spec.loader.exec_module(et)
cs, COST = et.cs, et.COST

print(f"\n\n  ===== IS IT MAGNITUDE, NOT DIRECTION? =====")
# 1. does d_persist predict |gap| at all?
xs = [c["dper"] for c in cs]
ys = [abs(c["gap"]) for c in cs]
mx, my = st.mean(xs), st.mean(ys)
num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** .5
print(f"  corr(d_persist, |gap|) = {num/den:+.3f}   n={len(cs)}")

med = st.median(xs)
hi = [c for c in cs if c["dper"] > med]
lo = [c for c in cs if c["dper"] <= med]
for lbl, g in (("high d_persist", hi), ("low d_persist", lo)):
    v = sorted(abs(c["gap"]) for c in g)
    dn = sum(1 for c in g if c["grp"] == "AMBUSH_DOWN")
    print(f"    {lbl:<16} n={len(g):>2}  |gap| med {v[len(v)//2]:>5.1f}%"
          f"  q3 {v[3*len(v)//4]:>5.1f}%   crashes {dn}/{len(g)} ({dn/len(g):.0%})")


def auc(a, b):
    a2 = sorted(a)
    n = 0.0
    for x in b:
        l = bisect.bisect_left(a2, x); r = bisect.bisect_right(a2, x)
        n += (len(a2) - r) + 0.5 * (r - l)
    return n / (len(a) * len(b))


# 2. AUC for BIG move vs SMALL move, direction ignored
cut = st.median(ys)
big = [c["dper"] for c in cs if abs(c["gap"]) > cut]
sml = [c["dper"] for c in cs if abs(c["gap"]) <= cut]
a = auc(big, sml)
random.seed(8)
bs = sorted(auc([random.choice(big) for _ in big],
                [random.choice(sml) for _ in sml]) for _ in range(3000))
print(f"\n  AUC of d_persist for BIG vs SMALL move (|gap| cut {cut:.1f}%, "
      f"sign ignored)")
print(f"    {a:.3f} [{bs[75]:.2f}, {bs[2925]:.2f}]   "
      f"(directional AUC was 0.728)")

# 3. STRADDLE on high d_persist, permutation tested
def straddle(c, cost):
    tc = tp = 0.0
    for side in ("P", "C"):
        t = et.trade(c, side, cost)
        if t:
            tc += t[0]; tp += t[1]
    return (tc, tp) if tc > 0 else None


pr = [(c, straddle(c, COST)) for c in cs]
pr = [(c, t) for c, t in pr if t]
allr = [t[1] / t[0] - 1 for c, t in pr]
print(f"\n  STRADDLE (both wings, equal dollars) - collects either tail")
print(f"    on EVERY case: n={len(pr)}  mean {st.mean(allr)*100:+.0f}%"
      f"  median {st.median(allr)*100:+.0f}%")
dp = sorted(c["dper"] for c, t in pr)
ords = [c["dper"] for c, t in pr]
print(f"    {'cut':<14}{'trades':>8}{'mean ret':>11}{'vs all':>10}"
      f"{'shuffle pctile':>16}")
print("    " + "-" * 60)
for q in (0.50, 0.33, 0.25):
    thr = dp[int((1 - q) * len(dp))]

    def run(order):
        s = [r for r, d in zip(allr, order) if d > thr]
        return st.mean(s) if len(s) >= 6 else None

    real = run(ords)
    if real is None:
        continue
    n = sum(1 for d in ords if d > thr)
    sh = []
    for _ in range(3000):
        o = ords[:]
        random.shuffle(o)
        v = run(o)
        if v is not None:
            sh.append(v)
    sh.sort()
    pct = 100.0 * sum(1 for x in sh if x < real) / len(sh)
    print(f"    {('top '+str(int(q*100))+'%'):<14}{n:>8}{real*100:>10.0f}%"
          f"{(real-st.mean(allr))*100:>+9.0f}%{pct:>15.0f}%")
print(f"\n    compare: PUTS-ONLY top 50% was +965%, 99th percentile")
