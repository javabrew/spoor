# FROZEN SPEC - ONE-SIDED CALL ACCUMULATION - 2026-11-10

Frozen BEFORE the backfill of ~190 fresh UP10 cases. Scored once, on cases it
was never fitted to.

## The rule - no hindsight, no quotes required

    universe   outright orders only (leg_class != MULTI), opening (dOI > 0),
               premium >= $2,500, strictly pre-anchor
    strikes    GRID-RELATIVE: from one strike step BELOW spot to three above,
               where the step is that chain's own median strike spacing
    FIRES when the case contains
               >= 4 CALL orders spread across >= 2 distinct sessions
         AND   NOT the same pattern on the put side
    predicts   a gap >= +10% on the anchor

Every input is observable before the anchor. "Opening" uses next-day open
interest, so the opening test confirms one session late - acceptable, since the
rule needs 2 distinct sessions anyway.

## Why these terms

- ACCUMULATION, not size. Every prior marker in this theme keyed on one large
  print and died on the activity confound. This keys on a buyer returning. The
  one-shot cases in the derivation set were the FAILURES: ASST took 95% of its
  contract's day in a single trade and rode 3.1x to near-zero; BLDR took 100%.
- EXCLUSIVITY. The "both wings" arm is the activity control and behaves like
  every dead marker: 1.29x up, 1.27x down, symmetric. The directional signal is
  entirely in calls accumulating WHILE puts do not. Scope note: the exclusion's
  contribution is UNATTRIBUTED between information and chain-quietness - a
  one-sided accumulation may simply be unreadable in a busy chain, which would
  make quietness a PRECONDITION rather than evidence (cf FROZEN_orphan_v2).
- NO AGGRESSOR TERM. Quote coverage is 4.4% and was queued UP10-first, so any
  signed condition both shrinks and biases the sample.

## AMENDED 2026-11-11 - strikes are grid-relative, not strictly OTM

The user: "if available OTM strike is too far, the informed may chose closest
to ATM even if it is slightly ITM." Correct, and the first version excluded
them on an `otm_at_trade > 0` clause that assumed a leverage-maximising buyer.

The grid does not always offer a near-the-money OTM strike. Median strike
spacing is 3.9% of spot and in 34% of cases one step is >= 5%, so the nearest
strike to the money is often the ITM one. The old clause discarded 35% of all
large outright call orders - 6,408 of 18,069 - concentrated precisely in the
sparse chains where a single actor is most visible.

Same error in a different coordinate as the deleted CHEAP clause (R4 e), which
measured premium against spot, selected low-volatility names and ran at 0.40x.
Both assumed the buyer optimises for leverage rather than for a strike that
fills.

Rescored in-sample with grid-relative strikes:
    34 fires (was 25)   14 UP (was 12)   precision 41% (was 48%)   2.75x (was 3.21x)
    p = 0.0000   DOWN10 fires: 0   both-wings control 1.37x, p = 0.21
PRECISION FELL. The amendment is adopted on the mechanism, not the number -
recording that explicitly because a spec edited after seeing results is exactly
how fitting happens.

## In-sample result, ORIGINAL strictly-OTM version (274 cases, base rate 15%)

    25 fires (9% of cases)   12 UP10   precision 48%   lift 3.21x   p = 0.0001
    DOWN10 fires: 0 of 25 - NOT strong evidence of directionality. With a 7%
    down base rate the expected count is 1.8 and P(zero) = 0.16, so this is an
    ordinary outcome for a rule with no down-side signal at all. It is
    consistent with direction; it does not establish it.
    unsealed only (189):     23 fires  10 hits  43%     2.65x     p = 0.0008
    scheduled earnings (181):10 fires   5 hits  50%     3.93x     p = 0.0044
    unscheduled (60):        10 fires   3 hits  30%     1.50x     p = 0.32

## Known weaknesses, stated before scoring

1. The 15% base rate is MANUFACTURED - PLAY148 and the gapped draws are
   gap-selected, so live precision will be far below 48%. The measured
   per-session rate of a >= +10% move is 0.66%.
2. The sealed arm produced only 2 fires, so there is no existing holdout.
3. It FAILS in the unscheduled cell. Claimed for scheduled earnings only.
4. Thresholds 4 orders / 2 days / $2,500 were chosen on this sample. The sweep
   was monotone (3/2 -> 1.92x, 4/3 -> 1.98x, 6/3 -> 1.85x, 8/3 -> 1.64x) so it
   is not a lone spike, but it is still fitted.
5. The daily-resolution proxy on panel_sched.csv (1,109 gapped cases) is NULL
   at 0.94-1.00x. That does not refute the rule - a contract-day cell is not an
   order, and the daily version fires on 80% of cases, so it has no exclusivity
   left to measure - but no scale confirmation exists.

## Pass line, set now

On the backfilled UP10 cases plus their matched controls:

  CONFIRMS   UP10 lift >= 2.0x with a permutation p < 0.05
  RETIRES    UP10 lift <= 1.3x
             OR the DOWN10 fire count is significantly above base (binomial,
                p < 0.05 at the realised number of fires - that is >=5 of 25,
                >=7 of 40, >=9 of 60; NOT merely "more than the 7% base rate")
  Anything between is inconclusive and the spec stays frozen for more data.

