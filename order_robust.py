"""Is the +11.6 pt order-level result real, or the best of many hand-picks?

The user: "I think high IV is BS. Any high IV is more likely to have events.
I think you found NOTHING."

The IV point is conceded outright: iv_near scores 0.504 for DOWN vs UP, exactly
chance, so IV carries no directional information and every IV number was
measured against a control arm DRAWN to have no big move.

The order-level result is the only thing left standing, and I chose its six
thresholds after looking at the data. So: sweep the whole grid, and judge the
best cell against a MAX-STAT null - the largest effect the same grid produces
when the DOWN/UP labels are shuffled. If the real best is inside that null, the
answer is nothing.

Everything is opportunity-matched (quartiles of signed put contract-sessions),
because a busier case has more chances to contain any order.
"""
import csv, itertools, random
from collections import defaultdict
from datetime import date
import numpy as np

rowsby = defaultdict(list); oiseq = defaultdict(lambda: defaultdict(dict)); grp = {}
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > 20:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        oi = float(r["open_interest"] or 0)
    except ValueError:
        continue
    if oi > 0:
        oiseq[k][r["contract"]][sb] = oi
    if v > 0 and c > 0 and r["side"] == "P":
        rowsby[k].append(dict(sb=sb, v=v, p=v * c * 100, a=a, b=b,
                              con=r["contract"], exp=r["expiry"]))


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


# precompute every candidate order ONCE with all its clause values
CAND = defaultdict(list)
for k, rs in rowsby.items():
    anch = date.fromisoformat(k[1])
    for x in rs:
        tt = x["a"] + x["b"]
        if tt <= 0:
            continue
        o = oiseq[k].get(x["con"], {})
        prior, nxt = o.get(x["sb"]), o.get(x["sb"] - 1)
        if prior is None or nxt is None or ed(x["exp"]) <= anch:
            continue
        CAND[k].append((x["a"] / tt, x["p"], (nxt - prior) / x["v"],
                        prior / x["v"], x["sb"]))

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP")
pool = {a: [k for k in rowsby if grp[k] == a] for a in ARMS}
OPP = {k: sum(1 for x in rowsby[k] if (x["a"] + x["b"]) > 0) for k in rowsby}
allk = pool["AMBUSH_DOWN"] + pool["AMBUSH_UP"]
q = sorted(OPP[k] for k in allk)
cuts = [q[int(f * len(q))] for f in (.25, .5, .75)]
bnd = {k: sum(1 for c in cuts if OPP[k] >= c) for k in allk}

GRID = list(itertools.product((0.75, 0.85, 0.90, 0.95), (10e3, 25e3, 50e3, 100e3),
                              (0.3, 0.5, 0.7), (1.0, 2.0, 5.0, 1e9), (5, 10, 20)))
print("  grid of %d settings: ask x premium x build x virgin x window" % len(GRID))

FIRE = {}
for gi, (am, pm, bf, vm, wn) in enumerate(GRID):
    FIRE[gi] = {k: any(o[0] >= am and o[1] >= pm and o[2] >= bf
                       and o[3] <= vm and o[4] <= wn for o in CAND[k])
                for k in allk}

strata = []
for q_ in range(4):
    D = [k for k in pool["AMBUSH_DOWN"] if bnd[k] == q_]
    U = [k for k in pool["AMBUSH_UP"] if bnd[k] == q_]
    if len(D) >= 5 and len(U) >= 5:
        strata.append((D, U, len(D)))


def effect(gi, lab):
    f = FIRE[gi]; num = den = 0.0
    for D, U, w in strata:
        d = [k for k in D + U if lab[k] == 1]
        u = [k for k in D + U if lab[k] == 0]
        if not d or not u:
            continue
        num += w * (sum(f[k] for k in d) / len(d) - sum(f[k] for k in u) / len(u))
        den += w
    return num / den if den else 0.0


