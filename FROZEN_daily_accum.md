# FROZEN SPEC — DAILY ONE-SIDED CALL ACCUMULATION — 2026-11-11
# **RETIRED 2026-11-12 on 1,201 fresh 2024 cases. Result at the bottom.**

Frozen BEFORE any historical data is pulled. The purpose of this file is to fix
every threshold in writing so the 2023–2025 test is a test and not more fitting.
The user, 2026-11-11: "Ok freeze".

This is the DAILY-CANDLE restatement of `FROZEN_accum.md`. That rule needs tick
data for three of its clauses, and ticks reach back about six weeks (IB) or not
at all (dxFeed TimeAndSale is live-only), so it has no history to be tested on.
Daily option candles serve expired contracts back to 2023 WITH open interest —
measured, see VERIFICATION below — so this version does.

## SCOPE — scheduled earnings only

R18 / [[never-mix-scheduled-unscheduled]]. `FROZEN_accum.md` already records
that the tick rule FAILS unscheduled (10 fires, 3 hits, 1.50x, p=0.32). Cases
whose scheduled status is unknown are EXCLUDED, not assumed.

A case is one (stock, earnings event). ANCHOR is the session the market reacts
in: the SEC 8-K item 2.02 acceptance time decides it, and only an acceptance at
or after 16:00 ET gaps the next session ([[earnings-calendar-sec]]).

Universe: **$5–100B** market cap (point-in-time adjusted) with an active,
tradable option chain.

Band fixed 2026-11-11 by the user — *"We only need MIDCAP now"*, clarified as
*"I mean, 5-100 or 5-200"*. $5–100B is taken over $5–200B because the
$100–200B slice is 56 cases, 21 names and **1 UP10** — and those 21 names are
ADBE, AMD, ANET, CSCO, DELL, FISV, INTC, INTU, LMT, MRSH, MU, PANW, QCOM,
REGN, RTX, SNPS, SO, SPGI, SYK, UBER, UPS: exactly the class the original scope
decision excluded by name (*"No AAPL, ORCL, and such"*).

Chosen BEFORE any case was scored, on names rather than on outcomes. Collection
runs on the wider $5–200B band and the filter is applied at scoring, per
[[feedback-collect-all-if-cheap]] — a staged floor left in place has biased a
sample in this theme before.

## THE RULE

    window      the 6 trading sessions immediately before the anchor
                (sessions_before 1..6 — that is the depth actually observed
                in-sample: median 6, p90 6, max 6)

    spot        the CLOSE OF THE PRIOR SESSION. Not the intraday spot: daily
                candles do not have one, and the prior close is what a scanner
                holds at the open.

    step        the chain's own median strike spacing — the median of the
                consecutive differences of its distinct listed strikes

    window on   from  spot − 1 step   to   spot + 3 steps
    strikes     inclusive. NOT strictly OTM: where the grid is coarse the
                nearest strike to the money is often the ITM one, and an
                `otm_at_trade > 0` clause discarded 35% of all large outright
                call orders (see FROZEN_accum.md, AMENDED 2026-11-11).

    contract-   a contract-day counts only if OPEN INTEREST ROSE:
    day gate      dOI = OI(d+1) − OI(d) > 0
                OI lags one session ([[oi-lag-and-missing-data]]).
                open_interest <= 0 is MISSING, never read as zero
                ([[oi-zeros-are-missing]]).

    session     for each session and each side, sum across the strike window
    dollars       volume × close × 100
                over the contract-days that passed the dOI gate.

    FIRES when  >= 2 sessions carry >= $10,000 of CALL dollars
         AND    NOT >= 2 sessions carrying >= $10,000 of PUT dollars

    predicts    a gap >= +10% on the anchor session

Output space is UP10 or nothing. There is no DOWN claim (R2, R3, R13).

## WHY $10,000 AND >= 2 SESSIONS

