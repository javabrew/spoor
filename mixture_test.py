"""DOWN vs a MIXTURE, and DOWN vs other DOWN. The user's correction.

Testing DOWN against innocent-only windows is the easy half of the problem and
not what a scanner meets. The realistic denominator is a MIXTURE: other big
movers (which also ramp) plus quiet names. And within the DOWN population, a
real spoor should scale with the SIZE of the move.

Marker: option premium in the last session as a multiple of that case's own
sessions 11-20 median - the only thing that survived today, and the only one
immune to the busyness confound.

TWO POOLS
  unscheduled  panel_signed.csv   AMBUSH_DOWN / AMBUSH_UP / CTRL
  scheduled    panel_sched.csv    EARN_GAP_DOWN / EARN_GAP_UP / EARN_QUIET
"""
import csv, random, statistics as st, sys
from collections import defaultdict
import numpy as np

BASE_LO, BASE_HI, NEAR = 11, 20, 1


def load(panel, both_sides=True):
    prem = defaultdict(lambda: defaultdict(float)); grp = {}; gap = {}
    for r in csv.DictReader(open(panel)):
        if r["side"] not in ("P", "C"):
            continue
        sb = int(r["sessions_before"] or -1)
        if sb < 1 or sb > BASE_HI:
            continue
        k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
        try:
            gap[k] = float(r["gap"] or 0)
            v, c = float(r["volume"] or 0), float(r["close"] or 0)
        except ValueError:
            continue
        if v > 0 and c > 0:
            prem[k][sb] += v * c * 100
    out = {}
    for k, d in prem.items():
        bm = st.median([d.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)])
        if bm <= 0:
            continue
        out[k] = (st.median([d.get(s, 0.0) for s in range(1, NEAR + 1)]) / bm,
                  grp[k], gap[k])
    return out


def auc(sv, yv):
    o = np.argsort(sv, kind="mergesort"); rk = np.empty(len(sv)); rk[o] = np.arange(1, len(sv) + 1)
    ss = sv[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = yv.sum()
    if n1 == 0 or n1 == len(yv):
        return None
    return (rk[yv == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(yv) - n1))


def boot_auc(sv, yv, nb=3000, seed=5):
    rnd = random.Random(seed); n = len(sv); bs = []
    for _ in range(nb):
        ix = np.array([rnd.randrange(n) for _ in range(n)])
        v = auc(sv[ix], yv[ix])
        if v is not None:
            bs.append(v)
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


def report(name, data, DN, UP, QT):
    print("\n\n  %s" % name)
    n = {g: sum(1 for v in data.values() if v[1] == g) for g in (DN, UP, QT)}
    print("    %s %d   %s %d   %s %d" % (DN, n[DN], UP, n[UP], QT, n[QT]))
    print("\n    median ramp (last session / own baseline)")
    for g in (DN, UP, QT):
        ks = [v[0] for v in data.values() if v[1] == g]
        if ks:
            print("      %-16s%7.2fx   n=%d" % (g, st.median(ks), len(ks)))
    print("\n    %-34s%9s%22s" % ("comparison", "AUC", "95% CI"))
    for lbl, negs in (("DOWN vs QUIET only (easy)", [QT]),
                      ("DOWN vs UP only (hard)", [UP]),
                      ("DOWN vs MIXTURE of UP+QUIET", [UP, QT])):
        sub = [v for v in data.values() if v[1] == DN or v[1] in negs]
        sv = np.array([v[0] for v in sub]); yv = np.array([1.0 if v[1] == DN else 0.0 for v in sub])
        a = auc(sv, yv)
        lo, hi = boot_auc(sv, yv)
        print("    %-34s%9.3f      [%.3f, %.3f]%s"
              % (lbl, a, lo, hi, "" if lo > 0.5 else "   <- CI spans 0.5"))
    # DOWN vs other DOWN: does the ramp scale with the SIZE of the drop?
    dn = sorted((v for v in data.values() if v[1] == DN), key=lambda v: v[0])
    if len(dn) >= 30:
        t = len(dn) // 3
        print("\n    WITHIN DOWN - does a bigger ramp mean a bigger drop?")
        for lab, ch in (("smallest ramp third", dn[:t]), ("middle third", dn[t:2 * t]),
                        ("largest ramp third", dn[2 * t:])):
            print("      %-22s ramp %6.2fx   median gap %7.2f%%   n=%d"
                  % (lab, st.median([c[0] for c in ch]),
                     st.median([c[2] for c in ch]), len(ch)))
        hi_, lo_ = dn[2 * t:], dn[:t]
        rnd = random.Random(3); bs = []
        for _ in range(4000):
            bs.append(st.median([hi_[rnd.randrange(len(hi_))][2] for _ in hi_])
                      - st.median([lo_[rnd.randrange(len(lo_))][2] for _ in lo_]))
        bs.sort()
        d = st.median([c[2] for c in hi_]) - st.median([c[2] for c in lo_])
        print("      top minus bottom third, median gap %+.2f pt  95%% CI [%+.2f, %+.2f]  %s"
              % (d, bs[100], bs[3899],
                 "scales" if bs[3899] < 0 else "does NOT scale with the move"))


report("UNSCHEDULED  (panel_signed.csv)", load("panel_signed.csv"),
       "AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
report("SCHEDULED EARNINGS  (panel_sched.csv)", load("panel_sched.csv"),
       "EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET")
