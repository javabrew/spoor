# FAILED CONFIRMATION 2026-11-02 — THE LIFT DID NOT TRANSFER

```
  1,500 random (symbol, session) pairs; 780 had put data; 1,497 scorable
  BASE RATE 52 of 1,497 = 3.5 of 100 saw a >=15% down gap in the next 20 sessions

  group                        cases   dn of 100   vs base        95% CI
  all scorable cases            1497        3.5      1.00x     [2.5, 4.4]
  bearish vertical present       208        1.4      0.42x     [0.0, 3.4]
  CANDIDATE (bear, no bull)       56        0.0      0.00x     [0.0, 0.0]
  bullish only (validity)         35        5.7      1.65x     [0.0, 14.3]
  neither structure             1254        3.7      1.08x     [2.8, 4.8]
```

**VERDICT: FAIL.** Pass line 10 of 100; the spec predicted 7.9 of 100 if the
2.26x training lift transferred. It transferred as NOTHING.

**DO NOT read 0 of 56 as an inversion.** At a 3.5-of-100 base rate you expect
~2 hits in 56 and get zero 13% of the time by chance. The bullish group's 5.7
of 100 is 2 hits where 1.2 were expected. **Everything in that table is noise
around the base rate. The finding is NO SIGNAL, not a reversed signal.**

**WHY TRAINING SHOWED 2.26x - the activity confound in disguise.** The bearish
structure fires on 208 of 780 cases with put data = 27%, i.e. the more actively
traded names. In `panel_signed.csv` one case in five was DELIBERATELY a down
event, and those event cases were also the more active ones - so the structure
tracked activity and activity tracked 'is an event' BY CONSTRUCTION OF THAT
SAMPLE. In a random draw, activity predicts nothing. **The mirror test looked
clean inside the constructed sample and was measuring the same artefact.**

**LESSON: a mirror/validity check run on an outcome-selected sample does NOT
establish direction.** It only rules out activity if the sample itself was not
built around the outcome. Run the mirror on a RANDOM draw or not at all.

Data: `panel_vert.csv` (107,346 rows, 780 cases), `vert_draw.json` (seed
20261102). Code: `scratchpad/collect_vert.py`, `scratchpad/vert_score.py`.

---

# FROZEN SPEC — PUT VERTICALS, DOWN SIDE

Written 2026-11-02, **before any confirmation data exists.** Scored ONCE.
Origin: the user's instruction that OTM put buying may not be the best pattern,
and that the two put-chain signs should both be built with the intersection
excluded from candidates.

Scope: **DOWN side only, PUT CHAIN only.** Calls and a "no action" state are out.
Both put-chain signs are in scope — the "bullish" structure is a put credit
spread, not a call position.

---

## THE TWO DETECTORS

Both operate on one `(symbol, session, expiry)` triple. Only **OTM puts**
(strike < spot that session). Volume > 0, close > 0, bid_volume + ask_volume > 0.
`ask_share = ask_volume / (ask_volume + bid_volume)`.

A **PAIR** is two strikes `K_hi > K_lo` traded in the same symbol, same session,
same expiry, with volume matched: `min(v) / max(v) >= 0.50`.

**BEARISH (put debit spread, bought)** — fires when a pair has
`ask_share(K_hi) >= 0.70` AND `ask_share(K_lo) <= 0.30`, i.e. the higher strike
printing at the offer and the lower at the bid, with
`(px_hi - px_lo) > 0` and `min(v) * (px_hi - px_lo) * 100 >= $5,000`.

**BULLISH (put credit spread, sold)** — the mirror: `ask_share(K_hi) <= 0.30`
AND `ask_share(K_lo) >= 0.70`, same volume match, same $5,000 floor on
`min(v) * |px_hi - px_lo| * 100`.

### A DOWN CANDIDATE fires when, anywhere in the pre-window:
**at least one BEARISH pair is present AND no BULLISH pair is present.**

### Why these parameters — the middle of the plateau, not the peak

All 27 cells of the training grid landed between 1.46x and 2.58x the base rate.
`vtol 0.50`, `0.70/0.30` and `$5,000` is the GEOMETRIC MIDDLE of that grid, not
its maximum. The maximum was 2.58x at `vtol 0.30 / 0.70-0.30 / $5,000` and is
deliberately NOT taken. The `$1,000` floor was consistently the weakest row
(1.46-2.09x against 1.93-2.58x at $5,000) and is excluded on that basis.

---

## THE SAMPLE — drawn WITHOUT reference to outcome

This is the part that must not be compromised, because the training sample was
built by an earlier study that deliberately over-weighted down events.

