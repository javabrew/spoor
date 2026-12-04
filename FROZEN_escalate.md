# RETIRED 2026-11-02, BEFORE ANY CONFIRMATION DATA WAS COLLECTED

**The user: "It is concerning that 3 sessions bad LR, 4 sessions - LR = 2".**
Correct, and it kills the spec. The full run-length gradient at growth 1.5x,
peak 100, on the 279 training cases:

```
  minlen  fires        LR all   2025   2026
       2    125 (45%)    1.23   1.23   1.22
       3     56 (20%)    1.15   1.58   0.76
       4     25  (9%)    1.90   2.00   1.71   <- where this spec was frozen
       5      6  (2%)    5.33   4.00   2.29
       6      2  (1%)    1.07      -      -
```

**Not a dose-response.** A real accumulation effect must be MONOTONE in run
length - each extra escalating session is more evidence of the same actor.
1.23 -> 1.15 -> 1.90 -> 5.33 -> 1.07 is a random walk with shrinking n, and
the 3-session cell is BELOW 1 in 2026.

**And minlen=4 was chosen BECAUSE 3 looked inconsistent** - fitting the
parameter to the noise, the same error that produced the 1.92 in
FROZEN_combo.md. The training data already fails the test that would have
validated the idea, so **no collection was needed and none was done.**

Kept for the record: `minlen=2` gives LR 1.23 on 125 fires with both years at
1.23 / 1.22 - the most reproducible number in the project, and useless: 1.23
is far below the ~2 the economics need, and a 45% fire rate fails the
minority-firing requirement.

The equity backfill run for this spec DID complete and is a lasting asset:
`broad_daily.json` now holds 2022-12-29 onward for 3,164 of 3,447 symbols
(1,532,975 closes added, 0 chunk failures).

---

# FROZEN SPEC — THE ESCALATING-VOLUME TRACE

Written 2026-11-02, **before the confirmation data exists.**
Origin: the user's hypothesis — "If you monitor very shallow initially 2-sigma
PUT strikes progressing say 2-56-235-467 in volume with growing OI it must be a
buyer and most likely informed one."

Scope: PUTS / short side only. Calls and a "no action" state are out of scope.

---

## THE SIGNAL — one cell, no grid, no variants

A case FIRES if **at least one put contract** satisfies all six clauses:

1. **RUN LENGTH** — at least **4 consecutive collected sessions**.
2. **ESCALATION** — each session's volume is **>= 1.5x the previous session's**.
3. **DEPTH, EVERY DAY** — `ln(S_d / K) / (IV_case * sqrt(T_d)) >= 2.0` on
   **every** session of the run, where `S_d` is the underlying close on that
   session (spot AT THE TIME, never the case spot) and `T_d` is days to expiry
   from that session over 365.
4. **SIZE** — peak session volume in the run **>= 100 contracts**.
5. **OPEN INTEREST GROWS** — `OI(last session of run + 1) > OI(first session of
   run)`. DXFeed books OI with a **one-session lag**, so day *d*'s trades appear
   in `OI(d+1) - OI(d)`. A case where the required OI session was not collected
   **does not fire** — it is never treated as missing-and-therefore-passing.
6. **PRE-EVENT ONLY** — every session of the run is on or before `pre_end`,
   the last session before the anchor.

Volume is summed per (date, expiry, side, strike) before any test.
Rows with volume <= 0 or close <= 0 are dropped.

**SIGNAL FIRES -> predict DOWN.**

### Why these numbers, fixed now

- `1.5x` and not `2.0x`: the user's own canonical sequence 2-56-235-467 has a
  final step of 467/235 = **1.987**, which fails a 2.0x threshold. The spec must
  admit the example that motivated it.
- `4 sessions` and not 3: at 3 sessions the grid's year split was 2.17 / 0.86 —
  inconsistent. At 4 it was 2.00 / 1.71.
- `100 contracts` and not 500: 500 cut the fire count to 12 and the LR to 1.49.

