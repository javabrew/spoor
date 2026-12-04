"""A NATIVE call-side trace for UP gaps. Not a mirror of the put version.

The user: "What do you look at for calls / UP gap trace?" Answer was: nothing.
Every clause of the TRACE specifies a PUT, so the UP arm has only ever been a
control for a put-side filter, never something we look FOR. The one call
attempt on record was a MIRROR, and wing-asymmetry says a mirror is wrong:

  put wing   background = protective BUYING by holders    (near-money, large)
  call wing  background = covered SELLING + retail speculation (far-OTM cheap)

So "bought at the ask, OTM, size" means opposite things on the two wings. On
puts it stands out against hedgers. On calls it IS the retail background.

THE NATIVE CALL CLAUSES - what should separate an informed call buyer from the
speculator crowd they hide in:
  1  call, bought at the ask (>60%)        - same as puts, necessary not sufficient
  2  >= $25,000 premium                    - dollar test, never contract count
  3  LOW REACH: strike INSIDE the implied move, reach <= 0.5
     This is the inversion. Retail buys far-OTM lottery tickets; an informed
     buyer who knows the size buys inside it. On the put wing the hedger
     background is near-money so the sign flips.
  4  expiry AFTER the anchor               - the contract survives to pay
  5  OI builds next session                - opened and held, not day-traded
  6  NO covered-writer flow at that strike that bar - the buyer lifted an
     offer rather than meeting a seller. On the call wing this is the key
     clause and has no put analogue.

Scored both ways round: does it fire more before UP gaps (its own hypothesis)
and, as a control, does the PUT trace fire more before DOWN gaps on the same
cases. Opportunity-matched, because busier cases contain more of everything.
"""
import csv, math, random, statistics as st
from collections import defaultdict
from datetime import date

MEAS_LO, MEAS_HI, PREM_MIN, ASK_MIN, REACH_MAX = 1, 7, 25000.0, 0.60, 0.5


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


spot_at = defaultdict(dict); bars = defaultdict(list)
oi_by = defaultdict(lambda: defaultdict(dict))
grp = {}; dates = defaultdict(set)
for r in csv.DictReader(open("panel_parts.csv")):
    if r["grp"] not in ("DOWN", "UP", "CTRL"):
        continue
    k = (r["sym"], r["anchor"])
    if r["date"] >= r["anchor"]:
        continue
    grp[k] = r["grp"]; dates[k].add(r["date"])
    if r["side"] == "EQ":
        c = f(r["close"])
        if c:
            spot_at[k][r["ts"]] = c
        continue
    v, c = f(r["volume"], 0.0) or 0.0, f(r["close"], 0.0) or 0.0
    oi = f(r["open_interest"], 0.0) or 0.0
    if oi > 0:
        oi_by[k][r["contract"]][r["date"]] = oi
    if v <= 0 or c <= 0:
        continue
    bars[k].append(dict(ts=r["ts"], date=r["date"], side=r["side"], con=r["contract"],
                        K=f(r["strike"], 0.0) or 0.0, v=v, p=v * c * 100,
                        a=f(r["ask_volume"]), b=f(r["bid_volume"]),
                        iv=f(r["iv"], 0.0) or 0.0, exp=r["expiry"]))
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i

CALL, PUT = defaultdict(list), defaultdict(list)
for k, bs in bars.items():
    by_ts = defaultdict(list)
    for x in bs:
        by_ts[x["ts"]].append(x)
    anch = date.fromisoformat(k[1])
    for ts, group in by_ts.items():
        S = spot_at[k].get(ts)
        if not S:
            continue
        for x in group:
            sp = span.get((k, x["date"]))
            if not sp or not (MEAS_LO <= sp <= MEAS_HI) or x["p"] < PREM_MIN:
                continue
            tt = (x["a"] or 0) + (x["b"] or 0)
            if tt <= 0 or (x["a"] or 0) / tt <= ASK_MIN:
                continue
            try:
                dte = max((ed(x["exp"]) - date.fromisoformat(x["date"])).days, 1)
                if ed(x["exp"]) <= anch:
                    continue
            except Exception:
                continue
            o = oi_by[k].get(x["con"], {})
            later = [d for d in o if d > x["date"]]
            if not later or o[max(later)] < o.get(x["date"], 0) + 0.5 * x["v"]:
                continue
            im = S * x["iv"] * math.sqrt(dte / 365.0) if x["iv"] > 0.03 else None
            if x["side"] == "C":
                if x["K"] <= S or not im:
                    continue
                if (x["K"] - S) / im > REACH_MAX:          # clause 3, the inversion
                    continue
                # clause 6: no covered-writer flow at this strike this bar
                writer = False
                for y in group:
                    if y["side"] != "C" or y["con"] != x["con"]:
                        continue
                    yt = (y["a"] or 0) + (y["b"] or 0)
                    if yt > 0 and (y["b"] or 0) / yt > 0.60:
                        writer = True; break
                if writer:
                    continue
                CALL[k].append(dict(x, reach=(x["K"] - S) / im))
            else:
                if x["K"] >= S:
                    continue
                off = False
                for y in group:
                    if y["con"] == x["con"] or y["side"] != "P":
                        continue
                    yt = (y["a"] or 0) + (y["b"] or 0)
                    if yt > 0 and (y["b"] or 0) / yt > 0.60 and 0.4 <= y["v"] / x["v"] <= 2.5:
                        off = True; break
                if not off:
                    PUT[k].append(x)