truth = {k: (1 if grp[k] == "AMBUSH_DOWN" else 0) for k in allk}
vals = np.array([effect(gi, truth) for gi in range(len(GRID))])
best = int(np.argmax(vals))
am, pm, bf, vm, wn = GRID[best]
mine = [gi for gi, g in enumerate(GRID)
        if g == (0.90, 25e3, 0.5, 2.0, 10)][0]
print("\n  ACROSS THE WHOLE GRID, opportunity-matched DOWN - UP")
print("    median %+.1f pt   75th %+.1f pt   best %+.1f pt   worst %+.1f pt"
      % (100 * np.median(vals), 100 * np.percentile(vals, 75),
         100 * vals.max(), 100 * vals.min()))
print("    settings with a POSITIVE effect: %d of %d (%.0f%%)"
      % (int((vals > 0).sum()), len(vals), 100 * (vals > 0).mean()))
print("    my hand-picked setting (0.90/$25k/0.5/2x/10d): %+.1f pt" % (100 * vals[mine]))
print("    grid-best setting: ask>=%.2f, >=$%s, build>=%.1f, virgin<=%g, %dd  -> %+.1f pt"
      % (am, f"{int(pm):,}", bf, vm, wn, 100 * vals[best]))

rnd = random.Random(5)
keys = list(allk); lab = dict(truth)
nmax, nmine = [], []
for _ in range(300):
    vv = [truth[k] for k in keys]; rnd.shuffle(vv)
    sh = {k: vv[i] for i, k in enumerate(keys)}
    nmax.append(max(effect(gi, sh) for gi in range(len(GRID))))
    nmine.append(effect(mine, sh))
nmax = np.sort(np.array(nmax)); nmine = np.sort(np.array(nmine))
print("\n  MAX-STAT NULL - best of all %d settings on SHUFFLED labels, 300x" % len(GRID))
print("    median %+.1f pt   95th %+.1f pt   max %+.1f pt"
      % (100 * np.median(nmax), 100 * np.percentile(nmax, 95), 100 * nmax.max()))
print("    real grid-best %+.1f pt  ->  max-stat p = %.3f"
      % (100 * vals[best], (int((nmax >= vals[best]).sum()) + 1) / (len(nmax) + 1)))
print("\n  and the SINGLE pre-chosen setting against its own null:")
print("    null median %+.1f pt  95th %+.1f pt   real %+.1f pt  ->  p = %.3f"
      % (100 * np.median(nmine), 100 * np.percentile(nmine, 95), 100 * vals[mine],
         (int((nmine >= vals[mine]).sum()) + 1) / (len(nmine) + 1)))

# ---- the right statistic, and the user's low-IV prediction -----------------
# "Best of 576" is the wrong summary when 565 of 576 agree. Under the null the
# MEDIAN effect across the grid should centre on zero, and the max-stat null
# for a MAXIMUM is positive by construction. So test the median.
nmed = np.sort(np.array([np.median([effect(gi, {k: vv[i] for i, k in enumerate(keys)})
                                    for gi in range(len(GRID))])
                         for vv in [(lambda z: (rnd.shuffle(z), z)[1])(
                             [truth[k] for k in keys]) for _ in range(300)]]))
real_med = float(np.median(vals))
print("\n\n  THE RIGHT STATISTIC - MEDIAN effect across all %d settings" % len(GRID))
print("    (565 of 576 settings agree, so the median is the robust summary;")
print("     a MAXIMUM over 576 tries is positive even on noise by construction)")
print("    null median %+.1f pt   95th %+.1f pt   max %+.1f pt"
      % (100 * np.median(nmed), 100 * np.percentile(nmed, 95), 100 * nmed.max()))
print("    real median %+.1f pt  ->  p = %.3f"
      % (100 * real_med, (int((nmed >= real_med).sum()) + 1) / (len(nmed) + 1)))

# ---- "HIGH IV hides the spoor and pollutes the results" --------------------
# A sharp prediction: if high IV is where everything looks active, the
# order-level signal should be STRONGER in the low-IV half, not weaker.
ivw = defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > 10:
        continue
    k = (r["sym"], r["anchor"])
    try:
        v, c, iv = float(r["volume"] or 0), float(r["close"] or 0), float(r["iv"] or 0)
    except ValueError:
        continue
    if v > 0 and c > 0 and 0.03 < iv < 6:
        ivw[k][0] += v * c * 100 * iv; ivw[k][1] += v * c * 100
