# FROZEN SPEC: reach_w

**Written 2026-11-05, before any post-October data existed. Nothing below may be
changed by whoever scores it. If a parameter looks wrong, that is the point.**

## Why this is frozen rather than tested now

The user, 2026-11-05: *"but you never do clean..."* - correct. Two days of work
on these panels was one continuous search: look, notice, build, test, fail,
look again. Every test informed the next. A sealed 2026 holdout does not clean
that, because the feature was invented by someone who had already seen the
whole dataset's shape.

The 304-case same-window holdout running on 2026-11-05 is better than nothing
but is still the same three months, the same regime, the same `broad_gaps.json`.
**Only a FORWARD test is clean.**

## The feature

Over PUT bars in the pre-event window with ask share >= 0.75, requiring at
least 10 such bars in the case:

```
  reach   = (spot - strike) / (spot * iv * sqrt(dte / 365))
  reach_w = premium-weighted mean of reach, weights = volume * close * 100
```

Strike distance expressed in IMPLIED MOVES, not dollars or percent. The claim
is that an informed buyer knows roughly how large the coming move is and buys
inside it, while a hedger buys a fixed percentage out of the money, which in
implied-move units lands further away.

Five-minute bars. NOT hourly - an hourly bar pools sixty minutes of flow so the
0.75 one-sided filter selects a different population, and testing there is
meaningless (established 2026-11-05).

## The prediction

**LOWER reach_w predicts a DOWN gap.** Fire when `reach_w < 0.10`.

In-sample on 96 cases (panel_parts, Aug-Oct 2026):
```
  AUC 0.304   max-statistic p = 0.0045 over the 6-feature choice
  reach_w below    DOWN   UP   P(down)
      0.00            9    2      82%
      0.10           17    5      77%
      0.20           27   15      64%
      0.30           39   26      60%
   (all cases)       47   49      49%
```

## PASS / FAIL

On cases with anchors from **2026-11-06 onward**, collected later, both must hold:

1. **AUC < 0.5 with the 95% CI excluding 0.5**
2. **the reach_w < 0.10 cell beats that sample's own base rate**

Anything else is a FAIL. Do not adjust the threshold, the ask-share cut, the
10-bar minimum, the weighting, or the sign.

## What the p-value does NOT cover

p=0.0045 covers choosing the best of six features. It does NOT cover: choosing
this panel, the 0.75 ask filter, the 10-bar minimum, premium weighting, puts
rather than calls, or five-minute rather than hourly. Each was a decision and
they multiply. The true in-sample figure is worse and unknowable.

## How to score it

`study/spoor/reach_holdout.py` implements the feature exactly. Point it at a
panel built by `study/spoor/parts.py` containing only post-2026-11-05 anchors.
Run once.

## Collection

5-minute retention is 90 days. `parts.py` is incremental and skips what is
already stored. **Run it monthly** or the window rolls past and the cases are
gone permanently.