---

## THE SAMPLE — fully specified so collection cannot be steered

- Source: `data/earn_cal.json`, SEC 8-K item 2.02 acceptance instants.
- **Anchor** = the reaction session. Convert acceptance UTC to America/New_York.
  At or after 16:00 ET -> the next session; before 16:00 ET -> that session if it
  is a session, else the next. `pre_end` = the session immediately before the
  anchor.
- **Window: calendar 2023 and 2024 ONLY.** The 279 cases already collected
  (2025-2026, `deeptest.csv` + `combotest.csv`) are TRAINING and are excluded
  from the confirmation score.
- `|gap| >= 10%` where gap = anchor close / pre_end close - 1.
- `pre_end` close **>= $15**.
- **One case per company**, the first qualifying anchor in the window.
- Liquidity/IV gate, unchanged from training: `IV_case >= 0.75` and median
  option premium traded **>= $50,000/day** across the pre-span.
- Option detail: both wings, strikes within **+-35%** of the case spot, the
  next 2 expiries **including third-Friday monthlies** (weekly-only expiry
  lists returned zero options for 8 of 50 names once already).
- Collect **2 sessions past `pre_end`** so clause 5 is always evaluable.

Requires an equity daily backfill — `broad_daily.json` currently starts
2025-01-02; DXFeed equity daily reaches 2022-12-29.

---

## THE TEST — scored ONCE

Primary statistic: **LR+ = P(fire | DOWN) / P(fire | UP)**.

Confidence interval: bootstrap resampling **ANCHOR DATES**, not cases
(measured ICC 0.099), 5,000 draws, percentile method.

### PASS LINE

**PASS requires BOTH:**
- **LR+ >= 1.5**, and
- the cluster-robust **95% CI excludes 1.0**.

**Secondary, reported but NOT part of pass/fail:** precision for DOWN when
fired, against the DOWN base rate in the same sample. The economics need ~65%
to pay +30%/trade behind the IV gate.

### Power

80% power at LR 1.9 and a 9% fire rate needs ~821 cases (410/side). Training
holds 279. If the collected confirmation sample is **under 250 cases the result
is reported as UNDERPOWERED**, with the LR and CI stated, and is **not** called
a pass or a fail.

---

## PROHIBITED — the errors this spec exists to prevent

- No re-tuning any of the six clauses after seeing the confirmation data.
- No scoring a grid and reporting the best cell. One cell. (The previous frozen
  spec's 1.92 was the max of a search; the max-statistic null over 9 cells has a
  95th percentile of 3.41.)
- No substituting a fallback value for a missing session, in either direction.
  Absent data is absent, never a measurement. This happened twice on
  2026-11-02 — an IV of 0.000 printed as "IV flat", and a missing next session
  silently replaced by the trigger day's own OI.
- No pooling training with confirmation to rescue a failed result.
- No adding a second leg. A high-IV leg was added to the last frozen spec and
  it turned out to supply the entire lift while carrying no directional
  information.

---

## INDEPENDENT SECONDARY (separate spec, separate line, cannot rescue the above)

The 21-day underlying drift, stock data only: rank the confirmation cases by the
underlying's return over the 21 sessions ending at `pre_end`.

- Pre-registered claim: **AUC < 0.5** for "high r21 predicts DOWN", i.e. weak
  stocks gap down.
- PASS: AUC <= 0.45 with a cluster-robust 95% CI excluding 0.50.
- Training values, for reference: 0.393 on the IV-gated 235, 0.479 on the
  1,753 non-gated — the gate interaction has CI [-0.161, -0.016].

---

Training reference values, recorded now so they cannot drift:
`(minlen 4, growth 1.5x, peak 100, OI growing)` on 279 cases ->
**LR 1.90, 25 fires (9%), 2025: 2.00 on 15 fires, 2026: 1.71 on 10 fires.**
Max-statistic p over the 9-cell grid: 0.159. Best-cell CI [0.75, 12.64].