$10,000 is NOT the best-scoring floor — $20,000 scores marginally higher
(3.21x against 3.07x). It is chosen because it is the same economic threshold
the tick rule expressed: 4 orders × $2,500 per order = $10,000. Picking the
higher number on its score is how a sweep becomes a fit.

>= 2 sessions is the accumulation term, and it is the point of the rule. Every
earlier marker in this theme keyed on one large print and died on the activity
confound. This one keys on a buyer RETURNING.

## PRE-DECLARED ROBUSTNESS GRID

Reported alongside the primary, never substituted for it:

    floor         $5,000 / $20,000 / $40,000 per session
    sessions      >= 3 as well as >= 2
    strike window spot − 1 step to spot + 2 steps, and to + 4 steps

In-sample these ran 2.68x–3.21x on the floor sweep and 3.84x at ($10,000, 3
sessions) but only 2.24x at ($20,000, 3 sessions). A pooled result that depends
on one corner of this grid is a fit, not a finding.

## IN-SAMPLE NUMBERS THIS MUST BE COMPARED AGAINST

Scheduled cell, 181 cases, reweighted to the population outcome mix (UP10 11.3%
/ UP_SOME 19.3% / FLAT 38.3% / DN_SOME 20.2% / DOWN10 11.0%, from 34,624 SEC
8-K item 2.02 reactions):

    PRIMARY   19 fires   7 UP10   37% raw precision   3.07x lift   p = 0.007
              0 DOWN10 fires

    the tick rule for reference, same cell:
              15 fires   6 UP10   40%   3.34x   p = 0.008

The two rules share 15 of 19 fires.

Realised payoff of the fired calls, scheduled cell, exited at the anchor close:

    UP10      n= 6   mean 3.23x   median 2.95x   worst 1.91x
    UP_SOME   n= 3   mean 1.68x
    FLAT      n= 6   mean 0.72x   — a non-event costs 28%, it is NOT free
    DN_SOME / DOWN10  no fires. A call in a DOWN10 case returns 0.13x.

    expected multiple per trade, reweighted:  1.98x
      down cells forced to the FLAT fire rate: 1.67x
      down cells at their 95% upper bound:     1.33x
    break-even is ~1.08x after round-trip cost on a near-money option.

## PASS / RETIRE — DECLARED NOW

The test needs about 30 fires: at 30, if the rule is real there is a 96% chance
of clearing p<0.05, against 54% at 10 fires.

    CONFIRMS   >= 30 fires, precision >= 25%, p < 0.01, AND the result holds
               with 2024Q4 EXCLUDED (>= 20% precision on the remaining fires).
               A pooled pass carried by one quarter is not a pass.
               When more years exist, every individual year must be positive
               too.

    RETIRES    precision <= 15% (which at this universe's 8.0% UP10 base is
               a lift of 1.9x or less),
               OR DOWN10 fires at or above its 5.7% base rate on >= 30 fires.
               NOTE both base rates are the ones MEASURED on the 1,340 scoring
               cases, not the 11.3%/11.0% all-names figures. No reweighting is
               applied - the scoring set is an unselected draw, so precision is
               read off it directly.

    AMBIGUOUS  anything between. Reported as ambiguous and NOT traded. There is
               no third option where the spec gets edited and rescored.

## VERIFICATION ALREADY DONE (2026-11-11)

    EXPIRED CONTRACTS SERVE.  9 events across 2023/2024/2025, 3 names. Front
    monthly expiry: 86–97% of contract-days carry a positive open interest, and
    2023 is no worse than 2025. The BACK month is thin (9–97%) because those
    strikes barely trade — use the front monthly, take the back one only where
    populated. probe_hist_oi.py.

    CANDLE DOLLARS = TAPE DOLLARS.  22,724 contract-days: volume × last price /
    summed order premium has median 1.00, p5 0.88, p95 1.14; 98% within ±25%.
    So volume × close × 100 is a faithful substitute for summed order premium.

    NO LOOK-AHEAD IN THE STEP.  Strike spacing computed from pre-anchor rows
    only is identical for all 181 scheduled cases ([[feedback-drop-anchor-day-
    rows]] has caught this class of bug twice before).

    THE dOI GATE IS LOAD-BEARING.  Without it the rule runs at 1.21x, p=0.425.
    The historical pull cannot skip open interest.

    THE OUTRIGHT CLAUSE IS NOT.  Dropping the multi-leg exclusion gives 7 UP
    rather than 6. It is deleted here, which is what makes a daily version
    possible at all.

