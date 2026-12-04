# FROZEN SPEC — TWO-SIDED FIRE WITH A CONFLICT VETO — 2026-11-13

Written before its data exists. The forward dxFeed corpus holds 4 sessions and
NO anchors; the 19 collected names reach their events the week of 2026-11-19.
Nothing below may be changed by whoever scores it.

## Where it came from

**The user, 2026-11-13: "It is promising even if small edge DOWN, small EDGE
up, and no trade if both."** Stated twice this project - also, 2026-11-08: "If
multiple spoors point in both directions we should not fire."

## WHY A CONFLICT VETO SHOULD WORK, independent of any measurement

The two contaminated quadrants generate flow from STOCK POSITIONS, not views
([[wing-asymmetry]], the user's own framing):

      PUTS   dominated by protective BUYING   - stockholders hedging
      CALLS  dominated by covered SELLING     - the same holders overwriting

**A stockholder managing a position produces signals on BOTH sides. Someone
with a view produces ONE.** So "both arms fired" is a proxy for overlay flow,
and vetoing it removes precisely the population that has no directional view.
That argument stands whatever the numbers do.

## THE RULE

    universe   scheduled earnings cases, vol20 in [250, 25000]
               (collection now matches: roll_watch.py 2026-11-13)
    order      OUTRIGHT, which is TWO independent tests, not one:
                 (a) leg_type == SINGLE from the OPRA condition code, AND
                 (b) n_contracts_at_instant == 1 - no other contract in the
                     same underlying printed at that instant
               aggressor == BUY, STATED by dxFeed, never inferred
               strictly pre-anchor
               bought premium >= $5,000

    UP ARM     >= 1 such order on a CALL
    VETO       INOPERATIVE until a DOWN FIRE IS DEFINED.
               The rule is the user's: "if a spoor RESOLVES in 2 directions
               simultaneously it is not fired." It needs a DOWN fire to
               operate against, and there is none yet.
               A BOUGHT PUT IS NOT A DOWN FIRE. An earlier draft of this spec
               used one, which was wrong: puts are dominated by protective
               BUYING ([[wing-asymmetry]]) and measured 1.13x up against
               1.33x down on the scheduled pool - symmetric, i.e. a hedge.
               A hedge is not a bearish view and must not disqualify a case.
               Measured cost of the wrong version: it vetoed RHI (+21.8%) on a
               $230 put and BTSG (+11.0%) on a $350 put, and changed precision
               by 0.1 pt (14.7% -> 14.6%), i.e. it did nothing except lose
               cases.

    FIRE LONG  UP arm fires                      -> predict gap >= +10%
    FIRE SHORT not defined. See FROZEN_downcall.md, which is untested.

## In-sample reference, 274 cases / 13 dates — NOT evidence

      cell              cases  P(UP10)  lift   P(DN10)  lift
      UP only              29   34.5%  2.30x     0.0%  0.00x
      DOWN only            19   15.8%  1.06x    10.5%  1.52x
      BOTH (vetoed)        42   23.8%  1.59x     9.5%  1.37x
      NEITHER             184    9.8%  0.65x     7.1%  1.02x
      base                      15.0%           6.9%

      all call fires       71   28.2%  1.88x   |  conflict removed: 29 at 34.5%

The veto raises call-arm precision 28.2% -> 34.5% and takes DOWN10 to 0 of 29,
which for a long call is the left tail rather than the mean. NEITHER sits at
0.65x UP, so in this cut the arms are not merely tracking busyness.

### The 29 UP-only fires, by outcome - the shape is the interesting part

      outcome    fires   share    base    lift
      UP10          10   34.5%   15.0%   2.30x
      UP_SOME        7   24.1%   14.2%   1.70x
      FLAT          11   37.9%   53.6%   0.71x
      DN_SOME        1    3.4%   10.2%   0.34x
      DOWN10         0    0.0%    6.9%   0.00x

      ANY up >=+3%   17/29 = 58.6%  (base 29.2%)
      ANY down <=-3%  1/29 =  3.4%  (base 17.2%)
      call payoff: mean 2.10x, median 1.81x, win 82% of 28 priced

**MONOTONE across the whole outcome space** - 2.30x, 1.70x, 0.71x, 0.34x,
0.00x. A magnitude detector lifts BOTH tails; this lifts both up buckets and
suppresses flat AND both down buckets. The shape is directional, not U-shaped.
Only GTX (-8.1%, 0.20x) went meaningfully against it.

### SENSITIVITY, and it is fragile. Read this before believing the p-value.

      all 29 fires                      10/29 = 34.5%  2.30x  p=0.0073
      minus AXGN + KNSA (SEAL BREACH)    8/27 = 29.6%  1.98x  p=0.0393
      minus BRZE as well                 7/26 = 26.9%  1.80x  p=0.0825

**AXGN and KNSA are sealed=1, draw SCHED_TEST156, and are recorded as a seal
breach ([[seal-breach-test328]]) - their outcomes had been quoted. They do not
count.** BRZE is not sealed but its 11.55x was examined in detail during the
full-tape scan, so it is as in-sample as a case gets. THREE of twenty-nine
fires carry this from p=0.007 to p=0.08.

**THIS CORPUS WAS MINED ALL DAY ON 2026-11-13. The table above is a DESIGN
REFERENCE, not support.** What survives the removals is the SHAPE, not the
significance: dropping three UP10 cases adds no down cases, so the monotone
gradient and the 0 DOWN10 / 1 DN_SOME of 26 hold. For a long call that tail
property matters more than the mean, and it is the least dependent on which
cases you trust.

## PASS / FAIL — scored ONCE, on anchors from 2026-11-19 onward

### UP ARM, the primary

    1  precision beats that sample's own UP10 base rate, date-clustered 95% CI
       on the difference excluding 0
    2  >= 8 fires ([[dilution-arithmetic]]: fewer is untestable at any
       precision)
    3  the VETO must EARN its place: UP-only precision must exceed
       all-call-fires precision. If the veto does not improve it, the veto
       is retired and the unvetoed arm is the rule.

### DOWN ARM, and the honest statement about it

**UNTESTED, NOT DISCONFIRMED.** The October pool holds 41 UP10 against 19
DOWN10 - 68.3% UP among big movers, against true base rates that are SYMMETRIC
at ~11.3%/11.0%. On that pool a DOWN signature needs **14 of 28 fired big
movers (50%)** before it registers at p<0.05. Every DOWN reading taken today
sat at 6 of 28 and was an absence of POWER, which was reported twice as if it
were a finding. It was not.

    pass line: same as the UP arm, and it needs >= 8 DOWN fires. At an ~11%
    base that is ~70-90 collected cases before the arm is even scorable.

**The user's own DOWN hypothesis - naked one-legged CALL WRITING as the DOWN
signature - is explicitly NOT in this spec.** It needs `aggressor == SELL`,
and it is untested: on the October pool opening written calls read 0.90x on
DOWN10, but that measurement cannot distinguish 0.90x from a real signal. It
belongs in its own spec once DOWN10 cases with a stated aggressor exist.

## Relationship to FROZEN_thinband.md

Deliberately SEPARATE, not an amendment. thinband is `thin name + single-leg
bought call`; this is `single-leg bought call + no opposing put`. Folding the
veto into thinband would make them impossible to score apart, and thinband's
value is that it is already frozen and unscored. If BOTH survive, the
intersection becomes a third spec with its own pass line - never claimed from
the two individually ([[feedback-bootstrap-before-comparing]]).

## What makes this spec different from the other twenty

Twenty frozen specs exist in this directory. FIVE have ever been scored on
fresh data and ALL FIVE failed. Fifteen are blocked on data nobody collected.
**This is the first written BEFORE its data exists, against a collection
pipeline built the same day to feed it** - dxFeed TimeAndSale with
aggressor_side and condition codes at 100%, daily OI, 1-minute underlying
bars, and a universe band of vol20 250-25,000 chosen to keep dilution low.
That does not make it more likely to be true. It makes the test clean.

---

## AMENDMENT 1 — 2026-11-13, before any data exists. THE $5,000 FLOOR IS WRONG.

**The user: "5K is a LOT for one order."** Correct, and measured:

      single-leg pre-event CALL orders       median   p75     p95   >=$5k
      THIN names (vol20 < 2,000)               $426  $1,200  $5,700   5.8%
      mid / thick names                        $855  $2,280 $12,901  13.5%

**$5,000 sits at the 95th percentile of thin-name call orders.** It keeps 5.8%
of them and discards the population that produced the in-sample result:

      HRI   4.52x, the best thin-band case    median order $450  (min $150)
      CNXC  2.86x                             median order $300
      BTSG  2.14x                             median order $330
      RHI   3.02x                             median order $225
      CSWC  0.43x                             median order  $40

A floor set where only blocks survive cannot find a RETAIL spoor, which is the
stated target ("not too small but not instituitanl large either", "We are
looking for retail spoors").

### THE FLOOR IS NOW A PRE-REGISTERED SWEEP, NOT A VALUE

    floors tested   $500, $1,000, $2,500, $5,000
    PRIMARY         $500  - the user, 2026-11-13: "below 5000 is ok, below 500
                    you can ignore in testing." Below $500 the orders are $1
                    to a few hundred dollars of premium - not positions. $250
                    was my guess and is superseded. Chosen for MOST DATA and LEAST
                    SELECTION, not for the best p, the same reasoning that set
                    FROZEN_wingrarity's $2,500.
    correction      max-statistic across the five floors, date-clustered label
                    shuffles, because five values is a search
                    ([[feedback-sweet-spot-is-guaranteed]])
    monotonicity    report precision at all five. A real size effect should be
                    smooth; a spike at one floor is a sweet spot.

### Collection changed to match, and it had a DEADLINE

`SEALED_quote_worklist.csv` was rebuilt with **NO premium floor in thin names**.
The old $5k floor would have left 2,431 of 2,698 thin-name orders without a
resolved aggressor - and their contracts expire 2026-11-20, after which IB
cannot resolve them at all. The floor was a DETECTION parameter applied at
COLLECTION time, which is the error the user named earlier the same day:
*"Cross out when detecting, not when collecting of course."*

      THIN names, ALL premiums   2,698 orders   complete after 1.8 h
      mid >=$5k                  8,424          by  7.4 h
      mid <$5k                  46,726          by 38.6 h
      THICK                     13,200          by 47.4 h

Nothing is dropped; thickness and small size are DEFERRED, not excluded.

---

## AMENDMENT — 2026-11-13. SPREADS AND COMBOS: MATCH **AND** CODE, NOT EITHER.

**The user: "Also, match to remove spreads, and combos from equation."**

The OPRA code and same-instant matching catch DIFFERENT contamination, so the
rule now requires BOTH:

  * **the CODE catches STOCK-TIED packages.** Codes `o` and `p` are
    options+stock tied hedges, delta-neutral by construction - they look like
    enormous conviction and express no directional view. An option-only
    co-occurrence test scored them 0% matched, because their other leg is not
    an option. Only the exchange flag sees them.
  * **MATCHING catches spread legs hiding in the BLANK bucket**, where the
    code says nothing. A blank is "not known to be multi-leg", never "known to
    be outright" ([[opra-condition-codes-give-leg-type]]).

Measured: same-instant cross-contract co-occurrence runs 3% on documented
single-leg `a`, 64% on `f`, 75% on `g` - and **15% on blanks against 3% for
known-single**, so the blanks carry roughly 12 points of residual spread legs.
On the thin slice, matching removes **4.4% of code-SINGLE orders (189 of
4,262) and 5.7% of the blank subset**; on the forward tape, 2.7%.

`tns_clean.py` now writes `n_contracts_at_instant` and a derived `outright`
flag. **Clauses must use `outright`, never `leg_type` alone** - the latter is
one test of two.

---

## AMENDMENT 2 — 2026-11-13. A SECONDARY UP THRESHOLD AT +5%.

The DOWN spec moved its detection threshold to -5% ([[five-percent-threshold]]).
The UP arm KEEPS +10% as its primary, because the in-sample reference table
above was computed at +10% and changing it would break comparability with the
only numbers this spec has.

    PRIMARY     gap >= +10%   unchanged
    SECONDARY   gap >= +5%    reported alongside, 477 of 3,264 thin cases
                              (14.6%) against 201 (6.2%) at +10%

The secondary exists so the UP and DOWN arms can be compared at the SAME
threshold - otherwise a difference between them could just be the thresholds.
It is NOT a second chance at the pass line: the primary is +10% and a
secondary-only pass is reported as "detected at 5%, not at 10%".

---

## AMENDMENT 3 — 2026-11-13 18:05. THE IN-SAMPLE REFERENCE TABLE IS VOID.

Everything in the "In-sample reference" and "29 UP-only fires" sections above
was computed when `quotes_large.csv` held **8,484 rows**. The sealed backfill
has since taken it to 12,342 and the result decayed:

      the conflict-veto arm     fires   P(UP10)    lift   exact p
      as reported                  29     34.5%   2.30x     0.007
      at 12,342 quotes             58     20.7%   1.38x     0.150

**THE CAUSE IS THE WORKLIST ORDER.** `SEALED_quote_worklist.csv` sorts
PREMIUM-DESCENDING, so the first aggressors resolved were the LARGEST orders.
The 34.5% was therefore a large-order subset, and adding the smaller orders
pulled it toward the base rate. Coverage is still climbing, so these numbers
will move again.

**What this voids:** the 2.30x, the 34.5% precision, the p=0.007, the monotone
gradient across outcome buckets, and the 29-case listing. None of it may be
cited. The design arguments - the veto's mechanism, the floor sweep, the
outright double test, the -5%/+10% split - stand on reasoning and are
unaffected.

**What it demonstrates, which is worth more than the voided result:**
[[dilution-arithmetic]] predicted exactly this. A filter measured on a
size-selected subset shows a lift; add the rest of the population and it
converges to base. It happened to my own result inside four hours, and it is
the same mechanism that produced twenty earlier frozen specs.

**THE RULE THIS ADDS: never report a precision figure while its input
coverage is still growing.** Check the coverage of every field the filter
touches BEFORE computing anything, and state it beside the number. On current
coverage all four quadrants read 1.07x-1.56x with every p above 0.45 - i.e.
nothing, which is what the earlier null results already said.

---

## AMENDMENT 4 — 2026-11-13. dOI TIMING: TRADEABILITY, NOT HINDSIGHT.

**The user: "I hope you were not using hindsight when produced results."** I
audited it and first called it hindsight. **The user corrected that: "dOI look
ahead is fine as long as you FIRE after." Right, and the correction matters.**

`dOI = OI(d+1) - OI(d)` measures session **d's** build. OI lags one session, so
OI(d+1) is published pre-open on d+1 and reports d's CLEARING. **It contains no
outcome.** There is no hindsight in the number.

What IS at stake is WHEN you can act. If d+1 is the anchor, the OI prints on
the anchor morning - and whether the news has already landed depends on the
8-K acceptance time. Measured on 189 cases with an acceptance stamp: only
**5% land after 16:00 ET**; 95% arrive during or before the session, so the OI
print precedes the news.

So the two readings are both legitimate and answer different questions:

    DETECTION  dOI may reach the anchor.  Does the signature EXIST?
    TRADEABLE  dOI strictly pre-anchor.   Could you have ACTED on it?

**TRADEABLE is the spec's default**, because a spec exists to be traded. 139 of
452 orders and 39 of 60 cases fall outside it. Orders whose dOI window reaches
the anchor are DROPPED from the tradeable arm, never counted as non-fires, and
reported separately as the detection arm.

    REQUIRED: the session supplying OI(d+1) must be STRICTLY BEFORE the anchor.
              Orders whose dOI window crosses the anchor are DROPPED, never
              counted as non-fires.

Effect of the stricter window - it costs almost nothing:

                                        fires  P(UP10)   lift  P(DN10)      p
      DETECTION (dOI may reach anchor)     23    43.5%  2.91x    0.0%   0.001
      TRADEABLE (dOI strictly pre-anchor)  19    42.1%  2.81x    0.0%   0.004
      TRADEABLE + thin                     10    40.0%  2.67x    0.0%   0.050

The thin cell is IDENTICAL because those cases all had pre-anchor dOI already.

## WHAT THE CLAUSE LADDER SHOWS, which is the part worth keeping

      clause added                     fires  P(UP10)   lift  P(DN10)   lift
      BOUGHT call only                   143    17.5%  1.17x    9.8%  1.41x
      + one-legged (OPRA code)           140    17.9%  1.19x    9.3%  1.34x
      + alone at instant                 135    18.5%  1.24x    8.9%  1.28x
      + lifted the offer (lean>=0.9)     135    18.5%  1.24x    8.9%  1.28x
      + OPENING dOI>0                     65    30.8%  2.06x    6.2%  0.89x
      + NOT CLOSED (net long)             60    31.7%  2.12x    5.0%  0.72x
      + THIN                              17    29.4%  1.97x    0.0%  0.00x

**`OPENING` is the clause that does the work** - 1.24x to 2.06x, and the step
where DOWN10 crosses below base. A bought call that creates no open interest is
not a position, and including those was diluting the arm by more than half.

**DOWN10 declines MONOTONICALLY as clauses tighten:** 1.41, 1.34, 1.28, 1.28,
0.89, 0.72, 0.00. Noise does not order itself. Each clause removes
wrong-direction cases, which is what a real filter does and a sweet spot does
not.

**LEAN IS REDUNDANT WITH THE AGGRESSOR.** 135 fires before and after, on both
the long and short side: `aggressor == BUY` already means the offer was lifted.
It is one measurement, not two, and the spec must not imply otherwise.

**COVERAGE: 6.5% of pre-event orders had a resolved quote when this was
computed.** It will move. Per AMENDMENT 3, no precision figure here may be
cited as settled while the backfill runs.

## AMENDMENT 5 — 2026-11-13. SCORING THE TWO ARMS: A CONFUSION MATRIX, NOT TWO PRECISIONS.

**The user: "I understand DOWN10s are bad :) When we develop DOWN side would be
terrible to mess DOWN vs UP and vice versa."** Right, and the requirement is
recorded now, BEFORE the DOWN arm exists, so it cannot be arranged afterwards.

## FIRST, THE COST ARITHMETIC - CORRECTED 2026-11-13 BY THE USER

An earlier draft of this amendment claimed a direction error and a flat case
cost the same, both -100%. **That was WRONG and the user caught it: "Not true.
If expiration is remote, FLAT may still cost 30-50%."** The -100% figures came
from marking the exit at INTRINSIC, which forces a flat case to zero. With
16-22 days to run the call still carries real time value.

Repriced on REAL OPTION CLOSES from `sealed_oi.csv`, entry at the d+1 close and
exit at the post-event close:

      FTAI  +17.1%   8.11 -> 25.20   +211%
      VRT   +16.5%  21.50 -> 51.00   +137%
      FLEX  +11.6%   6.05 -> 15.50   +156%   (intrinsic was only 13.05)
      ALGN   +0.0%   7.70 ->  3.43    -55%   <- FLAT keeps HALF its value
      FIX    -9.0%  68.50 ->  6.05    -91%   <- a DOWN move takes nearly all

**So the asymmetry IS real: a flat case costs ~55%, a direction error ~91%.**
A cross-fire is about 36 points of stake worse than firing on a dud, which is
what makes it the error worth designing against.

Consequences for the whole theme: the trade is BETTER than the intrinsic
version showed (+72% not +56% on the 5 in-sample fires, breakeven hit rate 30%
not 38%), and **every payoff figure in this theme computed on intrinsic
understates both the winners and the losers.** Use real option closes.

It becomes more expensive still in two places that arrive WITH the DOWN arm:

  1. **If a DOWN fire is expressed in puts or short stock**, a cross-fire on
     each arm loses on BOTH legs of the same event. That is the first time
     direction confusion costs double rather than once.
  2. **The two arms' precision estimates stop being independent.** Built on one
     corpus, there is a strong pull to tune the DOWN arm so it avoids FTAI, VRT
     and FLEX, and the UP arm so it avoids the DOWN10 cases it already dodges.
     That is fitting, and it would make both arms look better than either is.

## THE RULE: ONE 3x3 TABLE, NEVER TWO PRECISION FIGURES

When the DOWN arm exists, both arms are scored on the SAME cases in a single
table. Two separate precision numbers hide every cell that matters.

                        | UP10      | FLAT      | DOWN10
      -----------------+-----------+-----------+-----------
      UP fire only     | correct   | cost      | CROSS-FIRE
      DOWN fire only   | CROSS-FIRE| cost      | correct
      BOTH fire        | vetoed -> abstain, counted as NO FIRE, reported
      NEITHER          | missed    | correct   | missed

    CROSS-FIRE RATE is the primary joint statistic:
        (UP fires on DOWN10 + DOWN fires on UP10) / all fires
    MISSES are reported but carry NO cost - a missed event is a trade not
    taken, which is why recall is secondary throughout this theme.

**Current state of the number to protect: the UP arm has 0 cross-fires on 6
DOWN10 cases in the 38-case risk set**, and at ~91% loss per cross-fire against
~168% per winner, ONE cross-fire cancels roughly half a winner (`FROZEN_dormant_long.md` section 6 and
AMENDMENT 2). That zero is what makes the +56% trade arithmetic work, and it is
the first thing to re-check on every forward scoring.

## TWO BINDING CONSTRAINTS ON HOW THE DOWN ARM MAY BE BUILT

1. **The DOWN arm must be specified and frozen WITHOUT reference to which
    cases the UP arm fires on.** No looking at the UP fire list while choosing
    DOWN clauses. If a DOWN clause is chosen because it misses FTAI/VRT/FLEX,
    the joint result is in-sample and worthless.

2. **Both arms are scored on the SAME forward sample, once.** Scoring the UP
    arm now and the DOWN arm later on a different window makes the cross-fire
    rate uninterpretable, because a cross-fire is defined on a shared case.

## WHAT THIS MAKES THE VETO

The veto in THE RULE above stays INOPERATIVE until a DOWN fire is defined -
unchanged. What this amendment adds is that when it becomes operative, a vetoed
case is reported as its own row (BOTH fire -> abstain), never silently folded
into "no fire". The veto's whole claim is that it removes overlay flow from
stockholders managing a position; that claim is only testable if the vetoed
cases' outcomes are shown.

## AMENDMENT 6 — 2026-11-14. THE STOCK LEG. NOT BUILT; DATA COLLECTION STARTED.

**The user: "this is exactly what I think ... We are not there yet. But collect
the data."** So this records the mechanism and the collection, and explicitly
does NOT define a DOWN fire yet.

## THE OBSERVABLE: ONE FIELD DISAMBIGUATES FOUR CASES

The informed trader only ever BUYS the option. It is the DEALER'S hedge that
leaks which side the customer took, because the dealer must neutralise delta
with stock and can only neutralise vega and gamma with another option:

      CALL purchase + stock BUYING   -> dealer short a call -> a real informed BULL
      CALL purchase + stock SELLING  -> dealer hedging a sold PUT -> actor was a BEAR
      PUT  purchase + stock SELLING  -> dealer short a put  -> a real informed BEAR
      PUT  purchase + stock BUYING   -> dealer hedging a sold CALL -> actor was a BULL

See [[dealer-hedge-is-the-false-positive]] for the full delta/vega/gamma
arithmetic of both hedges (reversal and conversion).

**This is what the DOWN arm has been missing.** A bought put is not bearish on
its own - measured symmetric at 1.13x up against 1.33x down, i.e. a hedge
([[wing-asymmetry]]) - and that is why the veto in THE RULE above has stayed
INOPERATIVE. The stock leg is the first observable that separates a real bearish
position from a dealer laying off a call. It also sharpens the UP arm against its
worst false positives (NOW -26.9% with 100 trader-initiated long calls).

## WHY PRICE WILL NOT DO IT, measured and closed

[[hedge-footprint-not-in-price]]: pulled 1-minute bars for the five October fires
and measured the stock move around all 12 qualifying call orders.

      band      n    +15min    +30min
      UP10      6    -0.15%    +0.01%
      FLAT      2    -0.02%    +0.02%
      DN_SOME   4    -0.04%    -0.15%

Flat. And it is a REAL null, not an underpowered one: the hedge is 840 shares
(FTAI, 21 lots) to 12,000 (FLEX, 299 lots) against names trading millions a day,
so expected impact is 2-5bp inside 50bp of scatter - **10-20x below the noise
floor.** More cases cannot surface it.

## SO WE OBSERVE THE HEDGE INSTEAD OF INFERRING IT

dxFeed reports `aggressor_side` on EQUITIES exactly as on options. 840 shares is
plainly visible in signed flow and invisible in price.

**COLLECTION STARTED 2026-11-14** in `collect_tns.py`: the watchlist
underlyings are subscribed to TimeAndSale alongside the option symbols, ~17-20
extra symbols against a 6,000 budget.

**THE PRINTS ARE NOT STORED.** Equity TnS runs ~60x the option print rate -
roughly a million rows a day across 20 names, which would fill the disk and
crowd the option stream in the same listener. Prints are aggregated on the fly
into one row per (symbol, minute) in `tns_equity_flow.csv`:

      sym, minute_utc, buy_vol, sell_vol, undef_vol, buy_n, sell_n, undef_n, last_px

~7,800 rows a day. Smoke-tested 2026-11-14: subscribes cleanly, 17 equity
symbols beside 1,299 option symbols, header written. First real data Monday
2026-11-16.

## WHAT MUST BE SETTLED BEFORE THIS BECOMES A CLAUSE

1. **THE THRESHOLDS ARE NOT DECLARED YET AND MUST BE, FROM THE MECHANICS.** How
    many minutes around the print, and how large a flow imbalance counts. The
    moment those are chosen after seeing outcomes they are fitted. The reach
    band in FROZEN_dormant_long is the precedent for doing this properly.
2. **THE HEDGE IS NOT INSTANTANEOUS OR ISOLATED.** Dealers net across a whole
    book and hedge on their own schedule, so any single minute is a blend of
    many customers. Expect this to be far noisier than the mechanics imply.
3. **IT CANNOT BE TESTED RETROSPECTIVELY.** The October corpus has no equity
    flow and that data is gone. The DOWN arm's first test is on cases collected
    from 2026-11-16 onward, which puts it BEHIND the UP arm's ~Feb 2027
    milestone, not alongside it.
4. **THE VETO STAYS INOPERATIVE** until a DOWN fire is defined. This amendment
    does not define one.

### AMENDMENT 6a — 2026-11-14. THE CLASSIFIER IS WRITTEN. THRESHOLDS DECLARED.

`stock_sign.py`. Written and self-tested BEFORE any equity flow exists, which is
the whole point: every number below is an argument, not a fit.

**IT IS A CLASSIFIER, NOT A FILTER - and that is the upgrade.** On the six
October fires, 5 of 6 preceded a >=3% move and only the SIGN was wrong on two
(STT -4.1%, FIX -9.0%). The user, 2026-11-14: *"we may fire DOWN case in the UP
pursuit because we have not developed a DOWN criteria yet."* Exactly. Those two
are not noise - on the dealer-hedge reading they are informed PUT buying seen
through the dealer's offsetting call purchase.

      as a filter       6 fires -> 4, with 3 of 4 correct
      as a classifier   6 fires -> 3 BULL + 2 BEAR + 1 abstain
                        potentially 5 of 6 monetisable instead of 3 of 6

On these six that is the difference between +47% per fire and roughly double it.
**NOT a magnitude retreat:** event detection reads 2.17x (5 of 6 against a 38.5%
base, p=0.0236) and is explicitly NOT claimed - magnitude is priced, and the
only structure that monetises it is a straddle while selling pre-earnings vol
pays +5.25%/case ([[snare-short-vol]]). The claim is DIRECTION on each fire.

## THE THRESHOLDS, from mechanics, with alternates REGISTERED

    WINDOW    the print's own minute +/- 1 (3 minutes).
              A dealer hedges delta immediately - it is the leg they cannot
              defer. Wider windows admit unrelated flow for no gain.
              REGISTERED ALTERNATES: 1 minute, and +/-5 (11 minutes).

    STATISTIC robust z of net signed imbalance against the NAME'S OWN per-minute
              distribution:
                  imb = buy_vol - sell_vol
                  z   = (sum imb over window - n*median_imb) / (n*IQR_imb)
              Raw imbalance is not comparable across names - 840 shares is 24%
              of a minute on FLEX and 1.7% on a mega-cap. Median and IQR, not
              mean and sd, because per-minute equity imbalance has fat tails.

    FIRE      |z| >= 1.0, direction from sign(z). One interquartile width of the
              name's own variation: the weakest threshold that is not noise,
              chosen to favour RECALL because an abstention costs a case while a
              wrong sign costs a stake.
              REGISTERED ALTERNATES: 0.5 and 2.0.

    ABSTAIN   fewer than 2 of 3 minutes carry flow, or >40% of window volume has
              an UNDEFINED aggressor, or no per-name scale (<30 minutes on file).

## SELF-TEST, 5 planted cases, all pass

      side C  net +9000 -> BULL      call + stock bought
      side C  net -9000 -> BEAR      call + stock sold
      side P  net -9000 -> BEAR      put  + stock sold
      side P  net +9000 -> BULL      put  + stock bought
      side C  net  +100 -> ABSTAIN   below threshold

If those fail the logic is wrong whatever the data says
([[feedback-ceiling-test-first]]: plant a perfect predictor or report nothing).

## STATE

UNSCORED. `DX_eqflow_permin_fwd.csv` holds 0 rows; collection starts 2026-11-16.
The October corpus has no equity flow and that data is gone, so this cannot be
tested retrospectively. **It still does not define a DOWN fire** - it classifies
the SIDE of an order that has already passed the other clauses. A DOWN fire
needs the put-side clause set too, which is not written.
