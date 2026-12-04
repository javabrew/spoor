"""DO WE SEE A SPOOR? The within-case time profile.

Every comparison so far was CROSS-SECTIONAL: down-gapping names vs innocent
names. Those arms turned out 12.85x apart on option activity, which kills the
comparison - but it leaves the real question untouched. A name trait ("busy
names gap more") is useless. A spoor means THE SAME NAME GETS BUSIER AS ITS
OWN EVENT APPROACHES.

That is immune to both confounds: each case is its own control, so neither
busyness nor name selection can produce it.

DESIGN: for each case, option premium per session as a function of sessions
before the anchor. Normalise by that case's OWN baseline (sessions 11-20).
Then ask whether the final sessions rise above the case's own baseline, and
whether DOWN rises more than innocent windows do.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"
BASE_LO, BASE_HI = 11, 20          # each case's own quiet baseline


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


prem = defaultdict(lambda: defaultdict(float))     # case -> sessions_before -> $
grp = {}
for r in csv.DictReader(open(PANEL)):
    sb = int(r["sessions_before"])
    if sb == 0 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    v, c = f(r["volume"]), f(r["close"])
    if v > 0 and c > 0:
        prem[k][sb] += v * c * 100

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
rel = {}                                            # case -> {sb: ratio to own baseline}
for k, d in prem.items():
    b = [d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)]
    bm = st.median(b)
    if bm <= 0:
        continue
    rel[k] = {s: d.get(s, 0.0) / bm for s in range(1, BASE_LO)}
cases = {a: [k for k in rel if grp[k] == a] for a in ARMS}

print("  %s   each case normalised to ITS OWN sessions %d-%d baseline\n"
      % (PANEL, BASE_LO, BASE_HI))
print("  median option premium as a multiple of the case's own quiet baseline")
print("  %-14s%7s" % ("sessions before", "") + "".join("%7d" % s for s in range(10, 0, -1)))
for a in ARMS:
    ks = cases[a]
    line = "  %-14s%7d" % (a, len(ks))
    for s in range(10, 0, -1):
        line += "%7.2f" % st.median([rel[k][s] for k in ks])
    print(line)


def boot(A, B, s, n=4000, seed=5):
    rnd = random.Random(seed); out = []
    for _ in range(n):
        a = st.median([rel[A[rnd.randrange(len(A))]][s] for _ in A])
        b = st.median([rel[B[rnd.randrange(len(B))]][s] for _ in B])
        out.append(a - b)
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


print("\n  DOES THE CASE'S OWN ACTIVITY RISE? ratio at T-1 vs its own baseline")
for a in ARMS:
    ks = cases[a]
    v = [rel[k][1] for k in ks]
    rnd = random.Random(9); bs = []
    for _ in range(4000):
        bs.append(st.median([v[rnd.randrange(len(v))] for _ in v]))
    bs.sort()
    print("    %-14s %5.2fx   95%% CI [%.2f, %.2f]   %s"
          % (a, st.median(v), bs[100], bs[3899],
             "rises" if bs[100] > 1.0 else "no rise above its own baseline"))

print("\n  IS THE RISE BIGGER BEFORE A DOWN GAP THAN BEFORE NOTHING?")
print("  (DOWN minus CTRL, in units of each case's own baseline)")
for s in (5, 3, 2, 1):
    d = (st.median([rel[k][s] for k in cases["AMBUSH_DOWN"]])
         - st.median([rel[k][s] for k in cases["CTRL"]]))
    lo, hi = boot(cases["AMBUSH_DOWN"], cases["CTRL"], s)
    print("    T-%-2d  %+5.2fx   95%% CI [%+.2f, %+.2f]   %s"
          % (s, d, lo, hi, "SPOOR" if lo > 0 else "nothing"))

# ---- the confound: is the stock ALREADY moving? ----------------------------
# Option activity follows price. If the underlying's own realised move ramps the
# same way, the option ramp is a consequence of the stock moving, not a sign
# that anyone knew anything. broad_daily.json gives closes for every name.
import json, pathlib
from datetime import date
px = json.loads(pathlib.Path("broad_daily.json").read_text())
sess = sorted({d for v in px.values() for d in v})
idx = {d: i for i, d in enumerate(sess)}
sret = defaultdict(dict)                       # case -> sb -> |daily return| %
for k in rel:
    sym, anch = k
    p = px.get(sym) or {}
    if anch not in idx:
        continue
    i0 = idx[anch]
    for sb in range(1, BASE_HI + 1):
        if i0 - sb - 1 < 0:
            continue
        a, b = sess[i0 - sb], sess[i0 - sb - 1]
        if a in p and b in p and p[b] > 0:
            sret[k][sb] = abs(p[a] / p[b] - 1) * 100

srel = {}
for k, d in sret.items():
    b = [d[s] for s in range(BASE_LO, BASE_HI + 1) if s in d]
    if len(b) < 5 or st.median(b) <= 0:
        continue
    bm = st.median(b)
    if all(s in d for s in range(1, BASE_LO)):
        srel[k] = {s: d[s] / bm for s in range(1, BASE_LO)}

print("\n\n  CONFOUND - the STOCK's own realised move, same normalisation")
print("  median |daily return| as a multiple of the case's own baseline\n")
print("  %-14s%7s" % ("sessions before", "") + "".join("%7d" % s for s in range(10, 0, -1)))
for a in ARMS:
    ks = [k for k in cases[a] if k in srel]
    if len(ks) < 10:
        continue
    print("  %-14s%7d" % (a, len(ks))
          + "".join("%7.2f" % st.median([srel[k][s] for k in ks]) for s in range(10, 0, -1)))

print("\n  OPTION ramp vs STOCK ramp at T-1, same cases, same normalisation")
print("  %-14s%12s%12s%14s" % ("arm", "option", "stock", "option/stock"))
for a in ARMS:
    ks = [k for k in cases[a] if k in srel]
    if len(ks) < 10:
        continue
    o = st.median([rel[k][1] for k in ks]); s_ = st.median([srel[k][1] for k in ks])
    print("  %-14s%11.2fx%11.2fx%13.2fx" % (a, o, s_, o / s_ if s_ else float("nan")))

print("\n  DOES THE OPTION RAMP SURVIVE THE STOCK RAMP?")
print("  per-case ratio (option multiple / stock multiple) at T-1, DOWN vs CTRL")
A = [k for k in cases["AMBUSH_DOWN"] if k in srel]
B = [k for k in cases["CTRL"] if k in srel]
g = {k: rel[k][1] / srel[k][1] for k in A + B if srel[k][1] > 0}
A = [k for k in A if k in g]; B = [k for k in B if k in g]
d = st.median([g[k] for k in A]) - st.median([g[k] for k in B])
rnd = random.Random(23); bs = []
for _ in range(4000):
    bs.append(st.median([g[A[rnd.randrange(len(A))]] for _ in A])
              - st.median([g[B[rnd.randrange(len(B))]] for _ in B]))
bs.sort()
print("    DOWN %.2fx   CTRL %.2fx   difference %+.2fx   95%% CI [%+.2f, %+.2f]"
      % (st.median([g[k] for k in A]), st.median([g[k] for k in B]),
         d, bs[100], bs[3899]))
print("    n = %d DOWN, %d CTRL   ->  %s"
      % (len(A), len(B),
         "options lead the stock" if bs[100] > 0 else "NOT separable from the stock's own move"))
