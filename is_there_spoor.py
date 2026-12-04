"""IS THERE A TRACE OF SPOOR?

Not "can we predict", not "which direction", not "is it tradeable". Only:
does a pre-event informed footprint EXIST, measurably, against windows where
nothing is happening?

THE TEST - one number per case, no fitting, no threshold chosen afterwards:
    does the case contain a qualifying pre-event option PURCHASE?
    qualifying = ask share >= 65% (bought, not sold), open interest BUILDS the
    next session (a new position, not a round trip), >= $5,000 premium,
    1-20 sessions before the anchor, dte > 1.

THREE ARMS, collected the same way:
    AMBUSH_DOWN  unscheduled down gaps      - where spoor should be
    AMBUSH_UP    unscheduled up gaps        - is the trace direction-specific?
    CTRL         innocent windows           - no 8-K +-3d, no big move -28/+10d,
                                              price-matched, one per company

TWO CONTROLS THAT DECIDE IT:
    1. the CALL side. If calls separate as well as puts, the trace is "more
       option activity near an event", not informed put buying.
    2. the UP arm. If up gaps show the same put footprint, the trace detects
       that SOMETHING is coming, never what.

Anchor-day rows (sessions_before == 0) are dropped: they are the outcome.
Open interest <= 0 is MISSING data, not zero.
"""
import csv, math, random, sys
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


CON = defaultdict(dict); grp = {}
for r in csv.DictReader(open(PANEL)):
    sb = int(r["sessions_before"])
    if sb == 0:
        continue
    oi = f(r["open_interest"])
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    CON[(r["sym"], r["anchor"], r["contract"])][sb] = dict(
        oi=(oi if oi > 0 else None), v=f(r["volume"]), a=f(r["ask_volume"]),
        b=f(r["bid_volume"]), side=r["side"], dte=f(r["dte"]), c=f(r["close"]))

FLOOR = 5000.0
fires = defaultdict(lambda: defaultdict(bool))     # case -> side -> fired
for (sym, anch, con), days in CON.items():
    side = next(iter(days.values()))["side"]
    for sb, rr in days.items():
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or not (1 <= sb <= 20):
            continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"] / tt < 0.65:
            continue
        nxt = days.get(sb - 1)
        if not nxt or nxt["oi"] is None or rr["oi"] is None:
            continue
        if nxt["oi"] - rr["oi"] <= 0:
            continue
        if rr["v"] * rr["c"] * 100 < FLOOR:
            continue
        fires[(sym, anch)][side] = True

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
cases = {a: sorted(k for k in grp if grp[k] == a) for a in ARMS}


def rate(ks, side):
    return sum(1 for k in ks if fires[k][side]) / len(ks)


def boot_diff(A, B, side, n=6000, seed=3):
    """CI on the DIFFERENCE in rates, resampling CASES in both arms"""
    rnd = random.Random(seed); out = []
    for _ in range(n):
        a = [A[rnd.randrange(len(A))] for _ in A]
        b = [B[rnd.randrange(len(B))] for _ in B]
        out.append(rate(a, side) - rate(b, side))
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


print("  %s   FLOOR $%s   qualifying = bought + OI build + size\n"
      % (PANEL, f"{int(FLOOR):,}"))
print("  share of cases containing a qualifying pre-event PURCHASE")
print("  %-14s%8s%12s%12s" % ("arm", "cases", "PUT side", "CALL side"))
for a in ARMS:
    print("  %-14s%8d%11.0f%%%11.0f%%"
          % (a, len(cases[a]), 100 * rate(cases[a], "P"), 100 * rate(cases[a], "C")))

