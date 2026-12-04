# FROZEN SPEC — ADJACENT STRIKE ABOVE THE SIZE

Frozen 2026-11-10 BEFORE running on `panel_sched.csv`. Derived on the tick
earnings cell (6 fires, 5 UP, 2.32x, max-stat p=0.0112 within that test), which
is therefore IN-SAMPLE and not re-used here.

The user's statement of it: *"Institution bought 30 CALLS and spoor sits at
31-32 CALLS"*.

## The rule

For one case, using PRE-ANCHOR sessions only:

1. Aggregate `volume` per (expiry, strike) on the CALL side across the
   pre-anchor window.
2. **INSTITUTION** = the call contract with the greatest aggregated volume.
   It must have at least **100** contracts of volume, so a thin chain with two
   tiny orders cannot qualify. (On the tick cell JLL qualified with a 10-lot
   "institution" against a 9-lot candidate — that case is what this floor
   excludes.)
3. **CANDIDATE** = a call contract in the SAME expiry sitting **1 or 2 strike
   steps above** the institution's strike, on the strike grid actually traded
   in that (sym, expiry), with at least **20** contracts of volume.
4. **FIRE** if such a candidate exists. Otherwise abstain.

No lean, no quote, no tick data. Steps are counted on the traded strike grid,
so spacing does not matter.

## What is being predicted

The case gaps **UP by >= +3%** (UP10 or UP_SOME).

## How it is scored

Precision on fires against this pool's own base rate, which is MANUFACTURED by
the draw (EARN_GAP_UP 660 / EARN_GAP_DOWN 497 / EARN_QUIET 1110) and is NOT the
natural 30.6%. Lift is therefore relative to the pool, not to the market.

Harness carries a planted positive and a planted null; if the planted positive
does not come back significant the run is void.

## Pre-registered secondary

One variant only: the same rule with the candidate additionally required to be
ASK-SIDE DOMINANT (`ask_volume > bid_volume` aggregated). Reported separately
and counted in the multiple-testing burden.

## Scored once
Nothing else is to be tried on this panel for this idea. If it fails, it fails.
