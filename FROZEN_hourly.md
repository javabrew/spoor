# FAILED CONFIRMATION 2026-11-03 — THE PRIMARY INVERTED

```
  60 fresh cases drawn, 45 collected, 40 with a usable put side split
  on the last pre-event session.  15 DOWN / 25 UP.
  anchors 2026-08-08 .. 2026-10-24, unscheduled only, NO overlap with training

  feature                          training   confirmation        95% CI
  put ask share, LAST session       0.733        0.363        [0.195, 0.552]  <- PRIMARY
  put ask share, whole window       0.726        0.504        [0.321, 0.695]
  call ask share, LAST session      0.292        0.372        [0.192, 0.571]
  call ask share, whole window      0.408        0.403        [0.223, 0.599]
```

**VERDICT: FAIL.** Pass line was AUC >= 0.65 with the CI excluding 0.500.

**The put signal INVERTED** - training said puts are BOUGHT before down moves
(0.733); the fresh sample says SOLD (0.363; down cases 0.385 vs up cases 0.501).

**THE WINNER'S CURSE, exactly.** The two PUT features had the HIGHER training
AUCs and both collapsed. The two CALL features reproduced - 0.408 -> 0.403 and
0.292 -> 0.372, same side of 0.5 both times. **I froze the max-AUC feature, and
the max in training is the one most inflated by selection.** Fourth instance in
two days: 1.92 -> 0.77, 1.90 -> killed by its gradient, 2.26x -> 1.0x, 0.733 ->
0.363. **Freeze the SECOND-best, or the average of the family, not the maximum.**

**Neither call feature is significant out of sample either** - both CIs include
0.500. A directionally consistent call-side reading across two independent
samples, significant in neither. Worth recording, not worth trading.

Data: `panel_hourly_oos.csv` (61,435 rows), `hourly_draw.json`.

---

# FROZEN SPEC — HOURLY PUT ASK SHARE, DIRECTION

Written 2026-11-03 **before the confirmation cases were drawn or collected.**
Scored ONCE.

## THE SIGNAL — one number per case

On the **last pre-event session** (`pre_end`), over hourly bars, across all PUT
contracts with volume > 0, close > 0 and `bid_volume + ask_volume > 0`:

    put_ask_share = SUM(ask_volume x close) / SUM((ask_volume + bid_volume) x close)

dollar-weighted. **HIGHER put ask share -> predict DOWN.**

Secondary, reported but not pass/fail: the same over the whole collected window,
and the CALL ask share (training says calls are SOLD before down moves).

## THE SAMPLE — drawn and collected after this file was written

- Universe: the names in `data/equity_daily.json` with a strike grid in
  `data/strike_conv.json`, close >= $15 on `pre_end`.
- **Window: anchors from 2026-08-08 to 2026-10-24.** The training panel
  (`panel_oos1h.csv`) ends at 2026-08-07, so there is NO overlap.
- A case is a single-session gap of **>= +15% (UP) or <= -15% (DOWN)**.
- **UNSCHEDULED ONLY:** no 8-K item 2.02 acceptance within +-3 days of the
  anchor, checked against `data/earn_cal.json`. This is the contamination that
  made 1 in 6 AMBUSH cases an earnings event in `signed_draw.json`.
- One case per company, the largest |gap| in the window.
- Hourly bars, both wings, puts 0.60-1.05 and calls 0.95-1.40 of spot, every
  Friday expiry to 45 DTE, from `pre_end - 30 days` through `pre_end`.
- **ONE OBSERVATION PER CASE.** Never per contract or per bar.

## PASS LINE

**AUC >= 0.65 for "higher put ask share on the last session -> DOWN", with a
95% bootstrap CI (resampling CASES) excluding 0.500.**

Training reference, recorded now so it cannot drift:

```
  panel_oos1h.csv, 50 cases (25 DOWN / 25 UP), 2026-02-03 .. 2026-08-07
  put ask share, last session     AUC 0.733   CI [0.586, 0.863]
  put ask share, whole window     AUC 0.726   CI [0.586, 0.862]
  call ask share, last session    AUC 0.292   CI [0.156, 0.447]  (calls SOLD)
  max-statistic permutation over 8 features: p = 0.0297
```

## POWER

At AUC 0.73 and a balanced design, ~40 cases give roughly 80% power to clear
0.500. **Under 24 cases the result is reported as UNDERPOWERED** - stated with
its AUC and CI, and called neither a pass nor a fail.

## PROHIBITED

- No re-choosing the window (last session vs whole span), the wing, the
  weighting (dollar vs contract), the gap threshold, or the unscheduled filter
  after seeing the result.
- No scoring a grid and reporting the best cell. ONE feature is the primary.
- Absent data is absent: a case with no usable side split on `pre_end` is
  DROPPED, never defaulted to 0.5.
- No pooling with `panel_oos1h.csv` to rescue a failure.
