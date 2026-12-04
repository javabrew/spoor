# FROZEN SPEC: Hu delta-tilt, direction

**Written 2026-11-07 while the >=5% collection is still running and its cases
have NOT been scored. Nothing below may be changed by whoever scores it. If a
parameter looks wrong, that is the point.**

## Why frozen

The measure cleared on `panel_signed.csv` by two thousandths — AUC 0.422 with
the CI upper bound at 0.498. A number that marginal moves if anything is
adjusted after seeing new data, and this project has produced several results
that did exactly that. The ≥5% collection is fresh cases from a different
threshold and a different draw, so it is a genuine out-of-sample test — but
only if the spec is fixed first.

## The measure

Over option bars in spans 1..7 (measurement span, `spoor-vocabulary`):

```
  signed_vol = ask_volume - bid_volume         buyer- minus seller-initiated
  delta      = Black-Scholes delta, r = 0.04   calls > 0, puts < 0
  shares     = signed_vol * delta * 100

  net   = sum(shares)
  gross = sum((ask_volume + bid_volume) * |delta| * 100)
  TILT  = net / gross
```

Requires `0.03 < iv < 6` and `dte > 0`. No other filter. No premium floor, no
ask-share cut, no spread screen, no dormancy screen beyond what the draw
already applied.

Rationale, from Hu (2014): a dealer who sells options hedges in the stock, so
the informative quantity is the delta-equivalent stock exposure the flow
creates, not option volume. Our 24 prior nulls weighted by PREMIUM, which is
closer to a vega weight.

## The prediction

**NEGATIVE tilt precedes DOWN.** So on the new cases:

```
  AUC for DOWN must be BELOW 0.500
```

In-sample reference, `panel_signed.csv`, 231 cases:
`TILT` AUC **0.422** [0.350, 0.498]; published scaling (net/stock volume)
AUC 0.459 [0.380, 0.540].

## PASS / FAIL

Scored on `AMBUSH_DOWN` vs `AMBUSH_UP` in `panel_parts.csv`, using ONLY cases
not present in `panel_signed.csv`. Both must hold:

1. **AUC < 0.500 with the bootstrap 95% CI excluding 0.500**
2. **the same sign holds on the published scaling** (net / stock volume),
   whether or not that one reaches significance

Anything else is a FAIL. Do not adjust the span, the delta model, the rate,
the IV bounds, the weighting, or the sign. Do not add a premium floor.

## What this does NOT cover

The in-sample p ignores that four measures were tried (two Cremers-Weinbaum,
two Hu) and that `net/gross` is MY variant rather than Hu's published scaling.
Corrected for four tries the in-sample result is around p = 0.19. This forward
test is the only thing that can settle it.

## Scorer

`study/spoor/score_hu.py` — written before the data landed, run once.