print("\n  DIFFERENCES vs the innocent control, 95%% CI on the difference")
print("  %-26s%12s%22s" % ("comparison", "difference", "95% CI"))
for a in ("AMBUSH_DOWN", "AMBUSH_UP"):
    for side, nm in (("P", "puts"), ("C", "calls")):
        d = rate(cases[a], side) - rate(cases["CTRL"], side)
        lo, hi = boot_diff(cases[a], cases["CTRL"], side)
        star = "  <- CI excludes 0" if lo > 0 or hi < 0 else ""
        print("  %-26s%+11.0f pt   [%+.0f, %+.0f] pt%s"
              % (f"{a} {nm}", 100 * d, 100 * lo, 100 * hi, star))

print("\n  CONTROL 1 - is it specific to PUTS?  (put rate minus call rate, same cases)")
for a in ARMS:
    d = rate(cases[a], "P") - rate(cases[a], "C")
    print("    %-14s%+5.0f pt" % (a, 100 * d))

print("\n  CONTROL 2 - is it specific to DOWN?  (put footprint, DOWN vs UP)")
d = rate(cases["AMBUSH_DOWN"], "P") - rate(cases["AMBUSH_UP"], "P")
lo, hi = boot_diff(cases["AMBUSH_DOWN"], cases["AMBUSH_UP"], "P")
print("    DOWN minus UP %+5.0f pt   [%+.0f, %+.0f] pt   %s"
      % (100 * d, 100 * lo, 100 * hi,
         "direction-specific" if lo > 0 else "NOT direction-specific"))

# ---- the test that actually decides it -------------------------------------
# Control 2 above compared PUT rates between DOWN and UP, but calls are
# elevated in DOWN too (73% vs 57%). So a higher put rate before down gaps
# proves nothing on its own: down gaps are simply larger events. The question
# is whether the PUT-MINUS-CALL balance tilts toward puts before down moves.
# That is a difference in differences, and it needs its own CI.
def boot_did(A, B, n=6000, seed=4):
    rnd = random.Random(seed); out = []
    for _ in range(n):
        a = [A[rnd.randrange(len(A))] for _ in A]
        b = [B[rnd.randrange(len(B))] for _ in B]
        out.append((rate(a, "P") - rate(a, "C")) - (rate(b, "P") - rate(b, "C")))
    out.sort()
    return out[int(.025 * n)], out[int(.975 * n)]


print("\n  THE DECIDING TEST - difference in differences")
print("  (put rate - call rate) in the event arm, minus the same in the control")
print("  a real PUT trace tilts this positive; pure extra activity leaves it at 0\n")
base = rate(cases["AMBUSH_DOWN"], "P") - rate(cases["AMBUSH_DOWN"], "C")
for a, b in (("AMBUSH_DOWN", "CTRL"), ("AMBUSH_UP", "CTRL"), ("AMBUSH_DOWN", "AMBUSH_UP")):
    d = ((rate(cases[a], "P") - rate(cases[a], "C"))
         - (rate(cases[b], "P") - rate(cases[b], "C")))
    lo, hi = boot_did(cases[a], cases[b])
    print("    %-28s %+5.0f pt   [%+.0f, %+.0f] pt   %s"
          % (f"{a} vs {b}", 100 * d, 100 * lo, 100 * hi,
             "TILT" if (lo > 0 or hi < 0) else "no tilt"))
print("\n  so: event windows carry more option buying on BOTH wings, and the")
print("  put/call balance is the same as in innocent windows.")

# ---- the confound the DiD cannot rule out ----------------------------------
# Controls were matched on PRICE only, not on option activity. A both-wings
# elevation is exactly what a liquidity difference produces: busier names have
# more $5k+ purchases of everything. Measure baseline activity directly.
import statistics as stt
act = defaultdict(lambda: [0.0, 0])          # case -> [total premium, contracts]
for (sym, anch, con), days in CON.items():
    hit = False
    for sb, rr in days.items():
        if 1 <= sb <= 20 and rr["v"] > 0 and rr["c"] > 0:
            act[(sym, anch)][0] += rr["v"] * rr["c"] * 100
            hit = True
    if hit:
        act[(sym, anch)][1] += 1
