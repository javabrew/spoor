# FROZEN SPEC - the T-2 afternoon SPAN. Written 2026-10-31, BEFORE new data.

Every parameter below is fixed. Scoring a fresh case may not change any of them.
The reason this is frozen on paper first: the last time a Spoor result was
re-tuned after seeing fresh cases it produced an 82% hit rate that collapsed to
27% out of sample. Pre-registering settled that in one step.

## The measurement

For one earnings case:

    anchor    = first session trading after the SEC acceptance instant
    pre_end   = the session immediately before the anchor          ( = T-1 )
    T-2       = the session before T-1

    OTM       = put strike < underlying price AT THE TIME of the bar
                call strike > underlying price AT THE TIME of the bar
                (underlying from 5-minute EQ bars, never a prior close)

    per 5-minute bar, per leg:
       ask$ = ask_volume x close x 100      bid$ = bid_volume x close x 100

    TILT(SPAN) = [ (put ask$ - put bid$) - (call ask$ - call bid$) ]
                   / (all ask$ + all bid$)        , summed over the SPAN

## The signal

    WINDOW   = T-2 from 15:00 ET to the close, PLUS T-1 from the open to 10:00 ET
               (two adjacent clock hours spanning the overnight)
    TILT > 0 -> predict DOWN        TILT < 0 -> predict UP
    no bars in the SPAN -> NO TRADE, excluded, never guessed

No size floor, no OI condition, no z-score. Those were all tested and all
weakened it; adding one back later is re-tuning.

## What was observed on the training sample (50 movers, 50 controls)

    movers    T-2 session  AUC 0.674  luck 0.667  perm p 0.017
              T-2 15h      AUC 0.746  luck 0.673  perm p 0.003
              T-1 09h      AUC 0.699  luck 0.673  perm p 0.012
    controls  0 of 25 cells above the luck band
              T-2 15h AUC 0.456,  T-1 09h AUC 0.408,  T-2 session 0.526

    18 looks were taken, so T-2 15h at p=0.003 is 0.054 Bonferroni. MARGINAL.

## The test

Score fresh scheduled-earnings movers (>=10%, one per company, price >=$15,
anchor outside any market-wide crash week) as they arrive. Sources: the 17
unused movers in the current SPAN, then November and December reports.

    PASS      >= 65% directional hit rate on >= 25 fresh cases
    FAIL      < 55%, or the control arm starts firing
    AMBIGUOUS in between -> keep collecting, do NOT re-tune

Record the result whichever way it goes. A fail here is worth as much as a pass.

---

## CONFIRMATION, same day - the spec needs NO change

After freezing, two refinements were explored on the TRAINING data and both were
rejected in favour of what was already frozen. Recording this because a spec
that survives an honest attempt to improve it is worth more than one that was
never challenged.

**Moneyness band.** The user's model of the informed buyer - "buy an OTM put
cheap close to spot... also look at expirations" - predicted a near-money band.
2-5% OTM did give the single best cell, but pooling ALL OTM over the same window
gives the same answer:

```
  band          n    hit   binom p   controls
  2.0-5.0%     38    74%     0.003       44%
  2.0-inf%     44    73%     0.002       54%
  0.0-inf%     44    73%     0.002       49%     <- the frozen spec
```

It IS a plateau and not a knife edge (0-5% 68%, 1-4% 71%, 2-5% 74%, 2-6% 72%,
3-6% 68%, degrading smoothly), so the band is real but adds nothing over the
pooled version. The 5-10% sub-band reads 45% while 7-15% reads 69% - a dead zone
between two live ranges, which is sub-band noise at n~38, not structure. Adding
a band would spend a parameter for nothing.

**Expiry restriction.** First-expiry-after-the-event gave 77% at a 0.10 tilt
floor against 77% for any expiry. No gain, so no parameter.

## THE NUMBER TO BEAT

```
  frozen spec, training sample:   44 cases,  73% hit,  binom p 0.002
  control placebo:                43 cases,  49% hit
```

## THE HONEST CAVEAT, which no amount of structure removes

This panel has now been interrogated something like 60 different ways in one
session. At that search depth p=0.002 corrects to roughly 0.12. **Nothing here
is established.** What makes it worth a real test is the STRUCTURE rather than
the p-value:

  - the SPAN was located independently by the per-hour timeline scan before
    any band was considered;
  - the two hour-cells that fired are ADJACENT in clock time, spanning one
    overnight, and the whole T-2 session fires with them;
  - it is a plateau across band choices rather than one lucky cut;
  - the control placebo is clean (49%) and was a test it could have failed.

Only fresh cases settle it. Do not score them and then adjust.

---

## RESULT: FAILED OUT OF SAMPLE, 2026-10-31

Fresh draw, uncorrelated on two axes: anchors 2026-02-01..2026-08-10 (ends
before the training period opens), and every CIK from the training movers AND
controls excluded. 601 movers available, 50 drawn (25 down / 25 up), 34 distinct
sessions across 7 months. Hourly bars, because 5-minute does not reach back.

```
    hit 22/40 = 55%      binom p 0.3179
    on DOWN 11/22        on UP 11/18
    |tilt| floors change nothing: 53-56% at every level
    training was 73% of 44, controls 49%
```

**By the pre-registered rule this is a FAIL.** The spec stands as written and is
not to be revived by adding a parameter.

### Why the test was not equivalent - recorded, not as an excuse

```
    TRAINING  5-minute    n=44   median  57 bars   median $190,198 in window
    OUT-OF-SAMPLE hourly  n=40   median   5 bars   median  $14,865
```

13x thinner. NOT the hourly substitution - aggregation does not lose volume. It
is the draw: the OOS pool held 601 movers so a random sample reaches the long
tail (MAZE, ONT, ALH, SSTK, PRAX), while the training period's 67 movers
happened to contain the large caps (CRM, CRWD, DELL, SNOW, OKTA). The samples
differ in LIQUIDITY, not only in time. Any future out-of-sample draw must be
matched on SPAN liquidity or the comparison is between samples, not periods.

### The tempting subset, and why it is NOT accepted

```
                        TRAINING          OUT-OF-SAMPLE
    all cases      32/44 = 73% p 0.002   22/40 = 55% p 0.318
    bars >= 5      29/40 = 72% p 0.003   14/20 = 70% p 0.058
    bars >= 20     18/27 = 67% p 0.061    8/11 = 73% p 0.113
```

Rejected for two reasons, the second being the stronger:

1. The frozen spec has no bar minimum. This file says adding one back later is
   re-tuning, and re-tuning turned 82% into 27% once already.
2. **THE EVIDENCE IS INTERNALLY INCONSISTENT.** A genuine measurement-quality
   filter would make bars AND dollars both help. In training, bars >= 5 gives
   72% while SPAN dollars >= 500k gives **36%** - worse than chance. Size
   anti-correlates with accuracy while bar count correlates with it. That is not
   the signature of a measurement filter; it is the signature of a lucky cut.

### What is now live, as a NEW hypothesis needing its own first test

"The SPAN signal requires a minimum number of traded bars" - untested. To
test it: a third draw matched on SPAN liquidity to the training sample, with
the bar minimum fixed in writing beforehand, scored once.