- Universe: optionable US names, close >= $15 on the draw date.
- Draw **(symbol, session) pairs at random** across 2023-01 to 2026-10. No
  selection on gaps, vol, liquidity or anything else outcome-related.
- **Pre-window** = the 20 sessions ending on the draw date.
- Collect the full OTM put chain for those 20 sessions, both nearest expiries
  past the draw date, **with `bid_volume` and `ask_volume`**. Without the side
  split the detectors cannot run at all.
- **OUTCOME** = did the stock gap down **>= 15%** on any single session in the
  20 sessions AFTER the draw date.
- **ONE OBSERVATION PER (symbol, draw date).** Never per contract, strike,
  expiry or contract-day — see the AMD case, where 112 contract-days encoded one
  decline.

---

## THE TEST

Primary: **precision** — of the cases where a DOWN candidate fired, what share
saw a >= 15% down gap in the next 20 sessions — stated against the base rate in
the same drawn sample.

CI: bootstrap resampling **cases**, 5,000 draws, percentile method.

### PASS LINE

**Precision >= 10 of 100, with the 95% CI excluding the sample's own base rate.**

10 of 100 is the breakeven for a 15% OTM put bought at twice fair value
(a winner returns 10.6x, so 1/10.6 = 9.5%).

### BASE RATE, MEASURED ON THE DRAWN SAMPLE 2026-11-02 (an input, not a tuning)

1,500 random (symbol, session) pairs drawn from 1,131 optionable names,
2023-03 to 2026-09, close >= $15, seed 20261102, written to `vert_draw.json`.
761 distinct symbols, 695 distinct dates.

**52 of 1,497 cases saw a >= 15% single-session down gap in the next 20
sessions = 3.5 of 100.** That is 2.5x my pre-draw guess of 1.4 of 100.
**THE PASS LINE IS UNCHANGED AT 10 OF 100.** If the 2.26x training lift
transfers, precision lands near 3.5 x 2.26 = 7.9 of 100 - short of 10, but much
closer than the 3.2 predicted below.

### THE ARITHMETIC THAT SAYS THIS WILL PROBABLY FAIL — stated now, not after

The training lift was 2.26x on a sample whose base rate was **21 of 100**,
because that sample was constructed with one case in five being a down event.
**The real-world base rate for a >= 15% down gap in a 20-session span is around
1.4 of 100.** If the lift transfers unchanged, precision would be
`1.4 x 2.26 = 3.2 of 100` — well short of the 10 required.

So the honest prediction is FAIL on precision. The spec is still worth running
because it measures two things nothing on disk can:
1. **does the 2.26x lift transfer to a real base rate at all** — lift and
   precision are different claims, and only the lift was ever measured;
2. **the real base rate itself**, drawn properly rather than inherited from a
   study that selected on outcome.

If the lift holds but precision is ~3 of 100, the conclusion is that the
detector works and the POOL is wrong — which points at pool narrowing
(30 plausible names rather than 1,000) as the remaining lever, not at a better
detector.

### Power

At a 1.4-of-100 base rate and a ~20% firing rate, 1,500 drawn cases give ~300
fires containing ~10 true positives. That resolves a 3-of-100 reading but NOT
the difference between 3 and 10. **Under 1,000 drawn cases the result is
reported as UNDERPOWERED**, with precision and CI stated, and called neither a
pass nor a fail.

---

## TRAINING REFERENCE — recorded now so it cannot drift

```
  panel_signed.csv, 473 cases with OTM put trades, base 21 of 100 are down events
  bearish present                   100 cases   35 of 100 down   1.66x
  bearish present, bullish ABSENT     23 cases   48 of 100 down   2.26x  CI [26,70]
  bullish present, bearish absent     14 cases   14 of 100 down   0.68x
  neither structure                  359 cases   18 of 100 down   0.83x
  all 27 grid cells 1.46x - 2.58x; max-statistic permutation p = 0.0022
  year split: 2023-24 3.26x (n=14), 2025-26 1.39x (n=9)
```

## PROHIBITED

- No re-tuning `vtol`, the ask-share thresholds, the $5,000 floor, the 20-session
  windows or the 15% gap threshold after seeing the result.
- No scoring a grid and reporting the best cell. One cell.
- No pooling with `panel_signed.csv` to rescue a failure.
- No substituting a fallback for missing `bid_volume`/`ask_volume`. A session
  without the side split is dropped, never defaulted to 0.5.
- No row-level counting. One observation per (symbol, draw date).
- No call-side reading reported as a result. The bullish put credit spread is in
  scope; the call wing is not.
