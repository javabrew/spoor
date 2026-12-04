# FROZEN SPEC — DORMANT-STRIKE CALL BUYING, SUMMED — 2026-11-21

Frozen BEFORE scoring. Agreed with the user in conversation 2026-11-21.
Fire counts below were taken OUTCOME-BLIND (gap and segment columns dropped).
Any change after scoring makes the result in-sample.

## Idea (the user's x / y model)
Before earnings, innocent call buying (x) is huge and varies a lot from case
to case, so informed buying (y) cannot be seen in chain totals. Look only where
x is near zero: strikes nobody held. Drop blocks (most of x's swing) and 1-lots.
Allow the informed buyer to split across orders, strikes and days.

## The rule
A CASE FIRES when the qualifying premium summed over the case is > $5,000.

A qualifying ORDER is:
  a. one-leg call                  side == C, legs == SINGLE
  b. bought at the ask             IB quote strictly before the trade second,
                                   quote_src == REAL, aggr == LONG (aggr_rule.py).
                                   No quote -> does not count. INSIDE -> does not count.
  c. size                          premium >= $1,000 AND 2 <= lots <= 49
  d. window                        sessions_before 1..5
  e. on a DORMANT contract         (sym, expiry, strike, C): open_interest <= 40 on
                                   the stamp dated the day of the FIRST qualifying
                                   order on that contract AND on each of the up to 5
                                   prior present stamps; at least 3 prior stamps
                                   present, else the contract does not count.
                                   Missing/zero OI = missing. Once a contract is
                                   dormant at its first qualifying order, ALL later
                                   qualifying orders on it count (repeat buyer).
No next-day OI (opening) check: on a strike with <=40 open, a 2-49 lot buy at
the ask cannot be mostly closing, and the T-1 order can never be confirmed
before the event.
No moneyness clause (it changed no fire in the blind count).

## Outcome-blind counts on the 60-case working set (WS_trades / WS_oi)
  486 orders pass a-d; 47 on dormant contracts
  12 of 60 cases fire, on 6 anchor dates
  orders per fire 1,1,1,1,1,1,1,2,2,7,8,15; 5 fires span 2-4 contracts; 4 span 2-4 days

## Pre-specified score (ONE test)
  Statistic: share of fires that went UP at all (UP10 + UP_SOME), against the
  60-case base of 24/60 = 40%. One-sided permutation p, 100,000 shuffles of
  outcomes across cases. Also reported, as DESCRIPTION only: UP10 share (base
  10/60), DOWN10 share (base 5/60), and the same count by anchor DATE, since
  12 fires sit on 6 dates.

## Not part of this freeze (decided 2026-11-21)
  - Above-mid prints (21 fires): forward check only, after quote-after signing.
  - $10,000 total: description only.
  - Trade vehicle: ITM call vertical, to be tested separately.

Code: dormant_sum.py

## SCORED ONCE 2026-11-21 (60-case working set) - now IN-SAMPLE, do not retune
  PRE-SPECIFIED: 6 of 12 fires went UP (50%) vs base 40%, permutation p = 0.319.
  Description: UP10 3/12 (base 17%), DOWN10 1/12 (FFIV -20.6%, base 8%);
  mean gap fires +1.00% vs non-fires +1.25%. Split buyers MTZ (15 orders)
  +4.8%, MSCI (8) +5.1%, FSLR (7) -1.3%. By date: 6 up of 12 on 6 dates.
  Next evidence can only come from forward cases, scored with this code unchanged.

## DATA CORRECTION 2026-11-22 (rule unchanged)
  The 60-case files were rebuilt from the RAW IB tape: the old *_clean tape had dropped 82,344 real
  prints as "duplicates" (raw = dxFeed daily volume on 100% of contract-days; see tape-cleaning memory).
  Orders and signing unchanged; lots +6.5%, premium +4.6%. Outcome-blind fire changes:
  this rule: 12 -> 11 fires: GM dropped (now 51 lots > 49). The scored p = 0.319 was computed on the undercounted tape; NOT re-scored.