## KNOWN WEAKNESSES, STATED BEFORE SCORING

1. The primary rests on 19 fires and 7 hits. That is thin, and it is the reason
   for the historical test rather than an argument against it.
2. Thresholds were chosen on these 181 cases. The floor sweep is flat from
   $10,000 to $40,000, which is reassuring, but flat is not independent.
3. The in-sample pool spans 13 anchor dates, 2026-10-14 to 2026-10-30, and 89%
   of cases cluster on a sector day ([[sector-clusters-one-name]]). Effective
   independent sample is nearer 10–15 than 181.
4. SURVIVORSHIP. broad_daily.json is a 2026-10-31 snapshot
   ([[universe-is-survivors-only]]). Companies ACQUIRED during 2023–2026 are
   absent entirely — roughly 6–12% of the event pool at this market cap. Those
   are cases with call accumulation and an up-gap, so their absence costs
   RECALL and makes the historical test pessimistic, not flattering. This
   corrects an earlier note in this session that had the sign backwards.
5. The exclusivity clause's contribution is UNATTRIBUTED between information
   and chain-quietness: a one-sided build may simply be unreadable in a busy
   chain, which would make quietness a precondition rather than evidence.
6. The exit is modelled at the ANCHOR CLOSE with roughly 25 days still on the
   option. That is the right trade but it has never been executed, so the
   payoff figures carry no slippage.

## WHAT THE HISTORICAL PULL NEEDS

Per case: daily candles (volume, close, open_interest) for the strike window on
both sides, for the front monthly expiry after the anchor, over the 6 sessions
before the anchor plus one session after for the dOI lag. Plus the chain's
listed strikes per date (splits and new listings move the grid), the prior
session's close, and the anchor gap from daily stock closes.

Order of work: 2024 first (~1,100 events, ~130 fires expected — enough on its
own), then 2023 and 2025 only if 2024 confirms.

## AMENDED 2026-11-11 (same day, BEFORE any 2024 data was scored)

The user: *"How you even test on 5 min that requires tick data. Explain"* — the
same objection applies to daily, and harder. Recording the limitation now, so
it cannot be discovered after a result and argued away.

**"$10,000 IN A SESSION" IS NOT "4 ORDERS OF $2,500".** A daily candle cannot
tell one institutional order from a hundred retail trades, and the premise —
the user's own words, *unusual, subtle, reasonable size, confident, one legged
calls* — is about a single actor. Measured on the 58 qualifying call sessions
behind the 19 scheduled fires, by going back to the tick tape:

```
    top order's share of the session's dollars
        median 42%      p25 21%      p75 64%
    sessions where ONE order is >= 50% of the dollars   24 of 58  (41%)
    orders per qualifying session   median 15, p90 126, max 193
    sessions reaching $10,000 with NO single order >= $2,500   3 of 58
```

Both populations are in there. BAND 2026-10-26 is one order for the whole
$40,690; HRI, TXT, CBRE and PSN are 87-97% one order. But RSG 2026-10-29 is 96
orders with its biggest at 4% of the dollars, TEL 91 orders at 9%, KNSA 144 at
8%. Roughly a third of qualifying sessions are crowd-dominated.

Against the non-firing cases' qualifying sessions the fires ARE more
concentrated — median top share 42% vs 31%, one-order-over-half 41% vs 22% —
so the proxy leans the right way. It does not select on it.

