# FROZEN SPEC — DORMANT-STRIKE CALL BUYING, v3 — 2026-11-22

PRIMARY forward rule from today. Replaces FROZEN_dormant_delta.md as primary;
v1, v2, delta and the put mirror keep being recorded beside it, unchanged.
Agreed with the user in conversation 2026-11-21/22. Any change after today = new version.

## Idea (the user's x / y model, "ANY informed")
Innocent call buying (x) swamps informed buying (y) in chain totals. Look where x is
near zero: strikes nobody held. Near the money by DELTA. Allow y to split across
orders, strikes and days. No upper size limit: on earnings a fund with a research edge
is a likely informed buyer, not only a tipped individual.

## The rule
A CASE FIRES when the qualifying premium summed over the case is > $5,000.

A qualifying ORDER is:
  a. one-leg call           side == C, legs == SINGLE (exchange-flagged complex, floor
                            multi-leg and stock-tied packages excluded)
  b. bought at the ask      IB quote strictly before the trade second, quote_src == REAL,
                            aggr == LONG. No quote / INSIDE -> does not count.
  c. size                   premium >= $1,000 AND lots >= 2. NO MAXIMUM.
  d. window                 sessions_before 1..5
  e. delta 0.20-0.70        Black-Scholes, r = 4%, IV solved from the order's own price,
                            spot_at_trade, T = (expiry - trade date)/365. Upper edge 0.75
                            only if no strike on the expiry's grid (modal spacing in the OI
                            file) falls in 0.20-0.70. Lower edge never widens. IV unsolvable
                            -> the order abstains.
  f. DORMANT contract       OI <= 40 on the stamp dated the day of the FIRST qualifying order
                            on that contract AND on each of up to 5 prior present stamps;
                            >= 3 prior stamps present. Missing / zero OI = missing. Once
                            dormant, ALL later qualifying orders on it count.
  g. NOT CLOSED             excluded if a later print on the SAME contract with the SAME lots
                            was SOLD AT THE BID (aggr == SHORT) before the anchor date.
                            Unsigned same-size prints are not closes.
  h. NOT OFFSET             excluded if, in the same second, another contract of the same
                            stock printed a put BOUGHT (LONG) or a call SOLD (SHORT).
                            Confirming legs (call bought, put sold) are kept.
Order of application: a-e, then g and h, then f on what remains, then the sum.

## Changes from FROZEN_dormant_delta.md (every clause listed)
  a, b, d, f    KEPT unchanged
  c             CHANGED: 2-49 lots -> 2+ lots, no maximum (user: "Ideally, ANY informed")
  e             CHANGED: 0.25-0.65 (0.70) -> 0.20-0.70 (0.75). Reason: POWER. Post-hoc:
                prompted by JLL (0.655) and TXT (0.68), UP10 with known outcomes.
  g, h          ADDED (user's cleaning clauses, 2026-11-21)
  $1,000 per order, > $5,000 per case   KEPT

## Outcome-blind count on the 60-case working set (IN-SAMPLE, never evidence)
  476 orders pass a-e; 65 closed (g), 1 offset (h); 35 on dormant contracts.
  9 of 60 cases fire (15%) on 5 dates:
  GNRC $123,000 (1 order), MTZ $115,820 (15), MSCI $33,760 (8), GM $9,396, PWR $7,000,
  RMBS $6,990, TXT $6,450, NXT $6,120, JLL $5,200.
  (Known outcomes, description only: 6 of 9 up.)
  Historical daily translation (SPEC_hist_daily_delta.md): null, but fires on 43% of cases -
  a much looser rule; not a test of this one.

## FROZEN FORWARD SCORE (ONE test)
  Sample: FORWARD cases only - every case except the 60-case working set and any case
  already looked at with its outcome. Same outcome bands (UP10 / UP_SOME / FLAT /
  DN_SOME / DOWN10).
  When: as soon as 37 forward fires exist. The score uses the FIRST 37 fires in anchor-date
  order; the base is all forward cases with anchor on or before the 37th fire's anchor.
  Statistic: share of those 37 fires that went UP at all (UP10 + UP_SOME), against that base.
  Test: one-sided permutation, 100,000 shuffles, seed 20261122.
  PASS if p < 0.05. At a 40% base that is about 20 of 37 up.
    If the rule has no edge, it passes ~5% of the time; if 60% of its fires go up, ~80%.
  FAIL -> stop the direction work on earnings. Report it as a result of this test, not a
  verdict on the idea.
  Expected timing: ~250 forward cases at ~15% firing, around January-February 2027.

## Recorded beside every forward fire (description only, never part of the score)
  per-order delta (incl. orders at 0.65-0.75), call dollars written at the bid on the fire's
  contracts, bear put spread dollars, near-strike same-day crowd ratio, OI next two stamps
  for orders >= half their contract's day volume.

Code: dormant_v3.py   (--trades / --oi for the forward files; --score for the frozen score)

## DATA CORRECTION 2026-11-22 (rule unchanged)
  The 60-case files were rebuilt from the RAW IB tape: the old *_clean tape had dropped 82,344 real
  prints as "duplicates" (raw = dxFeed daily volume on 100% of contract-days; see tape-cleaning memory).
  Orders and signing unchanged; lots +6.5%, premium +4.6%. Outcome-blind fire changes:
  this rule: 9 fires, SAME cases; totals up (MTZ $174,280, MSCI $52,610 on 11 orders, GM $11,684).

## SAMPLE AMENDMENT 2026-11-22 (before any forward score; rule clauses unchanged)
  USER: "We no longer care large cap." The forward SAMPLE is restricted to market cap $1-10B
  (roll_watch.py MCAP_HI 100B -> 10B; cap from mcap.json at entry). The frozen score runs on
  forward cases inside $1-10B only. Effect on collection 2026-11-22: 35 -> 17 names qualify
  (390 -> 890 names excluded by cap). Expect roughly half the cases per week, so the 37-fire
  score arrives later than the January-February estimate.

## SAMPLE AMENDMENT 2 2026-11-22 (before any forward score; rule clauses unchanged)
  USER: "OK, 3-10". Floor raised $1B -> $3B for option tradability, decided on liquidity data only
  (no outcomes looked at): under $3B, near-money calls trade ~25 lots/day on 1-2 strikes at a 12%
  median quoted spread; $3-10B trade ~111 lots/day on 4 strikes at 10%.
  roll_watch.py MCAP_LO 1e9 -> 3e9. The frozen score runs on forward cases inside $3-10B only.
  Dry run 2026-11-22: 17 -> 12 names. Score arrives later still.