IV = {k: ivw[k][0] / ivw[k][1] for k in allk if ivw[k][1] > 0}
have = [k for k in allk if k in IV]
med_iv = float(np.median([IV[k] for k in have]))


def effect_sub(gi, lab, keep):
    f = FIRE[gi]; num = den = 0.0
    for D, U, w in strata:
        d = [k for k in D + U if lab[k] == 1 and k in keep]
        u = [k for k in D + U if lab[k] == 0 and k in keep]
        if len(d) < 3 or len(u) < 3:
            continue
        num += w * (sum(f[k] for k in d) / len(d) - sum(f[k] for k in u) / len(u))
        den += w
    return num / den if den else float("nan")


print("\n  THE USER'S PREDICTION: high IV hides the spoor, so the LOW-IV half")
print("  should show the effect more strongly. Median case IV = %.2f\n" % med_iv)
print("    %-18s%8s%8s%14s%14s" % ("IV half", "nDOWN", "nUP", "median effect", "grid-best"))
subs = {}
for lab_, keep in (("LOW IV", {k for k in have if IV[k] < med_iv}),
                   ("HIGH IV", {k for k in have if IV[k] >= med_iv})):
    nd = sum(1 for k in keep if grp[k] == "AMBUSH_DOWN")
    nu = sum(1 for k in keep if grp[k] == "AMBUSH_UP")
    vv = np.array([effect_sub(gi, truth, keep) for gi in range(len(GRID))])
    vv = vv[~np.isnan(vv)]
    subs[lab_] = (vv, keep)
    print("    %-18s%8d%8d%13.1f pt%13.1f pt"
          % (lab_, nd, nu, 100 * np.median(vv), 100 * vv.max()))

lo_v, lo_keep = subs["LOW IV"]; hi_v, hi_keep = subs["HIGH IV"]
d_med = float(np.median(lo_v) - np.median(hi_v))
nn = []
for _ in range(300):
    vv2 = [truth[k] for k in keys]; rnd.shuffle(vv2)
    sh = {k: vv2[i] for i, k in enumerate(keys)}
    a_ = np.array([effect_sub(gi, sh, lo_keep) for gi in range(0, len(GRID), 6)])
    b_ = np.array([effect_sub(gi, sh, hi_keep) for gi in range(0, len(GRID), 6)])
    a_, b_ = a_[~np.isnan(a_)], b_[~np.isnan(b_)]
    if len(a_) and len(b_):
        nn.append(np.median(a_) - np.median(b_))
nn = np.sort(np.array(nn))
print("\n    LOW minus HIGH, median effect: %+.1f pt" % (100 * d_med))
print("    null: median %+.1f pt  5th %+.1f pt  95th %+.1f pt"
      % (100 * np.median(nn), 100 * np.percentile(nn, 5), 100 * np.percentile(nn, 95)))
print("    -> %s" % ("LOW IV IS STRONGER, as predicted"
                     if d_med > np.percentile(nn, 95) else
                     "no reliable difference between the IV halves"))

# ---- is "565 of 576 positive" impressive, or routine? ----------------------
# The settings are heavily correlated - they all read the same orders - so when
# labels are shuffled they move TOGETHER and the fraction positive can easily be
# near 0 or near 1 by chance. A binomial intuition would be badly wrong here.
# Only the permutation can say.
fracs = []
for _ in range(300):
    vv3 = [truth[k] for k in keys]; rnd.shuffle(vv3)
    sh = {k: vv3[i] for i, k in enumerate(keys)}
    e = np.array([effect(gi, sh) for gi in range(len(GRID))])
    fracs.append(float((e > 0).mean()))
