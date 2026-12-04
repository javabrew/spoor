# FAILED CONFIRMATION 2026-11-02 — LR 1.14 [0.58, 2.40]

```
                             TRAINING (279)      CONFIRMATION 2023-24 (138)
  LR+                      1.92 [1.15, 3.43]      1.14 [0.58, 2.40]
  precision for DOWN       64% vs 48% = +15pt     52% vs 49% = +3pt
  AUC of r21               0.393                  0.480 [0.385, 0.581]
  weaker stock gapped down 59%                    52%
  2023 alone 0.578 (WRONG SIDE of 0.5)   2024 alone 0.423
```

138 gated cases of 877 drawn / 422 priced. 67 DOWN / 71 UP, 92 anchor dates.

**The fire slice is 27 cases so a fail there is weak evidence - but the
better-powered statistic is the AUC over all 138, which reads 0.480, and that
AGREES with the 2,047 non-gated movers at 0.479.** Two independent samples at
~0.48 give a consistent picture: the true effect is about +3 points, and the
+15 measured inside the gate was in-sample inflation.

**The 'gate matters' finding did NOT replicate either.** That difference had a
bootstrap CI of [-0.161, -0.016] excluding zero and was still an artifact of
the 279 cases I had searched.

One design choice DID work: the rule was written as 'bottom 20% of its own
sample' rather than a hard -10.5%. The 2023-24 threshold came out at -5.8%
because that period ran stronger (median r21 +6.2%), and the self-normalising
form absorbed the regime shift instead of breaking on it. Keep that pattern.

---

# FROZEN SPEC — 21-DAY UNDERLYING DRIFT, PUT SIDE ONLY

Written 2026-11-02 **before the 2023-24 sample was priced.** Scored ONCE.

Scope: **DOWN / puts only.** The call side showed higher precision in training
(67% vs 64%) but the user's instruction is that calls need their own metrics,
so no call-side number from this spec is a pass or a fail.

---

## THE SIGNAL — stock price only, no option data

For each case, `r21 = close(pre_end) / close(21 sessions before pre_end) - 1`,
where `pre_end` is the last session before the anchor.

**FIRE on the bottom 20% of the confirmation sample by `r21` -> predict DOWN.**

The threshold is the confirmation sample's OWN 20th percentile, not a
hard-coded number, so a different volatility regime cannot break it. Training's
absolute threshold was `r21 <= -10.5%` and is reported alongside for reference
but is NOT the rule.

---

## THE SAMPLE

- `data/earn_cal.json`, SEC 8-K item 2.02 acceptance instants.
- Acceptance UTC -> America/New_York. At or after 16:00 ET -> next session;
  before 16:00 ET -> that session if it is one, else the next. `pre_end` = the
  session immediately before the anchor.
- **Calendar 2023 and 2024 ONLY.** The 279 cases of 2025-2026 are TRAINING and
  are excluded. No pooling to rescue a failure.
- `|gap| >= 10%`, `close(pre_end) >= $15`, one case per company (the largest
  `|gap|` in the window).
- **Gate, unchanged from training: `IV_case >= 0.75` AND median option premium
  traded `>= $50,000/day` over the 6 sessions before the anchor.** IV_case is
  the median near-money implied vol from the nearest expiry with >= 4 readings,
  same machinery as `combo_pick.py`.
- Draw: all 869 qualifying 2023-24 movers are priced. No sampling, no stopping
  early on a favourable read.

---

## PASS LINE

Primary: **LR+ = P(fire | DOWN) / P(fire | UP) >= 1.5**, with a cluster-robust
95% CI (bootstrap over ANCHOR DATES, 5,000 draws) **excluding 1.0**.

Reported but not pass/fail:
- precision for DOWN when fired, against the sample's DOWN base rate;
- the AUC of `r21` over the whole gated sample (lower = better for this
  direction), with its CI.

If the gated sample comes in **under 100 cases the result is UNDERPOWERED** and
is called neither a pass nor a fail. At ~173 cases a 20% fire rate is ~35 fires;
detecting 64% against a 48% base at n=35 is roughly 55% power, so a FAIL will be
weaker evidence than a PASS.

---

## TRAINING REFERENCE — recorded now so it cannot drift

```
  279 gated cases, 135 DOWN / 144 UP, base rate 48%
  bottom 20% by r21 (n=55, threshold -10.5%):
      precision 64%   base 48%   +15 points   LR+ 1.92  [1.15, 3.43]
  whole-sample AUC of r21 for DOWN: 0.393
  2025 alone 0.411   2026 alone 0.355
  max-statistic p over the 6 candidate features: 0.0127
  the SAME signal on the 2,047 NON-gated movers: +4 points, AUC 0.479
```

## PROHIBITED

- No re-choosing the 20% slice, the 21-day lookback, or the gate after seeing
  the result. The band `-7%` to `-26%` found in training is NOT in this spec:
  it was an in-sample observation on 279 cases and adding it would be fitting.
- No reporting the call side as a result.
- No pooling with training.
- Absent data is absent. A case missing a price 22 sessions back is dropped
  before scoring, not defaulted.
