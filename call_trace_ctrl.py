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

D = [k for k in bars if grp[k] == "DOWN"]; U = [k for k in bars if grp[k] == "UP"]
print("  %d cases: %d DOWN / %d UP\n" % (len(bars), len(D), len(U)))


def matched(A, B, hits, opp, nb=6000, seed=11):
    rate = lambda ks: sum(1 for k in ks if hits[k]) / len(ks) if ks else 0.0
    q = sorted(opp[k] for k in A + B)
    cuts = [q[int(x * len(q))] for x in (.25, .5, .75)]
    bnd = lambda k: sum(1 for c in cuts if opp[k] >= c)
    strata = [(a, b, len(a)) for a, b in
              [([k for k in A if bnd(k) == g], [k for k in B if bnd(k) == g]) for g in range(4)]
              if len(a) >= 5 and len(b) >= 5]
    if not strata:
        return None
    pt = sum(w * (rate(a) - rate(b)) for a, b, w in strata) / sum(w for *_, w in strata)
    rnd = random.Random(seed); bs2 = []
    for _ in range(nb):
        n2 = d2 = 0.0
        for a, b, w in strata:
            x = [a[rnd.randrange(len(a))] for _ in a]
            y = [b[rnd.randrange(len(b))] for _ in b]
            n2 += w * (rate(x) - rate(y)); d2 += w
        bs2.append(n2 / d2)
    bs2.sort()
    return pt, bs2[int(.025 * nb)], bs2[int(.975 * nb)], rate(A), rate(B)


print("  %-34s%9s%9s%11s%22s" % ("filter / hypothesis", "fires UP", "fires DN", "matched", "95% CI"))
r = matched(U, D, CALL, OPPC)
if r:
    print("  %-34s%8.0f%%%8.0f%%%10.1f pt   [%+.1f, %+.1f]%s"
          % ("CALL trace -> UP gap", 100 * r[3], 100 * r[4], 100 * r[0],
             100 * r[1], 100 * r[2], "   SURVIVES" if r[1] > 0 else ""))
r2 = matched(D, U, PUT, OPPP)
if r2:
    print("  %-34s%8.0f%%%8.0f%%%10.1f pt   [%+.1f, %+.1f]%s"
          % ("PUT trace -> DOWN gap (control)", 100 * r2[4], 100 * r2[3], 100 * r2[0],
             100 * r2[1], 100 * r2[2], "   SURVIVES" if r2[1] > 0 else ""))
nc = sum(len(v) for v in CALL.values()); npu = sum(len(v) for v in PUT.values())
print("\n  %d call traces across %d cases   |   %d put traces across %d cases"
      % (nc, sum(1 for k in CALL if CALL[k]), npu, sum(1 for k in PUT if PUT[k])))
if nc:
    rr = [x["reach"] for v in CALL.values() for x in v]
    print("  call-trace reach: median %.2f (clause caps at %.1f)" % (st.median(rr), REACH_MAX))

# ---- is the put result DIRECTION, or just more flow on DOWN cases? --------
# Both wings fire more on DOWN cases (puts 50/34, calls 46/38). If DOWN cases
# simply carry more qualifying flow of every kind, the put trace's +12.1 pt is
# the magnitude signal again, not direction. The separator is PUT MINUS CALL
# within the SAME case - a case is its own control, so "more flow here" cancels.
print("\n\n  IS IT DIRECTION, OR JUST MORE FLOW ON DOWN CASES?")
both = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
Db = [k for k in both if grp[k] == "DOWN"]; Ub = [k for k in both if grp[k] == "UP"]
hasP = lambda k: 1 if PUT[k] else 0
hasC = lambda k: 1 if CALL[k] else 0
print("    %-30s%10s%10s%12s" % ("", "DOWN", "UP", "difference"))
print("    %-30s%9.0f%%%9.0f%%%11.1f pt"
      % ("cases with a PUT trace", 100 * sum(hasP(k) for k in Db) / len(Db),
         100 * sum(hasP(k) for k in Ub) / len(Ub),
         100 * (sum(hasP(k) for k in Db) / len(Db) - sum(hasP(k) for k in Ub) / len(Ub))))
