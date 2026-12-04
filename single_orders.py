"""NO AVERAGES. Individual orders inside DOWN cases.

The user: "share 0.4 who cares. You work on averages and aggregates. We need
subtle patterns."

Right. A case-level ask share of 0.40 can be one order at 98% at the ask plus a
hundred at 30%. Averaging destroys exactly the thing we are looking for, and
the 18 "reads UP" cases may each still contain a single sharp bearish order
that the case mean buried.

So: one row per CONTRACT-SESSION - the finest unit the daily panel has - and
a per-order fingerprint. No case means anywhere.

THE ORDER FINGERPRINT, all six clauses on the SAME contract-session:
  1  put
  2  ask share >= 0.90            lifted the offer, did not work the bid
  3  premium >= $25,000           real money, not a lottery ticket
  4  open interest RISES next session by >= 50% of the traded volume
                                  opened and held, not a day trade
  5  prior open interest <= 2x the traded volume
                                  a NEW position, not adding to a crowd
  6  expiry is after the anchor   the contract survives to pay
"""
import csv, math, statistics as st
from collections import defaultdict
from datetime import date

NEAR_MAX = 10
ASK_MIN, PREM_MIN, BUILD_FRAC, VIRGIN_MULT = 0.90, 25000.0, 0.50, 2.0
rowsby = defaultdict(list); oiseq = defaultdict(lambda: defaultdict(dict))
grp = {}; gap = {}


def ed(x):
    """panel_signed stores expiry as ISO (2025-02-21); panel_parts uses YYMMDD.
    Assuming YYMMDD here made date() raise, and a bare `except Exception:
    continue` swallowed it - silently discarding all 214 qualifying orders and
    printing a clean zero in every arm. A null from an unvalidated filter is
    indistinguishable from a null from the data."""
    x = x.strip()
    if "-" in x:
        return date.fromisoformat(x)
    return date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


for r in csv.DictReader(open("panel_signed.csv")):
    if r["side"] not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < 1 or sb > 20:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    try:
        v, c = float(r["volume"] or 0), float(r["close"] or 0)
        K, S, dte = float(r["strike"] or 0), float(r["spot"] or 0), float(r["dte"] or 0)
        a, b = float(r["ask_volume"] or 0), float(r["bid_volume"] or 0)
        oi = float(r["open_interest"] or 0); gap[k] = float(r["gap"] or 0)
    except ValueError:
        continue
    if oi > 0:
        oiseq[k][r["contract"]][sb] = oi
    if v <= 0 or c <= 0 or S <= 0 or sb > NEAR_MAX:
        continue
    rowsby[k].append(dict(sb=sb, date=r["date"], side=r["side"], K=K, S=S,
                          dte=dte, exp=r["expiry"], v=v, px=c, p=v * c * 100,
                          a=a, b=b, con=r["contract"], iv=float(r["iv"] or 0)))

hits = defaultdict(list)
for k, rs in rowsby.items():
    for x in rs:
        if x["side"] != "P":
            continue
        tt = x["a"] + x["b"]
        if tt <= 0 or x["a"] / tt < ASK_MIN or x["p"] < PREM_MIN:
            continue
        o = oiseq[k].get(x["con"], {})
        prior, nxt = o.get(x["sb"]), o.get(x["sb"] - 1)
        if prior is None or nxt is None:
            continue
        if nxt - prior < BUILD_FRAC * x["v"]:          # opened AND held
            continue
        if prior > VIRGIN_MULT * x["v"]:               # a NEW position
            continue
        if ed(x["exp"]) <= date.fromisoformat(k[1]):
            continue
        hits[k].append(dict(x, prior=prior, nxt=nxt,
                            ask=x["a"] / tt, build=nxt - prior,
                            otm=100 * (1 - x["K"] / x["S"])))

ARMS = ("AMBUSH_DOWN", "AMBUSH_UP", "CTRL")
pool = {a: [k for k in rowsby if grp[k] == a] for a in ARMS}
print("  SIX-CLAUSE ORDER FINGERPRINT, put side, within %d sessions of the anchor"
      % NEAR_MAX)
print("  ask>=%.0f%%, >=$%s, OI build >=%.0f%% of volume, prior OI <=%gx volume\n"
      % (100 * ASK_MIN, f"{int(PREM_MIN):,}", 100 * BUILD_FRAC, VIRGIN_MULT))
print("    %-14s%8s%12s%14s%16s" % ("arm", "cases", "with >=1", "% of cases", "orders found"))
for a in ARMS:
    ks = pool[a]
    w = [k for k in ks if hits[k]]
    print("    %-14s%8d%12d%13.0f%%%16d"
          % (a, len(ks), len(w), 100 * len(w) / len(ks) if ks else 0,
             sum(len(hits[k]) for k in w)))

# the question the averages could not answer
import importlib.util, io, contextlib
print("\n  THE POINT: do the cases whose AVERAGE pointed UP still contain one?")
spec = importlib.util.spec_from_file_location("m", "down_only_misreads.py")
m = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(m)
reads = {c["case"]: c["reads"] for c in m.CASES}
print("    %-16s%8s%12s%13s" % ("case average said", "cases", "with >=1 order", "% "))
for lab in ("DOWN", "MIXED", "UP"):
    ks = [k for k in pool["AMBUSH_DOWN"] if reads.get(k) == lab]
    w = [k for k in ks if hits[k]]
    print("    %-16s%8d%12d%12.0f%%"
          % (lab, len(ks), len(w), 100 * len(w) / len(ks) if ks else 0))