**CONSEQUENCE FOR READING THE 2024 RESULT.** The proxy is a MIXTURE of the
single-actor rule and a busyness measure. If 2024 confirms, that confirms the
mixture, NOT the premise. Attributing it to one actor would need the tick-level
rule, which has no history to run on. The reassuring part is that only 3 of 58
sessions cleared $10,000 purely on small trades, so the floor is not merely
measuring crowding — but [[spoor-trace-is-busyness]] is the standing warning
that a +29pt effect in this theme once vanished to -2pt on activity matching,
and this spec has NOT been activity-matched.

**A concentration clause is NOT being added.** It would be chosen on these same
181 cases after seeing this table, which is the definition of fitting, and the
whole point of the freeze is that the spec stops moving. It is recorded as the
first thing to test if 2024 confirms.

## ALSO AMENDED — no reweighting is needed for the historical test

The reweighting was a patch for a gap-selected pool. `hist_cases_2024.json` is
drawn from the earnings calendar with no outcome selection, so it IS the
universe and precision is read off it directly. Measured mix of the SCORING band, $5-100B, 1,340 cases over 360 names:

```
    UP10 8.0%   UP_SOME 17.7%   FLAT 49.3%   DN_SOME 19.2%   DOWN10 5.7%
    (collected band $5-200B for reference: 1,396 cases, UP10 7.7%)
```

Note the UP10 base rate for THIS universe is **8.0%, not the 11.3% all-names
figure** — bigger companies gap less. The pass line of >= 25% precision
therefore represents a **3.1x lift** here, not 2.2x. The pass line stands as
written; the lift it implies is simply higher.

POWER at this size. ~1,340 cases at the in-sample 10.5% fire rate gives ~140
fires. At 120 fires, p<0.01 needs 17 hits (14.2%) and the chance of reaching it
if true precision is 25% is ~100%. One year is therefore sufficient on its own;
2023 and 2025 are confirmation, not necessity.

## AMENDED 2026-11-11 — quarter robustness, and why UP10 outnumbers DOWN10

The user: *"UP 10 is > then DOWN10 everywhere, so we have a built in bias, that
maybe ok"*. Measured on the 1,340 scoring cases, and it is two effects stacked.

**MOST OF IT IS THE THRESHOLD, NOT THE MARKET.** The median gap is +0.06% —
there is no bull drift in the centre. The skew lives in the tails and grows
with the threshold: 1.04 at ±3%, 1.39 at ±10%, 1.62 at ±15%. The cause is that
a simple −10% is a BIGGER move than a simple +10%:

```
    ln(1.10) = +0.0953      ln(0.90) = -0.1054      11% further from zero
```

So "±10%" is not a symmetric test. Measured at matched LOG distance the ratio
falls from **1.39 to 1.18** — two-thirds of the apparent skew is the definition
of the threshold. (Equivalently: +10.0% against −9.1% gives 107 vs 91.)

**THE LABEL IS NOT BEING CHANGED TO A LOG THRESHOLD.** +10% simple is the
TRADING target — a call pays on the simple move, not the log move — so the
label stays as the thing we are actually trying to capture. The arithmetic is
recorded so the skew is not later misread as a bias.

**AND IT DOES NOT BIAS THE TEST.** The benchmark is measured on the same 1,340
cases, so the 8.0% UP10 base rate already contains every bit of this skew. The
rule gets no free lift from it. Where it would bite is comparing up-side
performance against down-side, or reading 2024 precision as a forecast for a
different regime.

**THE REAL EXPOSURE IS QUARTERLY, NOT DIRECTIONAL:**

```
    2024Q1   334 cases   UP10  9.9%   DOWN10 8.4%
    2024Q2   322 cases   UP10  4.7%   DOWN10 4.0%
    2024Q3   338 cases   UP10  3.8%   DOWN10 2.4%
    2024Q4   346 cases   UP10 13.3%   DOWN10 8.1%
```

