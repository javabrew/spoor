"""If it is silent on 70% of DOWN cases, is the firing 30% labelled correctly?

The user: "This may be OK: silent on 70% of DOWN cases. If the remaining 30%
labeled correctly, no?"

Right question. Silence costs nothing - you simply do not trade. What matters
is precision WHEN IT FIRES. But the 67% figure was computed DOWN-vs-UP only,
i.e. after already knowing an event was coming. A scanner meets innocent
windows too, and the fingerprint fires on 11% of them.

So: measure the fire rate on all three arms, then apply the TRUE frequencies.
And test the two-stage idea this suggests - first detect that an event is
coming (which works, CV 0.731), then use the order fingerprint for the side.
"""
import csv, math, random, statistics as st
from collections import defaultdict
from datetime import date
import numpy as np

NEAR, BASE_LO, BASE_HI = 10, 11, 20
ASK, PREM, BUILD, VIRGIN = 0.90, 25000.0, 0.50, 2.0
rowsby = defaultdict(list); oiseq = defaultdict(lambda: defaultdict(dict)); grp = {}
ivw = defaultdict(lambda: [0.0, 0.0]); clip = defaultdict(lambda: [0.0, 0])
for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > BASE_HI:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        oi = float(r["open_interest"] or 0); iv = float(r["iv"] or 0)
    except ValueError:
        continue
    if oi > 0:
        oiseq[k][r["contract"]][sb] = oi
    if v <= 0 or c <= 0:
        continue
    p = v * c * 100
    if sb <= NEAR:
        if 0.03 < iv < 6:
            ivw[k][0] += p * iv; ivw[k][1] += p
        clip[k][0] += p; clip[k][1] += 1
        if r["side"] == "P":
            rowsby[k].append(dict(sb=sb, v=v, p=p, a=a, b=b,
                                  con=r["contract"], exp=r["expiry"]))


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


FIRE2 = {}
for k in grp:
    hit = False
    anch = date.fromisoformat(k[1])
    for x in rowsby.get(k, []):
        tt = x["a"] + x["b"]
        if tt <= 0 or x["a"] / tt < ASK or x["p"] < PREM:
            continue
        o = oiseq[k].get(x["con"], {})
        pr, nx = o.get(x["sb"]), o.get(x["sb"] - 1)
        if pr is None or nx is None or ed(x["exp"]) <= anch:
            continue
        if nx - pr < BUILD * x["v"] or pr > VIRGIN * x["v"]:
            continue
        hit = True; break
    FIRE2[k] = hit

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
pool = {a: [k for k in grp if grp[k] == a and ivw[k][1] > 0] for a in ARMS}
print("  STAGE 2 ALONE - the order fingerprint, fire rate per arm\n")
print("    %-14s%8s%10s%9s" % ("arm", "cases", "fires", "rate"))
R = {}
for a in ARMS:
    ks = pool[a]; n = sum(1 for k in ks if FIRE2[k])
    R[a] = n / len(ks)
    print("    %-14s%8d%10d%8.0f%%" % (a, len(ks), n, 100 * R[a]))

# true frequencies per 10,000 scanned windows
B_DN, B_UP = 0.009, 0.012          # ambush down ~0.9/100; up slightly commoner
N = 10000.0
print("\n  IN A REAL UNIVERSE of %s scanned windows" % f"{int(N):,}")
print("  (ambush DOWN %.1f%%, ambush UP %.1f%%, innocent the rest)\n"
      % (100 * B_DN, 100 * B_UP))


def table(label, rates):
    nd, nu, nc = N * B_DN, N * B_UP, N * (1 - B_DN - B_UP)
    fd, fu, fc = nd * rates[0], nu * rates[1], nc * rates[2]
    tot = fd + fu + fc
    print("    %s" % label)
    print("      %-22s%12s%12s%12s" % ("", "windows", "fires", "of all fires"))
    for nm, n_, f_ in (("ambush DOWN", nd, fd), ("ambush UP", nu, fu),
                       ("innocent", nc, fc)):
        print("      %-22s%12s%12s%11.1f%%"
              % (nm, f"{int(n_):,}", f"{int(f_):,}", 100 * f_ / tot if tot else 0))
    print("      %-22s%12s%12s" % ("TOTAL fires", "", f"{int(tot):,}"))
    print("      precision on DOWN: %.1f%%   (needed for the put trade: 12.1%%)"
          % (100 * fd / tot if tot else 0))
    return fd / tot if tot else 0


p2 = table("STAGE 2 ONLY (order fingerprint)",
           (R["AMBUSH_DOWN"], R["AMBUSH_UP"], R["CTRL"]))

