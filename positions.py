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



# ---- POSITIONS, not single traces and not sums ----------------------------
# The user: "Why single? Maybe several." Right - an actor working an order
# leaves REPEATED HITS, so picking the one biggest trace discards exactly the
# structure that identifies them, while summing everything blends them with
# unrelated flow.
#
# A POSITION = all traces in the SAME CONTRACT within a case. That is one
# actor accumulating one strike. Five hits of $200k beat one of $500k, which
# is the ordering "repeated hits" implies and neither earlier version had.
import numpy as np

usable = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
EV = [k for k in usable if grp[k] in ("DOWN", "UP")]
CT = [k for k in usable if grp[k] == "CTRL"]

POS = {}
for k in usable:
    bycon = {}
    for w, lst in (("P", PUT[k]), ("C", CALL[k])):
        for x in lst:
            g = bycon.setdefault((x["con"], w), dict(w=w, con=x["con"], n=0, p=0.0,
                                                     K=x["K"], ts=[]))
            g["n"] += 1; g["p"] += x["p"]; g["ts"].append(x["ts"])
    if bycon:
        POS[k] = sorted(bycon.values(), key=lambda g: -g["p"])

SIG = [k for k in EV if k in POS]
print("  %d event cases with at least one position\n" % len(SIG))
allp = [g for k in SIG for g in POS[k]]
print("  HOW MANY TRACES DOES A POSITION HAVE?")
import collections
c = collections.Counter(min(g["n"], 6) for g in allp)
for n in sorted(c):
    print("    %s trace%s%s %4d positions (%.0f%%)"
          % (n if n < 6 else "6+", "" if n == 1 else "s", " " * (8 - len(str(n))),
             c[n], 100 * c[n] / len(allp)))

print("\n  THE LARGEST POSITION IN EACH CASE - which wing, and does it predict?")
print("    %-26s%8s%9s%10s%12s%12s" % ("selection", "cases", "put", "call", "P(DOWN|put)", "P(DOWN|call)"))


def test(lab, pick, pool=SIG):
    rows = []
    for k in pool:
        g = pick(POS[k])
        if g:
            rows.append((k, g["w"]))
    pk = [k for k, w in rows if w == "P"]; ck = [k for k, w in rows if w == "C"]
    if len(pk) < 8 or len(ck) < 8:
        print("    %-26s%8d   too few on one wing" % (lab, len(rows))); return
    pd_ = sum(1 for k in pk if grp[k] == "DOWN") / len(pk)
    cd_ = sum(1 for k in ck if grp[k] == "DOWN") / len(ck)
    rnd = random.Random(5); o = []
    for _ in range(6000):
        a = [pk[rnd.randrange(len(pk))] for _ in pk]
        b = [ck[rnd.randrange(len(ck))] for _ in ck]
        o.append(sum(1 for q in a if grp[q] == "DOWN") / len(a)
                 - sum(1 for q in b if grp[q] == "DOWN") / len(b))
    o.sort()
    print("    %-26s%8d%9d%10d%11.0f%%%11.0f%%  %+.0f pt [%+.0f,%+.0f]%s"
          % (lab, len(rows), len(pk), len(ck), 100 * pd_, 100 * cd_,
             100 * (pd_ - cd_), 100 * o[150], 100 * o[5849],
             "  SEP" if (o[150] > 0 or o[5849] < 0) else ""))


test("largest by dollars", lambda ps: ps[0] if ps else None)
test("most REPEATED (most hits)", lambda ps: max(ps, key=lambda g: (g["n"], g["p"])) if ps else None)
test("largest with >=2 hits", lambda ps: next((g for g in ps if g["n"] >= 2), None))
test("largest with >=3 hits", lambda ps: next((g for g in ps if g["n"] >= 3), None))

print("\n  DOES REPETITION ITSELF MATTER? P(DOWN) by hits in the largest PUT position")
print("    %-22s%9s%8s%11s" % ("hits in the position", "cases", "DOWN", "P(DOWN)"))
for lo, hi, lab in ((1, 2, "1 hit"), (2, 3, "2 hits"), (3, 5, "3-4 hits"), (5, 999, "5+ hits")):
    ks = []
    for k in SIG:
        pp = [g for g in POS[k] if g["w"] == "P"]
        if pp and lo <= max(g["n"] for g in pp) < hi:
            ks.append(k)
    if len(ks) < 5:
        continue
    d = sum(1 for k in ks if grp[k] == "DOWN")
    print("    %-22s%9d%8d%10.0f%%" % (lab, len(ks), d, 100 * d / len(ks)))
