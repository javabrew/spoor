# FROZEN SPEC — DORMANT-STRIKE PUT BUYING, SUMMED — 2026-11-21

Mirror of FROZEN_dormant_sum.md for the DOWN side, with put-specific clauses
that separate a bearish bet from a routine hedge. Frozen BEFORE any put
outcome on the 60-case working set was looked at. The user is sceptical of
mirroring; this is scored anyway, once.

## Why the put side needs extra clauses
Protective hedging is the put side's x: routine, every quarter, mostly spreads
or collars (87% of large pre-crash put buys had a short leg), 5-15% OTM, long
dated. An informed bearish bet should be single-leg, near the money, short
dated, on a strike nobody held.

## The rule
A CASE FIRES when the qualifying premium summed over the case is > $5,000.

A qualifying ORDER is:
  a. one-leg put                   side == P, legs == SINGLE
  b. bought at the ask             IB quote strictly before the trade second,
                                   quote_src == REAL, aggr == LONG
  c. size                          premium >= $1,000 AND 2 <= lots <= 49
  d. window                        sessions_before 1..5
  e. NOT a hidden spread/collar    no other contract of the same stock printed
                                   in the same second with the same lot size
  f. near the money                otm_at_trade between -5 and +10 (% of spot;
                                   positive = out of the money)
  g. short dated                   1 <= dte <= 35 (calendar days, anchor to expiry)
  h. DORMANT contract              as in FROZEN_dormant_sum: OI <= 40 on the stamp
                                   of the first qualifying order's day and on each of
                                   up to 5 prior present stamps, >= 3 prior present.
                                   All later qualifying orders on it count.

NOT INCLUDED, and why: "unusual for this name versus its own past quarters"
(the within-name control). The working set holds one quarter per name, and the
forward tape starts 2026-11. Add only as a separate, later freeze.

## Pre-specified score (ONE test, 60-case working set)
  Statistic: share of fires that went DOWN at all (DN_SOME + DOWN10), against
  the base 16/60 = 27%. One-sided permutation p, 100,000 shuffles.
  Description only: DOWN10 share (base 5/60), UP10 share, mean gap, by date.

Code: dormant_put.py

## SCORED ONCE 2026-11-21 (60-case working set) - now IN-SAMPLE, do not retune
  Blind: 210 orders pass a-g, 20 on dormant contracts; 5 fires on 4 dates.
  PRE-SPECIFIED: 0 of 5 fires went down vs base 27%, p = 1.000.
  Fires: WST FLAT +2.8, VRSN FLAT -1.5, MSCI UP_SOME +5.1, EBAY FLAT +2.8, HRI UP10 +22.7.
  0/5 happens by chance 21% of the time at a 27% base - too few to read.
  MSCI also fired on FROZEN_dormant_sum (both wings = activity, not direction).

## DATA CORRECTION 2026-11-22 (rule unchanged)
  The 60-case files were rebuilt from the RAW IB tape: the old *_clean tape had dropped 82,344 real
  prints as "duplicates" (raw = dxFeed daily volume on 100% of contract-days; see tape-cleaning memory).
  Orders and signing unchanged; lots +6.5%, premium +4.6%. Outcome-blind fire changes:
  this rule: 5 -> 6 fires: RBLX added. The scored 0/5 was on the undercounted tape; NOT re-scored.