print("\n\n  CONFOUND CHECK - were the arms equally active to begin with?")
print("  (all pre-event option flow, both sides, no purchase filter)\n")
print("  %-14s%8s%18s%16s" % ("arm", "cases", "med premium $", "med contracts"))
for a in ARMS:
    pr = sorted(act[k][0] for k in cases[a])
    nc = sorted(act[k][1] for k in cases[a])
    print("  %-14s%8d%18s%16d"
          % (a, len(cases[a]), f"{int(stt.median(pr)):,}", int(stt.median(nc))))
rnd = random.Random(7)
A, B = cases["AMBUSH_DOWN"], cases["CTRL"]
d = stt.median([act[k][0] for k in A]) / max(stt.median([act[k][0] for k in B]), 1)
bs = []
for _ in range(4000):
    a = [act[A[rnd.randrange(len(A))]][0] for _ in A]
    b = [act[B[rnd.randrange(len(B))]][0] for _ in B]
    bs.append(stt.median(a) / max(stt.median(b), 1))
bs.sort()
print("\n  DOWN / CTRL median premium ratio  %.2fx   95%% CI [%.2f, %.2f]"
      % (d, bs[100], bs[3899]))
print("  if this is well above 1, the +29 pt purchase gap is a BUSYNESS gap")

# ---- re-ask the question with the arms MATCHED on baseline activity --------
# 12.85x apart on busyness makes the raw comparison meaningless. Match each
# DOWN case to control cases in the same baseline-premium decile and compare
# purchase rates only WITHIN those strata.
allc = [(k, act[k][0], grp[k]) for a in ARMS for k in cases[a]]
pool = sorted(x[1] for x in allc)
cuts = [pool[int(q * len(pool) / 8)] for q in range(1, 8)]


def band(v):
    return sum(1 for c in cuts if v >= c)


print("\n\n  MATCHED ON BASELINE ACTIVITY - purchase rate within premium octiles")
print("  %-28s%10s%10s%12s%12s" % ("baseline premium band", "nDOWN", "nCTRL",
                                   "DOWN put%", "CTRL put%"))
num = den = 0.0; pairs = []
for bnd in range(8):
    D = [k for k in cases["AMBUSH_DOWN"] if band(act[k][0]) == bnd]
    C = [k for k in cases["CTRL"] if band(act[k][0]) == bnd]
    if len(D) < 5 or len(C) < 5:
        continue
    rd, rc = rate(D, "P"), rate(C, "P")
    w = len(D)
    num += w * (rd - rc); den += w
    pairs.append((D, C, w))
    lo_ = f"{cuts[bnd-1]:,.0f}" if bnd else "0"
    hi_ = f"{cuts[bnd]:,.0f}" if bnd < 7 else "inf"
    print("  $%-27s%10d%10d%11.0f%%%11.0f%%"
          % (f"{lo_} - {hi_}", len(D), len(C), 100 * rd, 100 * rc))
mw = num / den if den else 0.0
rnd2 = random.Random(13); bs2 = []
for _ in range(4000):
    n2 = d2 = 0.0
    for D, C, w in pairs:
        a = [D[rnd2.randrange(len(D))] for _ in D]
        b = [C[rnd2.randrange(len(C))] for _ in C]
        n2 += w * (rate(a, "P") - rate(b, "P")); d2 += w
    bs2.append(n2 / d2)
bs2.sort()
print("\n  activity-matched DOWN minus CTRL, puts:  %+.0f pt   95%% CI [%+.0f, %+.0f] pt"
      % (100 * mw, 100 * bs2[100], 100 * bs2[3899]))
print("  unmatched it was +29 pt [+18, +41]")
print("\n  ANSWER: %s"
      % ("a trace SURVIVES matching on activity"
         if bs2[100] > 0 else
         "NO trace survives matching on activity - the raw gap was busyness"))
