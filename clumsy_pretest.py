"""PRE-TEST the 'clumsy' markers on the BURNED playground, keeping FRESHNOV clean.

The user, 2026-11-16: "keep holdout, pretest on something else."

WHAT A BURNED POOL IS GOOD FOR. playground_orders.csv is spent for SCORING -
SCHED_TEST156 is the fitting pool and PLAY80/PLAY148 are rehearsal
([[seal-breach-test328]]). It is still perfectly good for SCREENING a new
hypothesis: a marker that cannot even separate IN SAMPLE is not worth holdout.

A POSITIVE HERE IS NOT EVIDENCE. It is a pass/fail gate on whether to spend
FRESHNOV. Read it only as "worth testing" or "not worth testing".

MARKERS, written down before scoring:
  ROUND   lots is a multiple of 100 (>=100). PREDICTION: a human typing a
          number uses round ones; an execution algo slices to odd quantities.
          NULL: round-number clustering is universal in trade data, so the
          comparison is against SIZE-MATCHED non-round orders, never against
          all orders.
  NEAREST the trade is in the FIRST expiry that covers the anchor. PREDICTION:
          a clumsy informed buyer takes the expiry that just brackets the
          catalyst - max leverage, min premium. Our existing population is
          median 23 DTE (the monthly), so this selects a DIFFERENT population.
  ONEPRINT the whole order is a single print with >=25 lots. PREDICTION:
          anti-slicing. NOTE this is the OPPOSITE of the escalating-volume
          trace, so both cannot be right.

DISCIPLINE APPLIED HERE:
  * one stock per event - the unit is a CASE, not an order
    ([[feedback-one-stock-per-event]])
  * anchor-day rows dropped FIRST ([[feedback-drop-anchor-day-rows]])
  * OTM measured from spot_at_trade, never the anchor close
    ([[feedback-spot-at-the-time]])
  * breached seals excluded (AXGN, KNSA)
  * the bar is the PERMUTED ceiling, not 0.5 ([[feedback-ceiling-test-first]])
  * baseline printed beside every rate ([[feedback-baseline-adjust-hit-rates]])
"""
import csv, random, statistics as st
from collections import defaultdict

SRC = "playground_orders.csv"
BREACH = {"AXGN", "KNSA"}
NDRAW = 2000
rnd = random.Random(80808)

def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

orders = []
for r in csv.DictReader(open(SRC)):
    if r["scheduled"] != "yes":                continue
    if r["sym"] in BREACH:                     continue
    if str(r["is_anchor"]).lower() in ("true","1"): continue   # anchor day OUT
    if r["side"] != "C":                       continue
    if r["leg_type"] != "SINGLE":              continue
    if f(r["lots"], 0) < 1:                    continue
    om = f(r["otm_at_trade"])
    if om is None or om <= 0:                  continue        # OTM at the TRADE
    orders.append(r)

cases = defaultdict(list)
for r in orders: cases[(r["sym"], r["anchor"])].append(r)
lab = {}
for k, rs in cases.items():
    g = f(rs[0]["gap"])
    lab[k] = None if g is None else (g >= 10)
cases = {k: v for k, v in cases.items() if lab[k] is not None}
base = sum(lab[k] for k in cases) / len(cases)
print("  %d outright OTM-call pre-anchor orders, %d scheduled cases, %d UP10 (base %.1f%%)"
      % (len(orders), len(cases), sum(lab[k] for k in cases), 100 * base))

# the first expiry that covers each case's anchor
nearest = {}
for k, rs in cases.items():
    exps = sorted({r["expiry"] for r in rs if r["expiry"] >= k[1]})
    nearest[k] = exps[0] if exps else None

def mark_round(r):   return int(f(r["lots"],0)) >= 100 and int(f(r["lots"],0)) % 100 == 0
def mark_oddbig(r):  return int(f(r["lots"],0)) >= 100 and int(f(r["lots"],0)) % 100 != 0
def mark_near(r, k): return r["expiry"] == nearest[k]
def mark_one(r):     return int(f(r["n_prints"],0)) == 1 and int(f(r["lots"],0)) >= 25

def score(name, fn, note=""):
    fire = {k for k, rs in cases.items() if any(fn(r, k) for r in rs)}
    if not fire:
        print("  %-26s NO FIRES" % name); return
    hit = sum(lab[k] for k in fire)
    p = hit / len(fire)
    # PERMUTED CEILING: reshuffle the labels, same fire set size, 2000 draws
    ks = list(cases); L = [lab[k] for k in ks]
    best = []
    for _ in range(NDRAW):
        rnd.shuffle(L)
        best.append(sum(L[:len(fire)]) / len(fire))
    best.sort()
    pv = sum(1 for x in best if x >= p) / NDRAW
    print("  %-26s fires %3d/%3d (%4.1f%%)  UP10 %2d/%-3d = %5.1f%%  base %4.1f%%  lift %4.2fx"
          "  perm p95 %5.1f%%  p=%.3f %s"
          % (name, len(fire), len(cases), 100*len(fire)/len(cases), hit, len(fire),
             100*p, 100*base, p/base, 100*best[int(.95*NDRAW)], pv, note))

print()
print("  marker                     fire rate                outcome                       vs noise")
score("ROUND (mult of 100)",      lambda r,k: mark_round(r))
score("ODD-BIG (>=100, not mult)", lambda r,k: mark_oddbig(r), "<- the size-matched control")
score("NEAREST covering expiry",  mark_near)
score("ONEPRINT (1 print >=25)",  lambda r,k: mark_one(r))
score("ROUND and NEAREST",        lambda r,k: mark_round(r) and mark_near(r,k))
