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



# ---- ONE TRACE PER CASE. No sums, no ratios of sums. ----------------------
# The user: "You are into averages again. Traces are highly individual."
# Correct - put_dom is put DOLLARS over total DOLLARS, a ratio of two sums,
# which blends a $5M order with fifty $30k orders. "Dominance" was an average
# wearing a different name.
#
# The individual version: in each case pick ONE trace by a rule, and ask which
# WING it sat on. One trace, one case, nothing added together.
import numpy as np

usable = [k for k in bars if OPPC[k] > 0 and OPPP[k] > 0]
EV = [k for k in usable if grp[k] in ("DOWN", "UP")]
CT = [k for k in usable if grp[k] == "CTRL"]

RULES = {
    "biggest single trace":   lambda t: t["p"],
    "most one-sided trace":   lambda t: (t["a"] or 0) / max((t["a"] or 0) + (t["b"] or 0), 1),
    "latest trace":           lambda t: t["ts"],
    "deepest in implied mv":  lambda t: -abs(t.get("reach", 9.0)),
}
print("  Each rule picks ONE trace per case. The question is only which WING")
print("  that single trace was on.\n")
print("    %-24s%8s%10s%10s%12s%10s" % ("rule", "cases", "put wins", "call wins", "P(DOWN|put)", "P(DOWN|call)"))
for nm, keyf in RULES.items():
    rows = []
    for k in EV:
        ts = [dict(x, w="P") for x in PUT[k]] + [dict(x, w="C") for x in CALL[k]]
        if not ts:
            continue
        try:
            best = max(ts, key=keyf)
        except Exception:
            continue
        rows.append((k, best["w"]))
    if len(rows) < 30:
        continue
    pk = [k for k, w in rows if w == "P"]; ck = [k for k, w in rows if w == "C"]
    if len(pk) < 8 or len(ck) < 8:
        continue
    pd_ = sum(1 for k in pk if grp[k] == "DOWN") / len(pk)
    cd_ = sum(1 for k in ck if grp[k] == "DOWN") / len(ck)
    rnd = random.Random(5); o = []
    for _ in range(6000):
        a = [pk[rnd.randrange(len(pk))] for _ in pk]
        b = [ck[rnd.randrange(len(ck))] for _ in ck]
        o.append(sum(1 for k in a if grp[k] == "DOWN") / len(a)
                 - sum(1 for k in b if grp[k] == "DOWN") / len(b))
    o.sort()
    print("    %-24s%8d%10d%10d%11.0f%%%11.0f%%   %+.0f pt [%+.0f, %+.0f]%s"
          % (nm, len(rows), len(pk), len(ck), 100 * pd_, 100 * cd_,
             100 * (pd_ - cd_), 100 * o[150], 100 * o[5849],
             "  SEPARATES" if (o[150] > 0 or o[5849] < 0) else ""))

print("\n  THE BIGGEST TRACE IN EACH CASE - what does it actually look like?")
big = []
for k in EV:
    ts = [dict(x, w="P") for x in PUT[k]] + [dict(x, w="C") for x in CALL[k]]
    if ts:
        b = max(ts, key=lambda t: t["p"])
        big.append((k, b))
big.sort(key=lambda z: -z[1]["p"])
print("    %-7s%-7s%-20s%5s%8s%11s%7s" % ("sym", "out", "5-min bar", "wing", "strike", "premium$", "ask%"))
for k, b in big[:14]:
    tt = (b["a"] or 0) + (b["b"] or 0)
    print("    %-7s%-7s%-20s%5s%8.1f%11s%6.0f"
          % (k[0], grp[k], b["ts"][:16].replace("T", " "), b["w"], b["K"],
             f"{int(b['p']):,}", 100 * (b["a"] or 0) / tt if tt else 0))
n_big_put = sum(1 for k, b in big[:30] if b["w"] == "P")
d_big_put = sum(1 for k, b in big[:30] if b["w"] == "P" and grp[k] == "DOWN")
print("\n    of the 30 largest single traces in the whole panel: %d are puts," % n_big_put)
print("    and %d of those %d preceded a DOWN move (%.0f%%)"
      % (d_big_put, n_big_put, 100 * d_big_put / n_big_put if n_big_put else 0))