UP10 runs 3.8% to 13.3% inside one year — a 3.5x swing. If the fires
concentrate in Q4, a 2024 pass is a Q4 pass and nothing more. "Every year
positive" does not bind at this variance, so the pass line above now also
requires the result to survive **removing 2024Q4**, at >= 20% precision on the
fires that remain. Declared before the pull completed and before any case was
scored.

## AMENDED 2026-11-11 — DEDUP, and how clustering enters the test

The user: *"Are you sure yo dedup? One fire max per name and anchor-date
please"*. I was not. Three separate things were hiding under that question.

**1. (sym, anchor) WAS NOT UNIQUE — a real bug, now fixed.** The 2024 list held
1,396 rows for 1,331 distinct cases. A company can file item 2.02 more than once
around one release: CF filed three times into 2024-02-15 (21:52, 22:23, then
11:14 the next morning), CAG twice into 2024-04-04, and the same for CPB, IDXX,
ITT and SW. Those are an original plus amendments, not three events. Left in,
one case could contribute up to three rows to the denominator and three to the
numerator. `hist_cases.py` now dedupes on (sym, anchor), keeping the EARLIEST
acceptance — the first release is the catalyst; keeping the latest would date an
anchor off an amendment filed after the market had already reacted.

**ONE FIRE PER CASE IS NOW GUARANTEED** both by this dedup and by the fire set
being a set of case keys.

**2. SEVEN NAMES FILE ITEM 2.02 MORE THAN FIVE TIMES A YEAR** — CUBE x11,
FANG x10, RGLD x8, TEX x8, REGN x7, APG x6, TRMB x6. Item 2.02 covers monthly
sales updates and preliminary results, not only quarterly reports. They are
genuinely SCHEDULED events so they stay in, but they over-weight those names.
Flagged at build time. If the result turns on them it is not a result.

**3. ANCHOR-DATE CLUSTERING CANNOT BE FIXED BY DELETION.**

```
    1,331 cases on 179 dates   median 3 per date, MAX 43
    85% of cases sit on a date carrying 5 or more others
    the 107 UP10 sit on 61 dates, up to 15 on one date
```

Taking literally one case per date leaves **179 cases and about 14 UP10** — it
destroys the test rather than cleaning it. And it would be the wrong estimate
anyway: if the rule fires on 8 names on 2024-10-30, those are 8 trades that
would really be placed, so 8 is the correct numerator for PRECISION.

What clustering breaks is not the point estimate, it is the VARIANCE. So:

    THE p-VALUE MUST BE DATE-CLUSTERED, not binomial. Resampling unit is the
    anchor DATE (block bootstrap, 4,000 draws). A binomial p over-states
    significance here because 85% of cases share a date with five others.
    Every p quoted in this file above this line is binomial and therefore
    OPTIMISTIC - they are left as written rather than silently restated.

    AND A DATE-LEVEL VIEW IS REPORTED ALONGSIDE: of the distinct dates on which
    the rule fired at all, what share contained at least one UP10 hit, against
    the share of all 179 dates that contained at least one UP10. That is the
    "one fire per date" number the user asked for, reported as a SECONDARY
    statistic because of the sample cost shown above.

    A RESULT THAT PASSES ON THE BINOMIAL p BUT NOT THE CLUSTERED p IS
    AMBIGUOUS, NOT A PASS.

Scoring band after dedup: **1,331 cases, 360 names, 179 dates, $5-100B**,
UP10 8.0% / UP_SOME 17.9% / FLAT 49.2% / DN_SOME 19.1% / DOWN10 5.8%.

---

# RESULT — 2026-11-12 — **RETIRED**

Scored once, as frozen, on 2024. `hist_score.py`.

```
  scorable cases   1,201 of 1,328   (127 dropped: no chain, or fewer than 4 of
                                     the 6 pre-anchor sessions traded)
  UP10 base rate   8.2%        DOWN10 base rate 6.1%

  FIRES            248  (20.6% of cases)
  UP10 hits         13
  PRECISION        5.2%        LIFT 0.64x
  DOWN10 fires       9  (3.6% of fires, base 6.1%)

  95% CI on precision, date-clustered   [2.7%, 7.8%]
  clustered p                           0.987
  binomial p                            0.970
  PERMUTED NULL: median 8.1%, 95th pct 10.5%, max 14.1%
  Q4 EXCLUDED: 188 fires, 10 hits, 5.3%, lift 0.84x
```

