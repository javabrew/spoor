# FROZEN SPEC — DORMANT-STRIKE CALL BUYING, SUMMED, DELTA-BOUNDED — 2026-11-21
# PRIMARY FORWARD RULE (user, 2026-11-21: "near the money was the rule I wanted all along")

= FROZEN_dormant_sum.md (v1) PLUS the geometry bound the user specified on
2026-11-13/14 and that v1 wrongly dropped:

  f. DELTA BOUND   call delta at the trade in [0.25, 0.65]. If the chain lists no
                   strike with delta in [0.25, 0.65] for that order (same expiry,
                   same IV, same spot), the upper edge widens to 0.70. The lower
                   edge never widens.
     delta         Black-Scholes, r = 4%, no dividend; IV backed out of the ORDER'S
                   trade price; spot = spot_at_trade; T = (expiry - trade date)/365.
                   IV not solvable (price below intrinsic or above spot) -> the order
                   ABSTAINS (does not count).
     chain grid    modal spacing between adjacent strikes of that (sym, expiry) in
                   WS_oi; grid = multiples of the spacing.

Everything else exactly as v1: one-leg call, at the ask (IB pre-trade quote),
$1,000+ and 2-49 lots, sessions 1-5, dormant contract (OI<=40 before the first
qualifying order, >=3 prior stamps), case total > $5,000 across strikes and dates.
No sweep filter, no cap (those are v2).

The 60-case working set is IN-SAMPLE (v1's fire outcomes were seen). Any 60-case
number is a DESCRIPTION. The test is forward, unchanged, next to v1, v2, put rule.

Code: dormant_delta.py

## OUTCOME-BLIND COMPARISON at freeze, 2026-11-21 (dormant_delta.py --compare)
  486 orders a-d. Delta and percent (-5..+10) agree on 424 (87%).
  delta OUT / pct IN : 24 orders, slightly ITM (median -3.6%), delta ~0.66, low IV (38%)
  delta IN / pct OUT : 38 orders, far OTM by % (median +12.7%, up to +34.7%), delta ~0.31, high IV (78%)
  Fires: delta 7 on 3 dates; percent 8 on 4 dates. Differ on JLL, TXT (percent only), NXT (delta only).
  WARNING: those three outcomes were already seen (JLL, TXT UP10; NXT DN_SOME). Percent
  would LOOK better in-sample for that reason alone. The choice stays DELTA, made on
  intent (distance in expected moves) before this comparison.
  Grid widening to 0.70 triggered on 0 orders.

## DATA CORRECTION 2026-11-22 (rule unchanged)
  The 60-case files were rebuilt from the RAW IB tape: the old *_clean tape had dropped 82,344 real
  prints as "duplicates" (raw = dxFeed daily volume on 100% of contract-days; see tape-cleaning memory).
  Orders and signing unchanged; lots +6.5%, premium +4.6%. Outcome-blind fire changes:
  this rule: 7 -> 6 fires: GM dropped (its order is now 51 lots, above the 49 cap). The 2026-11-21 description used the undercounted tape.