OPPC = defaultdict(int); OPPP = defaultdict(int)
for k, bs in bars.items():
    for x in bs:
        sp = span.get((k, x["date"]))
        if not sp or not (MEAS_LO <= sp <= MEAS_HI):
            continue
        if (x["a"] or 0) + (x["b"] or 0) <= 0:
            continue
        (OPPC if x["side"] == "C" else OPPP)[k] += 1



# ---- MEANINGFUL PUT, not "put only" ---------------------------------------
# The user: 'not "put only", meaningful put'. Correct - "put only" means the
# absence of a call trace, so a case with $5M of put traces and $80k of call
# traces lands in "both fired" and gets averaged against its opposite. That
# threw away the strongest cases and used 66 of 182 signal-bearing cases.
#
# DOMINANCE instead of the binary:
#     put_dom = put trace dollars / (put + call trace dollars)
# 1.0 = purely put, 0.5 = balanced, 0.0 = purely call. And separately a SIZE
# test, because "meaningful" can also mean large in absolute terms.
import numpy as np

usable = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
EV = [k for k in usable if grp[k] in ("DOWN", "UP")]
CT = [k for k in usable if grp[k] == "CTRL"]
dom, sz = {}, {}
for k in usable:
    pp = sum(x["p"] for x in PUT[k]); pc = sum(x["p"] for x in CALL[k])
    if pp + pc <= 0:
        continue
    dom[k] = pp / (pp + pc)
    sz[k] = pp
SIG = [k for k in EV if k in dom]
print("  %d event cases carry a trace on at least one wing (of %d usable)"
      % (len(SIG), len(EV)))
print("  put_dom = put trace $ / (put + call trace $)\n")

print("  P(DOWN) BY PUT DOMINANCE")
print("    %-22s%9s%8s%8s%11s" % ("put_dom band", "cases", "DOWN", "UP", "P(DOWN)"))
bands = [(0.90, 1.01, "0.90-1.00  put-dom"), (0.70, 0.90, "0.70-0.90"),
         (0.30, 0.70, "0.30-0.70  balanced"), (0.10, 0.30, "0.10-0.30"),
         (-0.01, 0.10, "0.00-0.10  call-dom")]
for lo, hi, lab in bands:
    ks = [k for k in SIG if lo <= dom[k] < hi]
    if not ks:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN")
    print("    %-22s%9d%8d%8d%10.0f%%" % (lab, len(ks), d, len(ks) - d, 100 * d / len(ks)))
bd = sum(1 for k in SIG if grp[k] == "DOWN") / len(SIG)
print("    %-22s%9d%24.0f%%  <- base" % ("all signal cases", len(SIG), 100 * bd))


def auc(s, t):
    o = np.argsort(s, kind="mergesort"); rk = np.empty(len(s)); rk[o] = np.arange(1, len(s) + 1)
    ss = s[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = t.sum()
    return (rk[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(t) - n1))


v = np.array([dom[k] for k in SIG]); y = np.array([1.0 if grp[k] == "DOWN" else 0.0 for k in SIG])
a = auc(v, y)
rnd = random.Random(5); bs = []
for _ in range(6000):
    ix = np.array([rnd.randrange(len(v)) for _ in range(len(v))])
    if 0 < y[ix].sum() < len(ix):
        bs.append(auc(v[ix], y[ix]))
bs.sort()
print("\n    put_dom as a continuous predictor of DOWN: AUC %.3f  95%% CI [%.3f, %.3f]%s"
      % (a, bs[150], bs[5849], "   SEPARATES" if bs[150] > 0.5 else ""))

print("\n  AND A SIZE TEST - is the PUT side large in absolute terms?")
print("    %-26s%9s%8s%11s" % ("put trace $ in the case", "cases", "DOWN", "P(DOWN)"))
for lo, hi, lab in ((0, 1e5, "under $100k"), (1e5, 5e5, "$100k - $500k"),
                    (5e5, 2e6, "$500k - $2M"), (2e6, 1e18, "over $2M")):
    ks = [k for k in SIG if lo <= sz[k] < hi]
    if len(ks) < 5:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN")
    print("    %-26s%9d%8d%10.0f%%" % (lab, len(ks), d, 100 * d / len(ks)))

print("\n  THE COMBINATION: put-dominant AND large")
for dmin, smin, lab in ((0.70, 5e5, "put_dom>=0.70 and >=$500k"),
                        (0.90, 5e5, "put_dom>=0.90 and >=$500k"),
                        (0.70, 2e6, "put_dom>=0.70 and >=$2M")):
    ks = [k for k in SIG if dom[k] >= dmin and sz[k] >= smin]
    ct = [k for k in CT if k in dom and dom[k] >= dmin and sz[k] >= smin]
    if len(ks) < 5:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN")
    print("    %-30s%4d cases  %2d DOWN  P(DOWN) %.0f%%   fires on %d of %d CTRL"
          % (lab, len(ks), d, 100 * d / len(ks), len(ct), len(CT)))