print("\n  EVERY ORDER FOUND IN A DOWN CASE - no aggregation")
print("    %-7s%-12s%7s%-5s%9s%7s%12s%5s%10s%6s%9s%9s"
      % ("sym", "trade date", "gap%", "", "strike", "OTM%", "expiry", "dte",
         "premium$", "ask%", "priorOI", "OIbuild"))
for k in sorted(pool["AMBUSH_DOWN"], key=lambda z: z[1]):
    for x in sorted(hits[k], key=lambda z: -z["p"]):
        print("    %-7s%-12s%7.1f%-5s%9.2f%6.1f%%%12s%5.0f%10s%6.0f%9s%9s"
              % (k[0], x["date"], gap[k], "", x["K"], x["otm"], x["exp"],
                 x["dte"], f"{int(x['p']):,}", 100 * x["ask"],
                 f"{int(x['prior']):,}", f"{int(x['build']):,}"))

# ---- the control that has killed everything else today --------------------
# A busier case has more contract-sessions and therefore more chances to
# contain ANY order. So the raw rate is confounded by opportunity. Two fixes:
#   (a) confidence intervals on the differences, resampling CASES
#   (b) stratify on the number of qualifying contract-sessions (the number of
#       chances), and on total option premium
import random
OPP = {k: sum(1 for x in rowsby[k] if x["side"] == "P" and (x["a"] + x["b"]) > 0)
       for k in rowsby}
ACT = {k: sum(x["p"] for x in rowsby[k]) for k in rowsby}
rate = lambda ks: sum(1 for k in ks if hits[k]) / len(ks) if ks else 0.0


def ci(A, B, nb=6000, seed=7):
    rnd = random.Random(seed); out = []
    for _ in range(nb):
        out.append(rate([A[rnd.randrange(len(A))] for _ in A])
                   - rate([B[rnd.randrange(len(B))] for _ in B]))
    out.sort()
    return out[int(.025 * nb)], out[int(.975 * nb)]


print("\n\n  (a) RAW DIFFERENCES, 95%% CI resampling cases")
for a, b, lab in (("AMBUSH_DOWN", "CTRL", "DOWN - innocent"),
                  ("AMBUSH_DOWN", "AMBUSH_UP", "DOWN - UP  (direction)"),
                  ("AMBUSH_UP", "CTRL", "UP - innocent")):
    d = rate(pool[a]) - rate(pool[b])
    lo, hi = ci(pool[a], pool[b])
    print("    %-26s%+7.1f pt   95%% CI [%+.1f, %+.1f]%s"
          % (lab, 100 * d, 100 * lo, 100 * hi,
             "   CI excludes 0" if (lo > 0 or hi < 0) else ""))

print("\n  (b) STRATIFIED on OPPORTUNITY - number of signed put contract-sessions")
allk = [k for a in ARMS for k in pool[a]]
q = sorted(OPP[k] for k in allk)
cuts = [q[int(f * len(q))] for f in (.25, .5, .75)]
bnd = lambda k: sum(1 for c in cuts if OPP[k] >= c)
print("    %-22s%8s%10s%10s%10s" % ("opportunity quartile", "nDOWN", "DOWN%", "nCTRL", "CTRL%"))
num = den = 0.0; strata = []
for q_ in range(4):
    D = [k for k in pool["AMBUSH_DOWN"] if bnd(k) == q_]
    C = [k for k in pool["CTRL"] if bnd(k) == q_]
    if len(D) < 5 or len(C) < 5:
        continue
    strata.append((D, C, len(D)))
    num += len(D) * (rate(D) - rate(C)); den += len(D)
    print("    Q%-21d%8d%9.0f%%%10d%9.0f%%" % (q_ + 1, len(D), 100 * rate(D), len(C), 100 * rate(C)))
if den:
    rnd = random.Random(3); bs = []
    for _ in range(6000):
        n2 = d2 = 0.0
        for D, C, w in strata:
            a_ = [D[rnd.randrange(len(D))] for _ in D]
            b_ = [C[rnd.randrange(len(C))] for _ in C]
            n2 += w * (rate(a_) - rate(b_)); d2 += w
        bs.append(n2 / d2)
    bs.sort()
    print("    opportunity-matched DOWN - CTRL  %+.1f pt   95%% CI [%+.1f, %+.1f]"
          % (100 * num / den, 100 * bs[150], 100 * bs[5849]))

print("\n  (c) STRATIFIED on OPPORTUNITY - DOWN vs UP, the directional claim")
print("    %-22s%8s%10s%10s%10s" % ("opportunity quartile", "nDOWN", "DOWN%", "nUP", "UP%"))
num = den = 0.0; strata = []
for q_ in range(4):
    D = [k for k in pool["AMBUSH_DOWN"] if bnd(k) == q_]
    U = [k for k in pool["AMBUSH_UP"] if bnd(k) == q_]
    if len(D) < 5 or len(U) < 5:
        continue
    strata.append((D, U, len(D)))
    num += len(D) * (rate(D) - rate(U)); den += len(D)
    print("    Q%-21d%8d%9.0f%%%10d%9.0f%%" % (q_ + 1, len(D), 100 * rate(D), len(U), 100 * rate(U)))
if den:
    rnd = random.Random(4); bs = []
    for _ in range(6000):
        n2 = d2 = 0.0
        for D, U, w in strata:
            a_ = [D[rnd.randrange(len(D))] for _ in D]
            b_ = [U[rnd.randrange(len(U))] for _ in U]
            n2 += w * (rate(a_) - rate(b_)); d2 += w
        bs.append(n2 / d2)
    bs.sort()
    print("    opportunity-matched DOWN - UP    %+.1f pt   95%% CI [%+.1f, %+.1f]%s"
          % (100 * num / den, 100 * bs[150], 100 * bs[5849],
             "   SURVIVES" if bs[150] > 0 else "   does not survive"))
