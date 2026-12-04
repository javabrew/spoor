# FROZEN SPEC — DORMANT-STRIKE CALL BUYING, SUMMED, v2 (institutional filters) — 2026-11-21

= FROZEN_dormant_sum.md (v1, unchanged, still scored forward) PLUS three clauses
the user asked for to drop suspected institutional activity:

  i.   NO MULTI-VENUE ORDERS     n_venues == 1 (sweeps across exchanges are a
                                 professional-desk signature)
  ii.  NEAR THE MONEY            otm_at_trade between -5 and +10 (% of spot,
                                 positive = OTM); drops deep-ITM stock substitutes
  iii. CASE TOTAL CAP            fire only if $5,000 < total <= $50,000; drops
                                 algorithm-scale runs

CAVEAT RECORDED AT FREEZE: the 60-case working set is IN-SAMPLE for this
version - v1's fires and their outcomes were seen before these clauses were
chosen (e.g. MTZ $116K is what clause iii removes). The 60-case number is a
DESCRIPTION. The test is forward, scored unchanged, next to v1 and the put rule.

Code: dormant_sum_v2.py

## 60-case DESCRIPTION 2026-11-21 (in-sample - NOT a test)
  6 fires on 4 dates: MSCI UP_SOME, HAS UP10, PWR UP_SOME, TXT UP10, JLL UP10, FSLR FLAT.
  5/6 up vs 40% base, permutation p = 0.033 - INVALID as evidence: the clauses were
  chosen after v1's fires and outcomes were on screen. Removed from v1: MTZ (cap),
  GM (13-venue sweep), NXT (21% OTM), JBHT (-14% ITM), FFIV, RMBS.
  Correction: PWR and JLL were NOT deep-ITM (+0.6% and -4.2%); PWR is a ~$570 stock.

## DATA CORRECTION 2026-11-22 (rule unchanged)
  The 60-case files were rebuilt from the RAW IB tape: the old *_clean tape had dropped 82,344 real
  prints as "duplicates" (raw = dxFeed daily volume on 100% of contract-days; see tape-cleaning memory).
  Orders and signing unchanged; lots +6.5%, premium +4.6%. Outcome-blind fire changes:
  this rule: 6 -> 5 fires: MSCI dropped (total now $52,610 > $50,000 cap).