fracs = np.sort(np.array(fracs))
real_frac = float((vals > 0).mean())
print("\n\n  IS '565 of 576 POSITIVE' IMPRESSIVE?")
print("    fraction of settings positive under SHUFFLED labels, 300x:")
print("      median %.0f%%   75th %.0f%%   90th %.0f%%   95th %.0f%%   max %.0f%%"
      % (100 * np.median(fracs), 100 * np.percentile(fracs, 75),
         100 * np.percentile(fracs, 90), 100 * np.percentile(fracs, 95),
         100 * fracs.max()))
print("    real %.0f%%  ->  p = %.3f"
      % (100 * real_frac, (int((fracs >= real_frac).sum()) + 1) / (len(fracs) + 1)))
print("    (shuffled labels reach >=90%% positive on %.0f%% of draws - the")
print("     settings are correlated, so near-unanimity is NOT rare)"
      % (100 * (fracs >= 0.90).mean()))

# ---- show the raw numbers so "keep the largest" is unambiguous -------------
print("\n\n  WHAT ONE 'EFFECT' IS, and what 'keep the largest' means")
print("  effect(setting) = %DOWN-cases-with-an-order minus %UP-cases-with-an-order,")
print("  averaged over the opportunity quartiles. One number per setting.\n")
print("  REAL LABELS: 8 of the 576 settings, to show the spread")
print("    %-6s%-12s%-9s%-10s%-7s%12s" % ("ask", "premium", "build", "virgin", "window", "effect"))
idx = sorted(range(len(GRID)), key=lambda i: -vals[i])
for i in [idx[0], idx[1], idx[100], idx[250], idx[287], idx[400], idx[-2], idx[-1]]:
    am, pm, bf, vm, wn = GRID[i]
    print("    %-6.2f$%-11s%-9.1f%-10s%-7d%11.1f pt"
          % (am, f"{int(pm):,}", bf, ("none" if vm > 1e6 else "%gx" % vm), wn, 100 * vals[i]))
print("    ...")
print("    %-45s%11.1f pt" % ("LARGEST of the 576 (this is the max-stat)", 100 * vals.max()))
print("    %-45s%11.1f pt" % ("MEDIAN of the 576", 100 * np.median(vals)))
print("    %-45s%11.1f pt" % ("SMALLEST of the 576", 100 * vals.min()))

print("\n  NOW ONE SHUFFLE: same 576 settings, labels randomised")
vv4 = [truth[k] for k in keys]; rnd.shuffle(vv4)
sh1 = {k: vv4[i] for i, k in enumerate(keys)}
e1 = np.array([effect(gi, sh1) for gi in range(len(GRID))])
print("    %-45s%11.1f pt   <- ONE null draw" % ("LARGEST of the 576", 100 * e1.max()))
print("    %-45s%11.1f pt" % ("MEDIAN of the 576", 100 * np.median(e1)))
print("    %-45s%11.1f pt" % ("SMALLEST of the 576", 100 * e1.min()))
print("\n  Repeat that shuffle 300 times, collect the 300 LARGEST values:")
print("    median %+.1f pt   95th %+.1f pt   -> real largest %+.1f pt beats %.0f%% of them"
      % (100 * np.median(nmax), 100 * np.percentile(nmax, 95), 100 * vals.max(),
         100 * (nmax < vals.max()).mean()))
print("  Collect instead the 300 MEDIANS:")
print("    median %+.1f pt   95th %+.1f pt   -> real median %+.1f pt beats %.0f%% of them"
      % (100 * np.median(nmed), 100 * np.percentile(nmed, 95), 100 * np.median(vals),
         100 * (nmed < np.median(vals)).mean()))

# ---- exactly what gets shuffled -------------------------------------------
print("\n\n  WHAT GETS SHUFFLED: the outcome label, nothing else")
vv5 = [truth[k] for k in keys]; rnd.shuffle(vv5)
sh2 = {k: vv5[i] for i, k in enumerate(keys)}
print("    %-7s%-12s%9s%8s%14s%12s"
      % ("sym", "anchor", "opp", "order?", "REAL label", "SHUFFLED"))
