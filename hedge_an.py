"""Within-name test: is pre-earnings near-money put SHARE higher in the
quarters that then gap down?  Each name is its own control, so price drift and
the name's standing level of employee hedging both cancel.

Bootstrap resamples NAMES, not quarters - quarters inside a name share one
actor population and are not independent. A 2-group "spread" has 1 d.o.f.;
CI the difference or do not claim it.
"""
import csv, glob, random, statistics as st, sys
from collections import defaultdict

f = sys.argv[1] if len(sys.argv) > 1 else "hedge_test.csv"
rows = list(csv.DictReader(open(f)))
for r in rows:
    r["put_share"] = float(r["put_share"])
    r["move"] = float(r["move"])

by = defaultdict(list)
for r in rows:
    by[r["sym"]].append(r)
by = {k: v for k, v in by.items() if len(v) >= 8}      # need a real baseline

print(f"  {f}:  {len(rows)} name-quarters, {len(by)} names with >=8 quarters")
print(f"  quarters kept: {sum(len(v) for v in by.values())}")

# within-name z of put_share
for v in by.values():
    m = st.mean(x["put_share"] for x in v)
    s = st.pstdev(x["put_share"] for x in v) or 1e-9
    for x in v:
        x["z"] = (x["put_share"] - m) / s

allr = [x for v in by.values() for x in v]
DOWN = -5.0
UP = 5.0
dn = [x for x in allr if x["move"] <= DOWN]
up = [x for x in allr if x["move"] >= UP]
mid = [x for x in allr if DOWN < x["move"] < UP]
print(f"\n  outcome split at {DOWN:+.0f}% / {UP:+.0f}%:"
      f"  down {len(dn)}   middle {len(mid)}   up {len(up)}")
print(f"  mean within-name z of put_share")
print(f"    down quarters   {st.mean(x['z'] for x in dn):+.3f}")
print(f"    middle          {st.mean(x['z'] for x in mid):+.3f}")
print(f"    up quarters     {st.mean(x['z'] for x in up):+.3f}")
diff = st.mean(x["z"] for x in dn) - st.mean(x["z"] for x in up)
print(f"    down - up       {diff:+.3f}")

# cluster bootstrap on names
random.seed(7)
names = list(by)
bs = []
for _ in range(10000):
    samp = [by[random.choice(names)] for _ in names]
    pool = [x for v in samp for x in v]
    d = [x["z"] for x in pool if x["move"] <= DOWN]
    u = [x["z"] for x in pool if x["move"] >= UP]
    if len(d) < 3 or len(u) < 3:
        continue
    bs.append(st.mean(d) - st.mean(u))
bs.sort()
lo, hi = bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]
print(f"    95% CI (name bootstrap, n={len(bs)})   [{lo:+.3f}, {hi:+.3f}]")
print(f"    -> {'SIGNAL' if lo > 0 else ('WRONG SIGN' if hi < 0 else 'includes zero')}")

# per-name: does the worst quarter carry the highest put_share?
print(f"\n  per name: rank of the WORST quarter's put_share (1 = highest)")
hits = 0
for s in sorted(by):
    v = by[s]
    w = min(v, key=lambda x: x["move"])
    rk = 1 + sum(1 for x in v if x["put_share"] > w["put_share"])
    hits += rk == 1
    print(f"    {s:<6} worst {w['earn']}  move {w['move']:>6.1f}%   "
          f"put_share rank {rk:>2}/{len(v)}")
print(f"    top-ranked in {hits}/{len(by)} names"
      f"   (chance ~{sum(1/len(v) for v in by.values()):.1f})")

# as ADDITIONAL evidence: likelihood ratio of a high reading
print(f"\n  as a FLAG (z > 1 = unusually put-heavy for that name)")
for thr in (0.5, 1.0, 1.5):
    hi_ = [x for x in allr if x["z"] > thr]
    if not hi_:
        continue
    pdn = sum(1 for x in hi_ if x["move"] <= DOWN) / len(hi_)
    base = sum(1 for x in allr if x["move"] <= DOWN) / len(allr)
    print(f"    z>{thr:<4} fires {len(hi_):>3}/{len(allr)}   "
          f"P(down|fire) {pdn:.2f}   base {base:.2f}   LR {pdn/base:.2f}")

# and the plain correlation
xs = [x["z"] for x in allr]
ys = [x["move"] for x in allr]
mx, my = st.mean(xs), st.mean(ys)
num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** .5
print(f"\n  corr(within-name z of put_share, next-session move) = {num/den:+.3f}"
      f"   n={len(allr)}")