print("    %-30s%9.0f%%%9.0f%%%11.1f pt"
      % ("cases with a CALL trace", 100 * sum(hasC(k) for k in Db) / len(Db),
         100 * sum(hasC(k) for k in Ub) / len(Ub),
         100 * (sum(hasC(k) for k in Db) / len(Db) - sum(hasC(k) for k in Ub) / len(Ub))))

# within-case: put traces minus call traces, and the share of trace premium
tilt = {}
for k in both:
    np_, nc_ = len(PUT[k]), len(CALL[k])
    pp = sum(x["p"] for x in PUT[k]); pc = sum(x["p"] for x in CALL[k])
    if np_ + nc_ == 0:
        continue
    tilt[k] = dict(cnt=(np_ - nc_) / (np_ + nc_),
                   dol=((pp - pc) / (pp + pc)) if (pp + pc) > 0 else 0.0,
                   only_put=1 if (np_ > 0 and nc_ == 0) else 0)
A = [k for k in Db if k in tilt]; B = [k for k in Ub if k in tilt]


def boot(fn, nb=6000, seed=7):
    rnd = random.Random(seed); o = []
    for _ in range(nb):
        o.append(fn([A[rnd.randrange(len(A))] for _ in A])
                 - fn([B[rnd.randrange(len(B))] for _ in B]))
    o.sort()
    return fn(A) - fn(B), o[int(.025 * nb)], o[int(.975 * nb)]


print("\n    WITHIN-CASE PUT-MINUS-CALL  (a case is its own control,")
print("    so 'more flow on DOWN cases' cancels)   n = %d DOWN / %d UP" % (len(A), len(B)))
for key, lab in (("cnt", "trace COUNT tilt to puts"), ("dol", "trace DOLLAR tilt to puts"),
                 ("only_put", "put traces but NO call trace")):
    fn = lambda ks, kk=key: st.median([tilt[k][kk] for k in ks]) if kk != "only_put" \
        else sum(tilt[k][kk] for k in ks) / len(ks)
    d, lo, hi = boot(fn, seed=hash(key) % 997)
    unit = " pt" if key == "only_put" else ""
    sc = 100 if key == "only_put" else 1
    print("      %-32s DOWN %6.2f  UP %6.2f   diff %+6.2f%s  [%+.2f, %+.2f]%s"
          % (lab, sc * fn(A), sc * fn(B), sc * d, unit, sc * lo, sc * hi,
             "   REAL" if (lo > 0 or hi < 0) else "   flat"))

# ---- drop the ambiguous cases: keep only ONE-SIDED signals ----------------
# The user: "remove those that are BOTH UP and DOWN, and compare." If both
# wings fire the case says nothing, so it should not dilute either arm. Keep
# only cases where exactly ONE wing fired and ask what the outcome was.
print("\n\n  ONE-SIDED CASES ONLY - both-wings-fired cases removed")
cells = {"put only": [], "call only": [], "both": [], "neither": []}
for k in both:
    p, c = bool(PUT[k]), bool(CALL[k])
    cells["both" if (p and c) else "put only" if p else "call only" if c else "neither"].append(k)
print("    %-14s%8s%9s%9s%12s" % ("cell", "cases", "DOWN", "UP", "P(its call)"))
for nm in ("put only", "call only", "both", "neither"):
    ks = cells[nm]
    if not ks:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN"); u = len(ks) - d
    own = (d / len(ks)) if nm in ("put only", "both") else (u / len(ks))
    lab = "P(DOWN)" if nm in ("put only", "both", "neither") else "P(UP)"
    print("    %-14s%8d%9d%9d%9.0f%%  %s" % (nm, len(ks), d, u, 100 * own, lab))

base_d = sum(1 for k in both if grp[k] == "DOWN") / len(both)
print("\n    base rate in this pool: P(DOWN) = %.0f%%" % (100 * base_d))

