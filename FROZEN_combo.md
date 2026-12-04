# FROZEN SPEC - 2-sigma far-OTM put trace AND high IV. Written 2026-11-01.

Written BEFORE the confirmation sample is collected. Nothing below may change
once collection starts.

## The signal

    UNIVERSE   earnings movers >=10%, entry IV >= 0.75,
               >=$50k/day near-money option premium
    SPAN       the 15 sessions before pre_end

    LEG 1 - FAR-OTM PUT TRACE
      for each put contract-day, sigma = ln(S/K) / (IV_case x sqrt(T))
        S   = underlying close that session
        K   = strike
        IV_case = the case's near-money IV, measured once over the 6 sessions
                  before pre_end. NOT the contract's own IV.
        T   = days from that session to that contract's expiry, over 365
      a TRACE is a put contract-day with sigma >= 2.0 and no nearer-strike put,
      same session and expiry, with volume within 0.8x of it (the spread screen)
      LEG 1 FIRES if the case has at least one trace.

    LEG 2 - HIGH IV
      IV_case at or above the MEDIAN IV of the confirmation sample itself.
      Median computed on the fresh sample, not inherited from the training one.

    SIGNAL     both legs fire  ->  predict DOWN.  Otherwise no call.

    PASS       LR+ >= 1.5 with a cluster-robust 95% CI excluding 1
    FAIL       CI contains 1
    Cluster bootstrap resamples ANCHOR DATES, not cases - 135 training cases
    sat on 55 dates and the measured ICC was 0.099.

## Why sigma and not percent

Percent moneyness is not comparable across names. Measured on the training set:
15-20% OTM is a median 0.78 SIGMA in this high-IV universe - barely out of the
money in vol terms, which is protective territory, not speculative. Reaching
2 sigma takes about 30% OTM. Every earlier "deep OTM" test in this project was
measuring hedging because it used percent.

## What was observed in training, and what is post-hoc about it

```
  2-sigma trace alone     109/135 fire   LR 1.25   [1.07, 1.47]
  high IV alone            68/135 fire   LR 1.29   [0.85, 1.93]
  BOTH                     51/135 fire   LR 1.92   [1.17, 3.47]
```

THE COMBINATION IS POST-HOC. Both legs were examined first and the pairing was
tried afterwards. The IV leg alone does not clear on its own - its CI contains
1. Four combinations were tried (trace, IV, both, either). This is why a
confirmation sample is required before any of it counts.

Conditional independence held in training: within DOWN cases both legs fired 32
times against 32.6 expected; within UP, 19 against 23.1. The mild negative
dependence in the UP arm is why the combination beats the product 1.25 x 1.29.

## Why LR 1.9

Behind an IV gate where P(move >=10%) is about 0.77, the economics measured on
real fills say 65% directional accuracy pays roughly +30% per trade at 8% OTM,
and 50% is near breakeven before costs. Reaching 65% from an even prior needs
LR ~1.9. That is where the pass line comes from - it is the number the trade
needs, not the number training produced.

## The confirmation sample - CORRECTED 2026-11-01 before any collection

The first draft said "~200 uncollected high-IV cases in surprise.csv". WRONG:
that count predated the >=$50k/day liquidity filter. With both filters there
were exactly 135 and deeptest.csv took all of them. Zero remain in 2026.

The confirmation sample is therefore **CALENDAR YEAR 2025**, built the same way
from the same earnings calendar. 736 movers >=10% at >=$15, one per company,
391 down / 345 up, on equity data backfilled to 2025-01-02. Of those, whichever
clear IV >= 0.75 and >=$50k/day are collected.

This is a stronger test than the original plan: a different year entirely, so
no name, no date and no market regime is shared with the training set. Strikes
to +/-35% of spot, because 2 sigma sits near 30% OTM and a truncated grid
measures the grid - that error already cost a day.

## What a pass would mean

That a weak, economically-motivated signal survived one honest out-of-sample
test. Not that it is established. These sample sizes separate LR 1.5 from LR
1.0 and little else, and the project's record this weekend is three artefacts
and eleven nulls.
