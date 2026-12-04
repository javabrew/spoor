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


# ---- ONE-SIDED CELLS, arms kept strictly separate -------------------------
# Previous version let CTRL cases into the event cells because the pool was
# built as "every case with both wings quotable". P(DOWN) was then computed
# over a denominator containing controls, and the point estimate fell outside
# its own bootstrap CI - the tell that something was mixed.
def cellof(k):
    p, c = bool(PUT[k]), bool(CALL[k])
    return "both" if (p and c) else "put only" if p else "call only" if c else "neither"


usable = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
EV = [k for k in usable if grp[k] in ("DOWN", "UP")]
CT = [k for k in usable if grp[k] == "CTRL"]
print("  %d event cases (%d DOWN / %d UP) and %d innocent cases, both wings quotable"
      % (len(EV), sum(1 for k in EV if grp[k] == "DOWN"),
         sum(1 for k in EV if grp[k] == "UP"), len(CT)))

print("\n  (A) DIRECTION - events only, controls excluded entirely")
print("    %-14s%8s%8s%8s%11s" % ("cell", "cases", "DOWN", "UP", "P(DOWN)"))
cl = {}
for nm in ("put only", "call only", "both", "neither"):
    ks = [k for k in EV if cellof(k) == nm]
    cl[nm] = ks
    if not ks:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN")
    print("    %-14s%8d%8d%8d%10.0f%%" % (nm, len(ks), d, len(ks) - d, 100 * d / len(ks)))
bd = sum(1 for k in EV if grp[k] == "DOWN") / len(EV)
print("    %-14s%8d%24.0f%%  <- base rate" % ("ALL", len(EV), 100 * bd))

PO, CO = cl["put only"], cl["call only"]
if len(PO) >= 10 and len(CO) >= 10:
    pdn = lambda ks: sum(1 for k in ks if grp[k] == "DOWN") / len(ks)
    rnd = random.Random(5); o = []
    for _ in range(6000):
        a = [PO[rnd.randrange(len(PO))] for _ in PO]
        b = [CO[rnd.randrange(len(CO))] for _ in CO]
        o.append(pdn(a) - pdn(b))
    o.sort()
    print("\n    put-only P(DOWN) %.0f%%  vs  call-only P(DOWN) %.0f%%"
          % (100 * pdn(PO), 100 * pdn(CO)))
    print("    difference %+.1f pt   95%% CI [%+.1f, %+.1f]   %s"
          % (100 * (pdn(PO) - pdn(CO)), 100 * o[150], 100 * o[5849],
             "SEPARATES" if (o[150] > 0 or o[5849] < 0) else "flat"))

print("\n  (B) THE CONTROL ARM - how often does each cell fire on innocent cases?")
print("    %-14s%12s%12s%12s%10s" % ("cell", "of EVENTS", "of CTRL", "lift", "n CTRL"))
for nm in ("put only", "call only", "both", "neither"):
    e = len(cl[nm]) / len(EV)
    c = sum(1 for k in CT if cellof(k) == nm) / len(CT)
    print("    %-14s%11.0f%%%11.0f%%%11s%10d"
          % (nm, 100 * e, 100 * c, ("%.2fx" % (e / c)) if c > 0 else "-",
             sum(1 for k in CT if cellof(k) == nm)))

e = len(PO) / len(EV)
c = sum(1 for k in CT if cellof(k) == "put only") / len(CT)
print("\n  (C) WHAT PUT-ONLY IS WORTH AT THE MEASURED BASE RATE")
print("    fires on %.0f%% of events and %.0f%% of innocent cases" % (100 * e, 100 * c))
for b, lab in ((0.0054, "down >=10%"), (0.0120, "any >=10% move either way")):
    fpr = max(c, 1.0 / len(CT))
    pe = b * e / (b * e + (1 - b) * fpr)
    print("    base rate %-26s %.2f%%  ->  P(event | fires) = %.1f%%"
          % (lab, 100 * b, 100 * pe))
print("\n    CTRL is outcome-screened, so its fire rate is a LOWER bound on the")
print("    true false-positive rate - a quiet case has less of everything.")