CORRECTED 2026-11-10 on the user's objection. The first version retired the
spec if the DOWN10 fire rate merely EXCEEDED the 7% base. At 25 fires the
expected count is 1.8, so two down-gaps - the typical outcome under no signal -
would have killed it. A criterion that fires on its own expected value is not a
criterion. The directional claim is now tested against what chance produces,
not against the base rate itself.

---

## 2026-11-12 — IN-SAMPLE STRENGTH DOWNGRADED (not scored, not retired)

This spec has still never been scored out of sample. But its sibling has, and
the result bears directly on the numbers above.

`FROZEN_daily_accum.md` - the same construction with the per-ORDER floor
replaced by a per-SESSION dollar floor, agreeing with this rule on 15 of 19
in-sample fires - was scored on **1,201 unselected 2024 cases across 174 anchor
dates** and returned 5.2% precision against an 8.2% base: **lift 0.64x**, below
the median of its own permuted null.

The obvious defence is that the substitution broke it. That was tested and the
defence fails: pulling daily candles for these same 181 cases and scoring both
ways gives TAPE 2.06x and CANDLE 2.33x at a $10,000 session floor
(`insample_candle.py`, 67 cases scorable both ways). **The measurement
reproduces. The difference is the sample.**

What that means for the numbers at the top of this file:

    they rest on 181 cases from 13 ANCHOR DATES inside a two-week window of
    October 2026, drawn from GAP-SELECTED pools, with an effective independent
    sample of roughly 10-15 after sector clustering.

So 3.34x with p=0.008 is a 13-cluster estimate. The one occasion a near-identical
rule met a 174-cluster sample, it inverted. **Treat the in-sample result as
fragile rather than as a strong prior awaiting confirmation.**

NOT retired: the per-order clause is real and untested - dropping it took this
rule from 3.34x to 0.99x, so it is the whole claim, and no daily quantity can
express it. It can only be tested forward, on independent dates.

What this changes operationally: nothing is traded on this spec, and no further
in-sample variants are worth running. The binding constraint is INDEPENDENT
ANCHOR DATES, not cases - see [[sector-clusters-one-name]].

---

## 2026-11-12 — THE ACCUMULATION CLAUSE WAS MIS-STATED

The user: *"4 across two sessions some arbitrary rule.... Why not also 6 in 1
sess."* Right, and worse than arbitrary: the original sweep only ever varied
the ORDER COUNT while holding sessions at >= 2 or >= 3. **A single-session
variant was never on the grid**, so the clause's central assumption - that a
buyer RETURNING is the signal - was never tested against the alternative that
volume on one day is.

Tested now, all other clauses unchanged, 181 scheduled cases, UP10 base 12.7%:

```
                               fires  UP  precision   lift      p
   3 orders in ONE session       11   3     27.3%   2.15x   0.155
   4 orders in ONE session       13   4     30.8%   2.42x   0.072
   6 orders in ONE session       12   3     25.0%   1.97x   0.188
  10 orders in ONE session       11   3     27.3%   2.15x   0.155

   3 orders across >=2 sessions  16   5     31.2%   2.46x   0.043
   4 orders across >=2 sessions  16   6     37.5%   2.95x   0.011   <- as frozen
   6 orders across >=2 sessions  16   5     31.2%   2.46x   0.043
  10 orders across >=2 sessions  14   3     21.4%   1.69x   0.259

   3 orders across >=3 sessions  18   7     38.9%   3.06x   0.005
   4 orders across >=3 sessions  18   7     38.9%   3.06x   0.005
   6 orders across >=3 sessions  16   5     31.2%   2.46x   0.043
  10 orders across >=3 sessions  13   3     23.1%   1.82x   0.223
```

**THE ORDER COUNT IS A PASSENGER.** Along every session row it flat-lines then
DECLINES: 3 -> 4 -> 6 -> 8 -> 10 goes 2.46x, 2.95x, 2.46x, 1.97x, 1.69x.
Demanding more orders just demands a busier chain - the same activity confound
that retired R4 clause b the same day.

**SESSIONS IS THE DIMENSION THAT MOVES**, monotonically: one session ~2.2x,
>= 2 sessions ~2.5-2.9x, >= 3 sessions ~3.1x.

**RESTATED CLAUSE** (a correction to a mis-specified rule, NOT a tuning - the
order count is dropped because it does nothing, not because 3/3 scored best):

    FIRES when at least ONE qualifying CALL order falls on each of
    >= 3 DISTINCT pre-anchor sessions
    AND not the same on the put side

That is the 3-orders/3-sessions cell by construction, since one order on each
of three sessions is three orders. The original 4-orders/2-sessions numbers
stay on record above and are not deleted.

**WHAT THIS DOES NOT ESTABLISH.** Max-stat across all 15 cells is 3.06x against
a date-block-shuffled null with median 1.69x and 95th percentile 2.86x:
**p = 0.018**. Marginal, on 13 anchor dates, for a construction whose daily
sibling returned 0.64x on 174 dates. The surface tells us the SHAPE of the
clause was wrong. It does not tell us the rule works.

**AND IT POINTS AWAY FROM THE LUNR STRUCTURE.** The put-financed synthetic long
traced in that name on 2026-11-11 - 279 C12.5 bought at the offer, ~587 P12
sold including a 20-venue sweep in one second - happened inside FIVE MINUTES on
ONE session. The single-session cells are the weakest on the surface. If that
structure is real, it needs a different rule: a slow accumulator who returns
across days and a fast actor who legs a structure the night before are not the
same animal and cannot share a clause.
