# SPEC — HISTORICAL DAILY-BAR TEST OF THE DELTA RULE — DRAFT 2026-11-22

STATUS: DRAFT, awaiting the user's approval. Nothing has been run on outcomes.
Once approved it is FROZEN: one run, no retuning.

## What it tests
The working definition in study/themes/spoor.md (2026-11-22: no lot cap, delta
0.20-0.70, sum > $5,000), translated to DAILY option candles, on the historical
earnings panel. Question: before a big earnings gap, does the rule fire more
often ahead of UP gaps than DOWN gaps?

## Data
panel_sched.csv (collect_sched.py). dxFeed daily option candles, 2023-2026.
  2,267 earnings cases on 532 anchor dates:
    EARN_GAP_UP   660   (gap >= +10%)
    EARN_GAP_DOWN 497   (gap <= -10%)
    EARN_QUIET  1,110   (|gap| < 10%, 120 names only)
  Columns used: sym, anchor, gap, grp, side, expiry, strike, date,
  sessions_before, spot (the stock's close ON THAT DAY, varies in 97% of cases),
  volume, count, vwap, ask_volume, bid_volume, open_interest.
  Panel convention: sessions_before 0 = T-1 (the session before the anchor).

## Translation, clause by clause
Unit: a CONTRACT-DAY (one call contract, one session), not an order.

  d. window        panel sessions_before 0..4  (= T-1..T-5, the rule's sessions 1-5)
  b. at the ask    dxFeed ask_volume (its own aggressor=BUY volume).
                   Qualifying $ = ask_volume x vwap x 100. Missing ask_volume = 0, counted.
  c. size          day's qualifying $ >= $1,000 AND average clip (volume / count) >= 2.
                   No maximum (working definition has no lot cap).
  e. delta         Black-Scholes call delta, r = 4%, IV solved from VWAP with that
                   day's spot and T = (expiry - date)/365. Unsolvable IV -> abstains.
                   Band 0.20-0.70; upper edge 0.75 only if no strike on that
                   (sym, expiry) grid (modal spacing of strikes in the panel) falls in band.
  f. dormant       open_interest <= 40 on the stamp dated the FIRST qualifying day
                   and on each of up to 5 prior present stamps, >= 3 prior present.
                   Missing / zero OI = missing. Later qualifying days on the contract count.
  FIRE             case total of qualifying $ > $5,000.

NOT TRANSLATABLE (dropped, stated):
  a. one leg          daily bars mix spread legs with single orders. BIGGEST GAP.
  g. closed later     no order matching possible on daily bars.
  h. offsetting legs  no same-second information.
  per-order $1,000 / 2 lots  -> only the day total and the average clip.

## Pre-specified score (ONE test)
  Sample: the 1,157 GAPPED cases.
  Statistic: share of fires that gapped UP, against the base 660/1157 = 57.0%.
  p: one-sided permutation, 100,000 shuffles of UP/DOWN labels across gapped cases.
  Clustering guard: 95% bootstrap CI of the same share, resampling ANCHOR DATES.
  The result COUNTS as positive only if p < 0.05 AND the CI's lower bound > 57.0%.

## Checks run BEFORE the score (outcome-blind except the arm split)
  1. ask_volume coverage (populated share of traded call rows in the window) by
     arm UP / DOWN / QUIET. If UP and DOWN differ by > 5 points, say so first -
     coverage selected on the outcome voided earlier work.
  2. Fire counts by arm and by year, distinct anchor dates among fires.

## Description only (not tests)
  - fire rate gapped vs QUIET (does the rule mark events that move at all?)
  - the same score with delta 0.25-0.65, and with lots capped by clip <= 49
  - mean gap of fires vs non-fires; by year

## Known weaknesses
  - No one-leg filter: spread legs on dormant strikes count as buying.
  - dxFeed aggressor labels: about half its BUY/SELL prints sit inside the NBBO.
  - Survivors only: dxFeed serves nothing for delisted names.
  - Gapped arms are selected on |gap| >= 10%; the test is direction GIVEN a big move.
  - A null here is weaker than a forward null (clauses missing). A positive is
    support for the forward test, not a replacement for it.

Code (to write after approval): hist_daily_delta.py

## RUN ONCE 2026-11-22 (approved by the user) - result, do not retune
  (first attempt crashed on a column-name bug before any outcome was computed; fixed, then run once)
  CHECK 1 ask_volume coverage: UP 81.6% / DOWN 81.4% / QUIET 78.7% - not selected on outcome.
  CHECK 2 fires 976 of 2,267 cases (43%): UP 308/660, DOWN 230/497, QUIET 438/1110; 287 gapped dates.
  PRE-SPECIFIED: 308/538 gapped fires went UP = 57.2% vs base 57.0%, permutation p = 0.471,
  date-bootstrap 95% CI [52.8%, 61.5%]. NULL - does not count as positive.
  Description: delta 0.25-0.65 57.9%; clip <= 49 57.1%; by year 59/59/60/53% up.
  Fire rate gapped 46.5% vs quiet 39.5% (marks events a little, not direction).
  CAVEAT: the daily translation fires on 43% of cases vs ~15% for the order-level rule on the
  60-case set. Daily ask_volume sums every print (1-lots, spread legs) - the missing order-level
  clauses do most of the filtering. This is a null for the DAILY TRANSLATION; it does not test
  the order-level rule. Any tighter daily version would now be post-hoc.