**The declared RETIRES line was precision <= 15%. This is 5.2%.** The rule
fires on cases LESS likely to gap +10% than an unselected case, and its
precision sits BELOW the median of its own permuted null. Every variant in the
pre-declared robustness grid is under 1.0x lift.

Coverage was checked before scoring and is not the explanation: 91-97% of cases
in every outcome bucket had an active chain, flat across buckets.

## THE SCALE EXPLANATION WAS WRONG — corrected the same day

I first blamed a unit error: candle session dollars measured 2.13x tape session
dollars (median $20,495 against $9,619), so the floor looked mis-scaled. **That
2.13x was confounded** - it compared 2024 CANDLES against 2026 TAPE, two
different universes with different liquidity. The population difference was
being read as a measurement difference.

Measured properly, on IDENTICAL cases (`insample_candle.py`, 67 in-sample
scheduled cases scorable both ways), the ratio is **1.30x**, median $12,960
against $9,945. There is no meaningful unit error.

My pre-test fidelity check was still run at the wrong aggregation level - per
CONTRACT-DAY on contracts already in the tape, where the rule aggregates per
SESSION over the whole grid ([[feedback-validate-inputs-first]]). But that error
turned out not to matter, and claiming it explained the null was itself a guess
reported as a diagnosis.

## The floor sweep, and why its peak is not a finding

Sweeping the floor far past the frozen value does find a region that scores:

```
  floor        fires  fire%   UP  precision   lift
  $10,000        248  20.6%   13       5.2%  0.64x   <- FROZEN
  $25,000        216  18.0%   13       6.0%  0.74x
  $50,000        200  16.7%   15       7.5%  0.92x
  $100,000       165  13.7%   25      15.2%  1.86x
  $200,000       117   9.7%   25      21.4%  2.62x
  $400,000        65   5.4%   13      20.0%  2.45x
  $800,000        27   2.2%    4      14.8%  1.82x
```

Against a date-block-shuffled null the sweep's own ceiling is median 1.36x,
95th 2.27x, 99th 2.72x — so 2.62x gives **max-stat p = 0.019**. Clears the 95th
percentile, not the 99th, on a parameter chosen after seeing the data.

**AND IT INVERTS AGAINST THE IN-SAMPLE DATA.** Running the same high floors on
the 181 in-sample scheduled cases:

```
  tape floor   in-sample lift        2024 candle-equivalent lift
  $10,000           2.90x                   0.64x
  $25,000           3.31x                   0.74x
  $94,000           2.42x                   2.62x  (the 2024 peak)
  $200,000          1.31x                   2.45x
```

In-sample the signal lives at a LOW floor and decays as the floor rises. In 2024
it is anti-predictive at a low floor and best at a high one.

## THE INVERSION, RESOLVED — it is the SAMPLE, not the measurement

The user: *"And how do you 'explain' this $10,000 2.90x 0.64x"*. "Noise in
both" was a guess. The test that separates the two candidates holds the SAMPLE
fixed and changes only the MEASUREMENT: pull daily candles for the same 181
in-sample scheduled cases and score them both ways. `insample_candle.py`,
67 cases scorable both ways, UP10 base 17.9% on that subset:

```
                     fires   UP   precision   lift      p
    TAPE   $10,000      19    7      36.8%   2.06x   0.040
    CANDLE $10,000      12    5      41.7%   2.33x   0.048
    TAPE   $200,000      6    1      16.7%   0.93x   0.694
    CANDLE $200,000      6    1      16.7%   0.93x   0.694
```