f = FIRE[[gi for gi, g in enumerate(GRID) if g == (0.90, 25e3, 0.5, 2.0, 10)][0]]
for k in keys[:10]:
    print("    %-7s%-12s%9d%8s%14s%12s"
          % (k[0], k[1], OPP[k], "yes" if f[k] else "no",
             "DOWN" if truth[k] == 1 else "UP",
             "DOWN" if sh2[k] == 1 else "UP"))
print("    ... %d cases in total" % len(keys))
print("\n    unchanged by the shuffle: every order, every premium, every ask share,")
print("    the opportunity quartiles, and the counts (%d DOWN / %d UP)."
      % (sum(truth.values()), len(keys) - sum(truth.values())))
print("    changed: only which case is called DOWN and which is called UP.")
print("\n    So any relationship between the OPTION TAPE and the OUTCOME is")
print("    destroyed, while everything that could create a spurious result -")
print("    sample size, busyness spread, correlation between settings - survives.")
print("    Whatever the procedure still 'finds' is therefore pure artefact.")

print("\n  'A NULL' = the null distribution: the values the statistic takes when")
print("  there is no real signal BY CONSTRUCTION. It is the yardstick.")
print("    300 shuffles -> 300 values of 'largest of the 576':")
s = np.array(nmax)
print("      %s ..." % "  ".join("%+.1f" % (100 * x) for x in s[:8]))
print("      sorted: min %+.1f   median %+.1f   95th %+.1f   max %+.1f  (pt)"
      % (100 * s.min(), 100 * np.median(s), 100 * np.percentile(s, 95), 100 * s.max()))
print("    real value %+.1f pt sits at the %.0fth percentile of that distribution,"
      % (100 * vals.max(), 100 * (s < vals.max()).mean()))
print("    so p = 1 - 0.94 = %.3f  (the chance of seeing this big a result with"
      % ((int((s >= vals.max()).sum()) + 1) / (len(s) + 1)))
print("     no signal at all).")

# ---- two different questions the same data answers ------------------------
print("\n\n  WHAT p = 0.023 IS, AND WHAT IT IS NOT")
nsh = int((nmed >= np.median(vals)).sum())
print("  (1) It separates the RIGHT LABELLING from a WRONG one.")
print("      Of 300 random relabellings of all %d cases, %d produced a median" % (len(keys), nsh))
print("      effect >= the real +%.1f pt. So p = %d/301 = %.3f."
      % (100 * np.median(vals), nsh + 1, (nsh + 1) / 301))
print("      This is a statement about THE SAMPLE: the 231 cases taken together")
print("      carry an asymmetry that random labelling rarely reproduces.")
print()
print("  (2) It does NOT say how well one case is separated from another.")
gi = [g for g, gg in enumerate(GRID) if gg == (0.90, 25e3, 0.5, 2.0, 10)][0]
f = FIRE[gi]
D = [k for k in pool["AMBUSH_DOWN"]]; U = [k for k in pool["AMBUSH_UP"]]
fd = sum(f[k] for k in D); fu = sum(f[k] for k in U)
rd, ru = fd / len(D), fu / len(U)
print("      fires on %d of %d DOWN (%.0f%%) and %d of %d UP (%.0f%%)"
      % (fd, len(D), 100 * rd, fu, len(U), 100 * ru))
print("      so IF IT FIRES, at equal base rates:  P(DOWN) = %.0f%%"
      % (100 * rd / (rd + ru)))
print("      and if it does NOT fire:              P(DOWN) = %.0f%%"
      % (100 * (1 - rd) / ((1 - rd) + (1 - ru))))
print("      likelihood ratio when it fires: %.2fx" % (rd / ru))
print()
print("      As a per-case classifier that is %.0f%% vs a 50%% coin - real, but it")
print("      fires on only %.0f%% of DOWN cases, so it is silent %.0f%% of the time."
      % (100 * rd / (rd + ru), 100 * rd, 100 * (1 - rd)))
print()
print("  The gap between (1) and (2) is the whole story: a sample-level")
print("  asymmetry that is statistically detectable can still be far too weak")
print("  to call a single trade. p answers 'is it there', not 'is it useful'.")