PO, CO = cells["put only"], cells["call only"]
if len(PO) >= 10 and len(CO) >= 10:
    pd_ = sum(1 for k in PO if grp[k] == "DOWN") / len(PO)
    cu_ = sum(1 for k in CO if grp[k] == "UP") / len(CO)
    rnd = random.Random(5); o = []
    for _ in range(6000):
        a = [PO[rnd.randrange(len(PO))] for _ in PO]
        b = [CO[rnd.randrange(len(CO))] for _ in CO]
        o.append(sum(1 for k in a if grp[k] == "DOWN") / len(a)
                 - sum(1 for k in b if grp[k] == "DOWN") / len(b))
    o.sort()
    print("\n    THE COMPARISON the user asked for:")
    print("      put-only  cases: P(DOWN) = %.0f%%   (%d of %d)"
          % (100 * pd_, sum(1 for k in PO if grp[k] == "DOWN"), len(PO)))
    print("      call-only cases: P(DOWN) = %.0f%%   (%d of %d)  i.e. P(UP) = %.0f%%"
          % (100 * (1 - cu_), sum(1 for k in CO if grp[k] == "DOWN"), len(CO), 100 * cu_))
    print("      difference in P(DOWN): %+.1f pt   95%% CI [%+.1f, %+.1f]   %s"
          % (100 * (pd_ - (1 - cu_)), 100 * o[150], 100 * o[5849],
             "SEPARATES" if (o[150] > 0 or o[5849] < 0) else "flat"))
    print("      likelihood ratio put-only vs call-only: %.2fx"
          % ((pd_ / (1 - pd_)) / ((1 - cu_) / cu_)) if 0 < pd_ < 1 and 0 < cu_ < 1 else "")

# ---- THE 5-MINUTE CONTROL ARM --------------------------------------------
# The user: "And we have no 5-min to test on control?" We do - the CTRL arm
# collected into panel_parts.csv before that run was stopped. It gives the
# FALSE-POSITIVE rate for the one-sided signal at the resolution the trace is
# actually defined at, which the daily innocent arm could never do.
#
# Caveat kept in view: CTRL is outcome-screened (drawn for the ABSENCE of a big
# move), so it is not a valid control for volatility-correlated features
# (control-arm-not-independent). For a ONE-SIDED signal it is less damaging -
# the question is which wing fires, not whether anything fires.
CT = [k for k in bars if grp[k] == "CTRL" and OPPC[k] > 0 and OPPP[k] > 0]
print("\n\n  THE 5-MINUTE CONTROL ARM: %d innocent cases with both wings quotable" % len(CT))
if CT:
    cc = {"put only": 0, "call only": 0, "both": 0, "neither": 0}
    for k in CT:
        pq, cq = bool(PUT[k]), bool(CALL[k])
        cc["both" if (pq and cq) else "put only" if pq else "call only" if cq else "neither"] += 1
    print("    %-14s%10s%10s%12s%12s" % ("cell", "EVENTS", "of events", "CTRL", "of CTRL"))
    ev_cells = {"put only": len(cells["put only"]), "call only": len(cells["call only"]),
                "both": len(cells["both"]), "neither": len(cells["neither"])}
    ne = sum(ev_cells.values())
    for nm in ("put only", "call only", "both", "neither"):
        print("    %-14s%10d%9.0f%%%12d%11.0f%%"
              % (nm, ev_cells[nm], 100 * ev_cells[nm] / ne, cc[nm], 100 * cc[nm] / len(CT)))
    po_e, po_c = ev_cells["put only"] / ne, cc["put only"] / len(CT)
    print("\n    PUT-ONLY fires on %.0f%% of event cases and %.0f%% of innocent cases"
          % (100 * po_e, 100 * po_c))
    if po_c > 0:
        print("    lift %.2fx" % (po_e / po_c))
    else:
        print("    0 of %d innocent cases - rule of three bounds it below %.1f%%"
              % (len(CT), 100 * 3.0 / len(CT)))
    for b, lab in ((0.0054, "TRUE measured base rate for a >=10%% down move"),):
        rec = po_e
        fpr = max(po_c, 1.0 / len(CT))
        pe = b * rec / (b * rec + (1 - b) * fpr)
        print("\n    at the %s (%.2f%%):" % (lab, 100 * b))
        print("      P(event | put-only fires) = %.1f%%" % (100 * pe))