**Candle dollars REPRODUCE the tape result on identical cases.** The measurement
is not the problem, so the 2024 null is not an artefact of switching resolution.
And the $200,000 region gives 0.93x in-sample on BOTH measurements, so the 2024
high-floor peak reproduces nowhere - it was the sweep noise its max-stat
p = 0.019 already implied. Nothing is frozen for 2023/2025.

What is left is the sample:

```
    in-sample   181 cases, 13 anchor dates, a two-week window of Oct 2026,
                drawn from GAP-SELECTED pools, effective n ~10-15 after
                sector clustering
    2024        1,201 cases, 174 dates, unselected draw from the earnings
                calendar
```

When a 13-cluster estimate disagrees with a 174-cluster estimate, the
174-cluster one wins. **The 2.90x was most likely a small-cluster artefact of a
pool built by looking for movers.**

## Scope of the kill

RETIRED: **one-sided call-dollar accumulation read from DAILY option candles**
— >= 2 of the 6 pre-anchor sessions carrying call dollars over a fixed floor in
a grid-relative near-money strike window with dOI > 0 and no put mirror, on
$5-100B US names at scheduled earnings, 2024, 1,201 cases. Swept $5,000 to
$800,000, 2 and 3 sessions, strike windows -1..+2 / +3 / +4.

NOT retired by this:
  - the TICK rule `FROZEN_accum.md`, which is formally untested out of sample -
    its per-ORDER floor is the clause this test could not carry across.
    BUT ITS IN-SAMPLE STRENGTH IS NOW KNOWN TO BE FRAGILE, not merely
    unconfirmed. Its 3.34x rests on the SAME 181 cases, the SAME 13 anchor
    dates and the SAME gap-selected draws, and the one time a near-identical
    construction met 174 independent dates it ran at 0.64x. Describing it as
    "untested, not refuted" is accurate about its status and misleading about
    its evidence.
  - the single-actor premise. This test could never see it — a third of the
    qualifying sessions here are crowds, as recorded in the 2026-11-11
    amendment above.
  - `FROZEN_wingrarity.md` and `FROZEN_adjacent.md`, which are unscored.

What this test DOES establish, stated narrowly: **a per-session dollar
threshold cannot SUBSTITUTE for the per-order clause as a standalone decision
signal.** The per-order floor was the whole of the tick rule (dropping it took
3.34x to 0.99x) and no per-session floor from $5,000 to $800,000 reproduces it.
Further testing of the accumulation idea needs order-level data, which means
forward collection.

**DAILY DATA IS NOT RETIRED. It is retired as the DECIDER.** The user,
2026-11-12: *"daily route can be used as an additional tool only"*. Correct, and
the first draft of this section overreached. Daily candles remain load-bearing
in four places, one of them inside the frozen tick rule itself:

  1. **dOI IS A DAILY QUANTITY.** `OI(d+1) - OI(d)` comes from daily candles.
     It is one of the tick rule's three clauses and the one that cannot be
     dropped (removing it ran at 1.21x). The tick rule has always depended on
     daily data; saying daily "cannot carry this rule" contradicted its own
     specification.
  2. **SCREENING, which is an operational necessity, not a convenience.** The
     tick stream fits roughly 266 names at once (26 symbols a name against a
     measured 6,936-symbol ceiling), and a session not subscribed is gone for
     good. Daily data covers every name for free. So daily is how we decide
     where to POINT the tick collector - a funnel feeding a decider, which is a
     different job from being the decider. A screen is allowed a low precision
     that a signal is not.
  3. **THE GRID AND THE CONTEXT.** Median strike spacing, chain liquidity, the
     baseline activity a case is unusual against, and the prior close that
     centres the strike window are all daily.
  4. **THE LABELS.** Anchor gaps come from daily stock closes.

And one direction not yet tried: daily as a **DISQUALIFIER** rather than a
selector. Exclusion needs far less precision than selection - the put-mirror
clause is already an exclusion and it is the one term here that never inverted
between the two datasets. Untested, recorded as a direction, not a claim.