# ---- the two-stage idea: event detector first, then the fingerprint -------
X = {}
for k in grp:
    if ivw[k][1] <= 0 or clip[k][1] == 0:
        continue
    X[k] = (ivw[k][0] / ivw[k][1], math.log1p(clip[k][0] / clip[k][1]))
ks = [k for k in X if grp[k] in ARMS]
iv_v = np.array([X[k][0] for k in ks]); cl_v = np.array([X[k][1] for k in ks])
z = ((iv_v - iv_v.mean()) / iv_v.std() + (cl_v - cl_v.mean()) / cl_v.std())
S1 = dict(zip(ks, z))
print("\n  TWO STAGE: event detector (IV + clip) THEN the order fingerprint")
print("  stage-1 threshold swept; stage 2 is the fingerprint, unchanged\n")
print("    %-16s%9s%9s%9s%14s%12s"
      % ("stage-1 cut", "DOWN%", "UP%", "innoc%", "precision", "fires/10k"))
for q in (0, 50, 70, 85, 95):
    cut = np.percentile(z, q)
    rr = []
    for a in ARMS:
        kk = [k for k in pool[a] if k in S1]
        rr.append(sum(1 for k in kk if S1[k] >= cut and FIRE2[k]) / len(kk))
    nd, nu, nc = N * B_DN, N * B_UP, N * (1 - B_DN - B_UP)
    fd, fu, fc = nd * rr[0], nu * rr[1], nc * rr[2]
    tot = fd + fu + fc
    print("    %-16s%8.0f%%%8.0f%%%8.0f%%%13.1f%%%12.1f"
          % ("p%d of pool" % q, 100 * rr[0], 100 * rr[1], 100 * rr[2],
             100 * fd / tot if tot else 0, tot))
print("\n  NOTE the stage-1 cut is taken on a pool that is 44%% events by")
print("  construction, so its 'innocent' rate is measured on only %d windows."
      % len(pool["CTRL"]))

# ---- the zero that is doing all the work ----------------------------------
# At the p85 and p95 cuts, ZERO of 258 innocent windows fire. Precision is then
# fd / (fd + fu + 9790 * r_innocent) with r_innocent UNMEASURED. Observing 0 of
# 258 does not mean 0 - the 95% upper bound (rule of three, 3/n) is 1.16%, and
# 9,790 windows times 1.16% is 114 false fires, which swamps 17 true ones.
print("\n\n  THE ZERO IS DOING ALL THE WORK")
print("  0 of %d innocent windows fired. That bounds the rate, it does not"
      % len(pool["CTRL"]))
print("  measure it. 95%% upper bound by the rule of three: 3/%d = %.2f%%\n"
      % (len(pool["CTRL"]), 100 * 3.0 / len(pool["CTRL"])))
UB = 3.0 / len(pool["CTRL"])
print("    %-14s%9s%8s%10s%16s%16s"
      % ("stage-1 cut", "DOWN%", "UP%", "innoc obs", "precision @0%", "precision @UB"))
for q in (70, 85, 95):
    cut = np.percentile(z, q)
    rr = []
    for a in ARMS:
        kk = [k for k in pool[a] if k in S1]
        rr.append(sum(1 for k in kk if S1[k] >= cut and FIRE2[k]) / len(kk))
    nobs = sum(1 for k in pool["CTRL"] if k in S1 and S1[k] >= cut and FIRE2[k])
    nd, nu, nc = N * B_DN, N * B_UP, N * (1 - B_DN - B_UP)
    fd, fu = nd * rr[0], nu * rr[1]
    p_lo = fd / (fd + fu + nc * rr[2]) if (fd + fu + nc * rr[2]) else 0
    p_ub = fd / (fd + fu + nc * max(rr[2], UB))
    print("    p%-13d%8.0f%%%7.0f%%%10s%15.1f%%%15.1f%%"
          % (q, 100 * rr[0], 100 * rr[1], "%d/%d" % (nobs, len(pool["CTRL"])),
             100 * p_lo, 100 * p_ub))
print("\n  @0%% assumes the unobserved rate really is zero. @UB uses the 95%%")
print("  upper bound. Break-even for the put trade is 12.1%%.")
print("\n  So the two-stage filter is somewhere between 'clearly profitable' and")
print("  'exactly break-even', and %d innocent windows cannot tell us which."
      % len(pool["CTRL"]))
print("  To separate those we need the innocent arm measured at the 0.1%% level,")
print("  i.e. of order 3,000-10,000 innocent windows, not 258.")
