"""LEVEL vs UNUSUALNESS - the user's point, tested.

The user, 2026-11-05: "You also said, that overall protected name (put buys)
falls less (or even rises) than less protected. So, our 'spoors candidate'
should stick out even more!"

The premise is in my notes: heavy one-sided OTM put buying preceded the two
biggest RALLIES in an earlier sample, and the employee-hedging test came out
with the wrong sign. The put wing's background is protective buying by holders.

If so, two DIFFERENT measures of the same flow should point OPPOSITE ways:
  LEVEL     how much put premium the name carries, in absolute dollars.
            This is the protective programme. Prediction: predicts LESS decline.
  UNUSUAL   the same premium as a multiple of THAT NAME'S OWN baseline.
            This is the spoor. Prediction: predicts MORE decline.

Pooling them attenuates the spoor toward zero, which is the user's point.

Pool: panel_sched.csv puts - 2,267 earnings cases with a full range of
outcomes (gapped down, gapped up, and quiet), so the gap is a real variable
rather than fixed by construction.
"""
import csv, math, random, statistics as st, sys
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "sched_puts.csv"
BASE_LO, BASE_HI, NEAR = 11, 20, 3


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


prem = defaultdict(lambda: defaultdict(float)); gap = {}; grp = {}
for r in csv.DictReader(open(PANEL)):
    sb = int(r["sessions_before"] or -1)
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); gap[k] = f(r["gap"]); grp[k] = r["grp"]
    v, c = f(r["volume"]), f(r["close"])
    if v > 0 and c > 0:
        prem[k][sb] += v * c * 100

rows = []
for k, d in prem.items():
    base = [d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)]
    bm = st.median(base)
    near = st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)])
    if bm <= 0 or sum(base) <= 0:
        continue
    rows.append(dict(case=k, gap=gap[k], grp=grp[k],
                     level=sum(d.values()),        # absolute put premium
                     unusual=near / bm))           # multiple of its own baseline
print("  %s   %d cases with a usable own-baseline\n" % (PANEL, len(rows)))
print("  outcome mix: %s" % ", ".join(
    "%s %d" % (g, sum(1 for r in rows if r["grp"] == g)) for g in sorted({r["grp"] for r in rows})))


def quintile_table(key, label):
    srt = sorted(rows, key=lambda r: r[key])
    n = len(srt) // 5
    print("\n  BY %s" % label)
    print("    %-10s%8s%12s%14s%12s" % ("quintile", "n", "median gap", "% down >=10%", "median |gap|"))
    out = []
    for q in range(5):
        chunk = srt[q * n:(q + 1) * n] if q < 4 else srt[4 * n:]
        g = [r["gap"] for r in chunk]
        dn = sum(1 for x in g if x <= -10) / len(chunk)
        out.append((st.median(g), dn))
        print("    %-10s%8d%11.2f%%%13.1f%%%11.2f%%"
              % ("Q%d%s" % (q + 1, " (low)" if q == 0 else " (high)" if q == 4 else ""),
                 len(chunk), st.median(g), 100 * dn, st.median([abs(x) for x in g])))
    return srt, n, out


def boot_hi_lo(srt, n, fn, seed=7, nb=4000):
    lo_, hi_ = srt[:n], srt[4 * n:]
    rnd = random.Random(seed); bs = []
    for _ in range(nb):
        a = [hi_[rnd.randrange(len(hi_))] for _ in hi_]
        b = [lo_[rnd.randrange(len(lo_))] for _ in lo_]
        bs.append(fn(a) - fn(b))
    bs.sort()
    return fn(hi_) - fn(lo_), bs[int(.025 * nb)], bs[int(.975 * nb)]


med = lambda c: st.median([r["gap"] for r in c])
dnr = lambda c: sum(1 for r in c if r["gap"] <= -10) / len(c)
for key, label in (("level", "LEVEL of put premium (absolute $) - the protective programme"),
                   ("unusual", "UNUSUALNESS vs the name's own baseline - the spoor")):
    srt, n, _ = quintile_table(key, label)
    d, lo, hi = boot_hi_lo(srt, n, med)
    print("      top minus bottom quintile, median gap:   %+.2f pt  95%% CI [%+.2f, %+.2f]"
          % (d, lo, hi))
    d2, lo2, hi2 = boot_hi_lo(srt, n, dnr, seed=11)
    print("      top minus bottom quintile, %% down >=10%%: %+.1f pt  95%% CI [%+.1f, %+.1f]"
          % (100 * d2, 100 * lo2, 100 * hi2))
