"""ORDER-LEVEL test of the clumsy markers. The user: "don't score, test."

WHY NOT CASE-LEVEL. The previous pass asked "does ANY order in this case have
property X". With 226 qualifying orders per case that fires on 27-100% of cases
almost regardless of X, and at a 100% fire rate the max achievable lift is 1.00x
BY CONSTRUCTION. The presence aggregation cannot express a per-order claim
([[resolution-must-express-the-clause]], [[population-tests-cannot-see-spoors]]).

THE INFERENCE PROBLEM, and the fix. The claim is about an ORDER; the outcome is
per CASE. 226 orders inside one case share ONE outcome, so an order-level
p-value computed as if they were independent is pseudo-replicated and worthless
([[feedback-one-stock-per-event]], [[count-independent-dates]]).
FIX: the statistic is order-level, the PERMUTATION IS CASE-LEVEL - shuffle the
case labels, keep every order's case membership and the case sizes intact. That
tests the order-level claim with case-level degrees of freedom.

Reported: the share of MARKED orders that sit in an UP10 case, against the same
share for UNMARKED orders, against the case-shuffled null.
"""
import csv, random
from collections import defaultdict

BREACH = {"AXGN", "KNSA"}
NDRAW  = 3000
rnd = random.Random(80808)

def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

by_case = defaultdict(list); gap = {}
for r in csv.DictReader(open("playground_orders.csv")):
    if r["scheduled"] != "yes" or r["sym"] in BREACH:          continue
    if str(r["is_anchor"]).lower() in ("true","1"):            continue
    if r["side"] != "C" or r["leg_type"] != "SINGLE":          continue
    om = f(r["otm_at_trade"])
    if om is None or om <= 0:                                  continue
    if f(r["lots"], 0) < 1:                                    continue
    k = (r["sym"], r["anchor"])
    g = f(r["gap"])
    if g is None:                                              continue
    gap[k] = g; by_case[k].append(r)

keys = sorted(by_case)
lab  = {k: gap[k] >= 10 for k in keys}
nord = sum(len(by_case[k]) for k in keys)
print("  %d orders in %d cases   UP10 cases %d (%.1f%%)   orders in UP10 cases %.1f%%"
      % (nord, len(keys), sum(lab.values()), 100*sum(lab.values())/len(keys),
         100*sum(len(by_case[k]) for k in keys if lab[k])/nord))

nearest = {}
for k in keys:
    e = sorted({r["expiry"] for r in by_case[k] if r["expiry"] >= k[1]})
    nearest[k] = e[0] if e else None

def test(name, fn):
    m_tot = m_up = u_tot = u_up = 0
    per_case_m = {}
    for k in keys:
        c = sum(1 for r in by_case[k] if fn(r, k))
        per_case_m[k] = c
        m_tot += c; u_tot += len(by_case[k]) - c
        if lab[k]: m_up += c; u_up += len(by_case[k]) - c
    if m_tot == 0:
        print("  %-28s NO MARKED ORDERS" % name); return
    pm, pu = m_up/m_tot, u_up/max(u_tot,1)
    # CASE-LEVEL PERMUTATION: reshuffle which cases are UP10
    L = list(lab.values()); obs = pm - pu
    draws = []
    for _ in range(NDRAW):
        rnd.shuffle(L)
        sl = dict(zip(keys, L))
        a = sum(per_case_m[k] for k in keys if sl[k])
        b = sum(len(by_case[k]) - per_case_m[k] for k in keys if sl[k])
        draws.append(a/m_tot - b/max(u_tot,1))
    draws.sort()
    pv = sum(1 for x in draws if x >= obs)/NDRAW
    print("  %-28s marked %6d (%4.1f%%)  in-UP10: marked %5.1f%% vs unmarked %5.1f%%"
          "  diff %+5.1fpt  perm p95 %+5.1fpt  p=%.3f"
          % (name, m_tot, 100*m_tot/nord, 100*pm, 100*pu, 100*obs,
             100*draws[int(.95*NDRAW)], pv))

print()
test("ROUND (mult of 100)",       lambda r,k: int(f(r["lots"],0))>=100 and int(f(r["lots"],0))%100==0)
test("ODD-BIG (>=100, not mult)", lambda r,k: int(f(r["lots"],0))>=100 and int(f(r["lots"],0))%100!=0)
test("NEAREST covering expiry",   lambda r,k: r["expiry"]==nearest[k])
test("ONEPRINT (1 print, >=25)",  lambda r,k: int(f(r["n_prints"],0))==1 and int(f(r["lots"],0))>=25)
test("ORPHAN strike (8%)",        lambda r,k: str(r.get("is_orphan_8pct")).lower() in ("true","1"))
test("DORMANT (oi_prior <= 40)",  lambda r,k: (f(r.get("oi_prior")) is not None and f(r["oi_prior"])<=40))
test("N > P (lots > oi_prior)",   lambda r,k: (f(r.get("oi_prior")) is not None and f(r["lots"],0)>f(r["oi_prior"])))
