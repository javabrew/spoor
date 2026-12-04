# FROZEN SPEC - WING RARITY DIFFERENTIAL - 2026-11-10

Frozen BEFORE scoring on the sealed arm. Chosen on MECHANISM, not on p.

## The construction
Within one case, with activity held fixed by construction (the denominator is
the case's own median order premium, so a busy name and a quiet name are on the
same scale):

    universe   outright orders only (leg_class != MULTI), opening (dOI > 0),
               premium >= $2,500
    rarity(r)  = (premium / case median premium)
                 * order_share_of_cday
                 * 2 if oi_prior <= 20 else 1
    SCORE      = max rarity over CALL orders - max rarity over PUT orders
    a case is scorable only if it has at least one call AND one put order

## The claim
SCORE is higher in cases that gap >= +10% than in all other cases.
Statistic: difference of medians, UP vs rest. Two-sided permutation, 3,000 draws.

## Why this construction and not a better-performing one
Every term is a WITHIN-CASE ratio, so the activity confound that killed
chain share, the earnings signature, the $5k-purchase marker and the OI build
cannot operate. The $2,500 floor is the lowest tested, i.e. the most data and
the least selection, not the floor with the best p.

## In-sample result (274 cases, includes the sealed arm)
    100 scorable cases, 28 UP, diff +4.47, p = 0.0043
    sign POSITIVE in 32 of 32 construction variants swept

## Pass line
On the sealed arm, a positive difference with p < 0.05 confirms.
A negative or null difference retires the spec.
