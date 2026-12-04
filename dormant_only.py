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



# ---- THE USER'S EXCLUSION: drop cases already in motion -------------------
# "We should specifically EXCLUDE candidates with entries right after a big
# announcement." MRVL is the archetype: an 8-K on Nov 2, a -12.8% session, the
# $10.3M put entry on Nov 4, then -22.5% on Nov 5. Public-information
# momentum wearing the shape of informed accumulation.
#
# Measured on panel_signed, 55% of AMBUSH_DOWN and 52% of AMBUSH_UP had a >=8%
# session inside the BASELINE span, against 19% of CTRL. So in half the event
# cases the "baseline" was not a baseline at all.
#
# DORMANCY PRECONDITION: no session beyond +-8% anywhere in spans 1..17, and no
# material 8-K in the 2-10 days before the anchor. If spoor exists anywhere it
# is in cases where nothing was already happening.
import json, pathlib
from datetime import date, timedelta

fil = json.loads(pathlib.Path("data/filings.json").read_text())
MATERIAL = {"1.01", "2.02", "5.02", "8.01", "2.05", "2.06", "1.02", "4.01", "3.01"}
k8 = defaultdict(set)
for s, rr in fil.items():
    if isinstance(rr, list):
        for row in rr:
            if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
                if {x.strip() for x in str(row[1] or "").split(",")} & MATERIAL:
                    k8[s].add(row[2])
pxd = json.loads(pathlib.Path("broad_daily.json").read_text())
sess = sorted({d for v in pxd.values() for d in v}); idx = {d: i for i, d in enumerate(sess)}


def dormant(k, thr=8.0, lo=1, hi=17):
    sym, anch = k
    p = pxd.get(sym) or {}; i = idx.get(anch)
    if i is None:
        return False
    for j in range(i - hi, i - lo + 1):
        if j < 1 or j >= len(sess):
            continue
        d, pv = sess[j], sess[j - 1]
        if d in p and pv in p and p[pv] and abs(100 * (p[d] / p[pv] - 1)) >= thr:
            return False
    a = date.fromisoformat(anch)
    if any((a - timedelta(days=dd)).isoformat() in k8.get(sym, ()) for dd in range(2, 11)):
        return False
    return True


def cellof(k):
    p, c = bool(PUT[k]), bool(CALL[k])
    return "both" if (p and c) else "put only" if p else "call only" if c else "neither"


usable = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
EV = [k for k in usable if grp[k] in ("DOWN", "UP")]
for lab, pool in (("ALL event cases", EV),
                  ("DORMANT only (the user's exclusion)", [k for k in EV if dormant(k)])):
    d_ = sum(1 for k in pool if grp[k] == "DOWN")
    print("\n  %s   %d cases (%d DOWN / %d UP)" % (lab, len(pool), d_, len(pool) - d_))
    if len(pool) < 40:
        print("    too few"); continue
    print("    %-14s%8s%8s%8s%11s" % ("cell", "cases", "DOWN", "UP", "P(DOWN)"))
    cl = {}
    for nm in ("put only", "call only", "both", "neither"):
        ks = [k for k in pool if cellof(k) == nm]; cl[nm] = ks
        if ks:
            d = sum(1 for k in ks if grp[k] == "DOWN")
            print("    %-14s%8d%8d%8d%10.0f%%" % (nm, len(ks), d, len(ks) - d, 100 * d / len(ks)))
    print("    %-14s%8d%24.0f%%  <- base" % ("ALL", len(pool), 100 * d_ / len(pool)))
    PO, CO = cl["put only"], cl["call only"]
    if len(PO) >= 8 and len(CO) >= 8:
        pdn = lambda ks: sum(1 for k in ks if grp[k] == "DOWN") / len(ks)
        rnd = random.Random(5); o = []
        for _ in range(6000):
            a = [PO[rnd.randrange(len(PO))] for _ in PO]
            b = [CO[rnd.randrange(len(CO))] for _ in CO]
            o.append(pdn(a) - pdn(b))
        o.sort()
        print("    put-only %.0f%% vs call-only %.0f%%   diff %+.0f pt  95%% CI [%+.0f, %+.0f]%s"
              % (100 * pdn(PO), 100 * pdn(CO), 100 * (pdn(PO) - pdn(CO)),
                 100 * o[150], 100 * o[5849],
                 "   SEPARATES" if (o[150] > 0 or o[5849] < 0) else ""))
