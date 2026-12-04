# The 15-case tick-tape test — results

Calls committed in `calls.md` before any outcome was consulted, then scored
once with `score_calls.py`. Collection: `collect_ticks.py`, 6 pre-anchor
sessions, 2 nearest live expiries, strikes 0.8-1.2x spot, stock price attached
at every option trade's timestamp.

## Headline

```
  my calls          7/11 = 64%      always-guess-UP = 77%     LOST to baseline
  UP calls only     6/7  = 86%      P(UP)   = 77%             +9 pt
  DOWN calls only   1/4  = 25%      P(DOWN) = 23%             +2 pt  = nothing
  wing weight       6/13 = 46%                                worse than chance
  coverage          11/13 labelled, 2 abstentions
```

13 clean cases (FFIV and HXL excluded as contaminated), 10 UP / 3 DOWN.

## Every DOWN call, with the footprint it rested on

```
  APG   2026-10-29   +8.8%   no    2500x2500 put VERTICAL in one instant
  REGN  2026-10-30  +13.6%   no    3 sessions 20/20/37 lots, 13-venue sweep
  BTSG  2026-10-30  +11.0%   no    two near-money put SWEEPS, 19 and 9 venues
  RMD   2026-10-30   -9.1%  YES    250-lot outright BLOCK, then 35/36/54/53/90
```

## Every UP call

```
  SMG   2026-10-15   +9.0%  YES    100-lot ATM call block + 370-lot sweep
  HAS   2026-10-20  +11.3%  YES    1000-lot call block; 800 in 3 clips / 43s
  KEYS  2026-10-22   -8.8%   no    275-lot call block; 17-19 venue sweeps
  LH    2026-10-28   +8.8%  YES    one 35-lot call block, only outright order
  TXT   2026-10-29  +11.7%  YES    626-lot ATM call sweep, 10 venues
  FDXF  2026-10-30  +14.7%  YES    632-lot call block + three 18-venue sweeps
  GPN   2026-10-30  +13.2%  YES    seven identical 200-lot clips in 10 min
```

Abstentions: PNR (actual UP), ZWS (actual DOWN).

## THE ERROR: put size is hedging, not conviction

All three false DOWN calls were large put footprints, and all three preceded UP
moves. The explanation was already written in [[wing-asymmetry]] before this
test began: **the put wing is dominated by protective BUYING.** A manager
hedging a long book buys near-money puts in size; on the tape it is
indistinguishable from a bearish bet and means close to the opposite.

I read APG's 2500 lots of puts as conviction. It was most likely insurance.

## Second error: I ignored my own stated objection

KEYS was my only wrong UP call, and in `calls.md` I had already written that its
shape was wrong — buying into a 15% decline, activity tapering before the event
— and that "if the selector gains a clause requiring activity to PEAK on span
1-2, KEYS becomes UNKNOWN." Honouring that would have made UP calls 6/6.

**My caveats carried more information than my verdicts.** Worth treating a
self-raised structural objection as disqualifying rather than as a discount to
confidence.

## Calibration

```
  band        n   right   observed
  80-100%     2     2      100%
  65-79%      6     3       50%
  50-64%      3     2       67%
```

High confidence meant something; mid confidence meant nothing.

## Wing weight is confirmed useless

46% on 13 cases, below chance and far below always-UP. We disagreed on 4 cases
and I won 3 (HAS, LH, RMD; lost REGN). Premium-weighted wing ratios should not
be used again — they measure how much STRUCTURE traded, since a strangle adds
premium to both wings while expressing no view.

## SUGGESTIONS — none applied

1. **Never call DOWN from put size.** Measured here, not assumed.

2. **The quote pass may invert the whole result, and is the highest-value next
   step.** If APG's 2500-lot 40P and BTSG's two put sweeps were SOLD rather
   than bought — bullish credit spreads, premium collected into strength — then
   those cases were correctly bullish and the rule flips from "big puts -> DOWN"
   to "big puts SOLD -> UP". That converts 3 errors into 3 correct calls. It is
   the most plausible single explanation and it is answerable.

3. **A DOWN detector cannot be built on 3 DOWN cases.** This pool is 77% UP.
   The balanced 8-DOWN/8-UP set drafted earlier is the right design.

4. **n=1 each, track but do not believe:** the only correct DOWN rested on an
   outright BLOCK, while the three wrong ones were a vertical, a sweep sequence
   and scattered accumulation.

5. **Nothing here is established.** 7 of 11 has a 95% interval of roughly
   [31%, 89%]. The firm result is the negative one: no edge over always-UP.

## Method fixes found during the run (already applied to the scripts)

- package detection must be **pairwise**, not "all orders in the instant match"
  — a 748x748 HAS spread was mislabelled a block by that bug
- package detection must **not require a shared expiry** — FFIV's 250-lot
  "block" was half a cross-expiry strangle, and `FROZEN_block.md` was built on
  that misidentification
- a **vertical is not a strangle**: a strangle is directionless, a vertical is
  directional and bounded
- never gate on **absolute dollars** — it penalises thin chains, where an
  informed actor is most visible; three separate times it pushed me to abstain
  wrongly
- read a case only when **both expiries are collected** (`ready.sh`) — a
  partial KEYS read showed $62k of put premium where the true figure was
  $2,264k
- the dormancy screen misses **sustained declines**: KEYS fell 14.7% over eight
  sessions with no single day above 5%
