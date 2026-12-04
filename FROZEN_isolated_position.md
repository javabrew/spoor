# FROZEN SPEC — ISOLATED POSITION DETECTOR (H21 + H25) — 2026-11-12

Frozen BEFORE the 2023+2025 corpus is scored. Written from `isolate2.py`, which
produced the in-sample result below on the 218-case October playground.

Scored ONCE. Any threshold change after scoring makes the result in-sample.

---

## 1. THE CLAUSES

All read DAILY candle fields only. No tick data, no condition codes, no lean —
none of those exist historically ([[daily-option-candles-reach-back]]).

    UNHELD      open_interest <= 40 on each of MIN_PRIOR consecutive prior
                sessions. "Nobody held it", a statement about POSITION, not
                about attention. Supersedes v1's volume clause, which was
                vacuous without prior sessions and measured tape coverage.

    MIN_PRIOR   5 consecutive prior sessions, so a one-session dip cannot
                qualify.

    BUILD       dOI = OI(d+1) - OI(d) >= 50. OI lags one session, so OI(d+1)
                reports session d's trading ([[oi-lag-and-missing-data]]).

    STUCK       OI(d+2) >= 0.80 * OI(d+1). d+1 says it opened; d+2 says it
                stuck rather than being a day trade.

    MAXCONV     dOI <= 1.00 * volume(d). ARITHMETIC, not tuned: open interest
                cannot rise by more than that session's volume. 4 of 23 v1
                fires were impossible without it (DTM 148x, DLR 117x,
                VSAT C60 96x).

    OFFSET      H25 — no PUT in the same chain closing by >= 50% of the build
                on the same session. See the restatement in section 3.

    WINDOW      d must fall in the 10 sessions strictly before the anchor.

    SIDE        calls only.

## 2. ONE TIGHTENING, DECLARED HERE AND NOT OPTIONAL

**d+2 must be strictly BEFORE the anchor.** Because OI lags, OI(d+2) reports
session d+1's trading; if d+1 is the anchor then the STUCK clause is reading
the event session itself. That is look-ahead and the fire is untradeable.

Measured on the in-sample fires: **4 of 19 were non-deployable** (AMRX, WST,
PNR's second fire, CBRE 10-15). Removing them does not weaken the result — it
strengthens it, which is why this tightening is safe to impose:

      subset            fires  cases   UP10  DOWN10   P(big|fired)   lift
      all                  19     17      7       2        52.9%     2.31x
      deployable only      15     14      7       2        64.3%     2.81x

## 3. TWO RESTATEMENTS FORCED BY THE DATA, DECLARED BEFORE SCORING

**H25 moves from the playground tape to candle OI.** `isolate2.py` read the put
side from `playground_orders.csv`, which does not exist for 2023/2025. The new
corpus pulled BOTH sides, so the clause is computed directly: for each put
contract in the same expiry, dOI_put = OI(d+1) - OI(d); the clause fails if any
put has dOI_put <= -0.50 * dOI_call on the same session d. This is a FAITHFUL
and slightly stronger restatement — the playground version saw only puts our
capture happened to touch, and was flagged "weaker" in its own output.

**Missing OI breaks nothing.** `open_interest <= 0` means MISSING, not zero
([[oi-zeros-are-missing]], 22% of rows). `isolate2.py` DROPS missing sessions
and treats the survivors as consecutive, so a 5-session dormancy window can
span calendar gaps. That is the version that produced the in-sample numbers, so
it is the version frozen here. **It is a known weakness and may NOT be
"corrected" after scoring** — a strict calendar-consecutive variant is a
DIFFERENT rule and is not part of this freeze.

## 4. EXCLUSIONS, counted and reported separately — never scored as non-fires

  * contracts with fewer than MIN_PRIOR + 3 sessions of present OI — the
    dormancy clause cannot be expressed, so the case is UNSCORABLE, not clean
    ([[resolution-must-express-the-clause]])
  * cases whose pulled window is shorter than 13 sessions (p10 of the corpus
    is 7) — same reason
  * cases in `hist_empty_multi.txt` — no option data at any split scale
  * anchor-day rows dropped FIRST, before any other filter
    ([[feedback-drop-anchor-day-rows]])

## 5. THE CORPUS

`sched_daily_12sess_2023-2025.csv`, built from `hist_cases_2023_2025.json`:
1,102 cases, 148 names, **251 independent anchor dates**, $1-100B with
vol20 >= 2000. Outcome mix:

      UP10 65 (5.9%)   UP_SOME 171   FLAT 573   DN_SOME 200   DOWN10 93 (8.4%)
      big movers 158 of 1,102 = 14.3%, of which 41.1% are UP

**Note the polarity.** The playground was 72% UP among big movers because its
UP10 arm was over-collected. This corpus is 41% UP. A detector that merely
multiplies the direction mix it is handed will show a DOWN-tilted lift here.
That is the point of scoring on it.

## 6. PASS LINES

### PRIMARY — DIRECTION, conditional on a big move

    statistic   P(UP10 | fired AND |gap| >= 10%) - P(UP10 | |gap| >= 10%)
    base        41.1%  (65 of 158)
    CI          95%, bootstrap CLUSTERED ON ANCHOR DATE
                ([[count-independent-dates]], [[sector-clusters-one-name]])

    CONFIRMS    the interval excludes 0 in either direction. A negative result
                confirms a DOWN-directional detector and is equally valuable.
    RETIRES     the interval spans 0.

Conditioning on a big move is required because the unconditional UP10 lift
cannot distinguish direction from magnitude. In sample it read 2.49x on UP10
while DOWN10 read 1.83x, and conditional on a big move the UP share was 77.8%
against a 72.0% pool base — **+5.8 pt on n=9, P(>=7 of 9 | no signal) = 0.517.**
A coin flip. The 2.49x was the pool's own direction mix.

### SECONDARY — MAGNITUDE

    statistic   P(|gap| >= 10% | fired) / 14.3%
    in sample   2.81x deployable
    CONFIRMS    CI excludes 1.00
    RETIRES     CI spans 1.00

**A magnitude pass with a direction fail is NOT a tradeable result.** It
re-establishes what is already recorded ([[detector-is-iv-plus-clip]],
[[option-dollars-are-magnitude-not-direction]]) and would need a long straddle,
which earnings vol is priced against ([[snare-short-vol]] measures the opposite
trade paying +5.25%/case).

## 7. POWER, STATED BEFORE THE FACT

In-sample fire rate 17 of 218 cases = 7.8%. On ~1,011 scorable cases expect
**~70-80 fires**; if the 2.3-2.8x magnitude lift holds, **~23-26 of them big
movers**. At n=25 the standard error on a proportion is ~0.10, so the PRIMARY
test can only clear 41.1% at roughly **61% or above**.

So: this corpus can detect a LARGE directional effect and cannot rule out a
small one. If the primary interval spans 0, the honest conclusion is "not
detectable at n~25", not "no direction exists".

The noise floor applies ([[search-noise-floor]]): ~1.5 SE is reached by shuffled
labels routinely, so nothing below ~2.6 SE counts.

## 8. WHAT IS NOT BEING TESTED

Every order-level clause. No OPRA condition codes, leg type, lean, clip size or
venue exist before 2026, so the single-order fingerprint, build-signing, sweep-
vs-spread and the H2/H15 families gain nothing here and stay with the forward
tick collection.

---

# RUN 1 — 2026-11-13 — VOID. Corpus inadequate, thresholds UNTOUCHED.

Scored on `sched_daily_12sess_2023-2025.csv`: 751 scorable cases, 212 anchor
dates, **4 fires**. Not a test of the rule. Two causes, both measured:

**1. The window could not express the clause.** 8 sessions of present OI are
the arithmetic minimum (5 dormant priors + build + 2 confirmation). Median in
this corpus: **7**. In-sample: 16.

      contracts able to fire (>=8 present-OI sessions)   3,390 / 7,423  45.7%
      STRUCTURALLY INCAPABLE                             4,033 / 7,423  54.3%

The 13-session pull window (10 pre + anchor + 2 post) was sized to the clause's
exact minimum with no slack. Collector error, not a result.
[[collect-all-if-cheap]], [[resolution-must-express-the-clause]].

**2. The in-sample fire rate was a CONTRACT-SELECTION artefact.** Same
arithmetic both sides:

      corpus                 candidates   pass dormancy    rate
      in-sample (deep_oi)         1,660             180   10.8%
      2023+2025 pull              6,028              94    1.6%

`deep_oi.json` contains only contracts the October playground TOUCHED — strikes
a candidate order had traded. This corpus is an unselected +/-20% grid. The
in-sample universe was pre-filtered by nearly the property the rule tests, so
**7.8% of cases was never a live fire rate** and SECTION 7's power estimate
(70-80 fires) is void. The live rate is unknown and lower.

**The 4 fires are not evidence either way.** 2 FLAT, 2 DN_SOME, 0 of 4 big
movers; at a 14.9% base P(0 of 4) = 0.52.

## WHAT CHANGES FOR RUN 2, AND WHAT DOES NOT

UNCHANGED: every threshold, both restatements, the deployability requirement,
both pass lines. Run 2 is the SAME RULE on a corpus that can express it.

CHANGED: the pull window goes to **30 pre-anchor sessions** (and the case
builder's WINDOW with it), so a contract carries ~25 sessions of history
against in-sample's 16. The dxFeed subscription already requests a wide range
and discards at write time, so the cost is the same ~1.5-2 hours.

RECORDED AS CONTAMINATION: 4 cases are no longer blind (their fires and
outcomes are above). On a 751-case corpus this is negligible, but it is logged
rather than ignored.

STILL OPEN AND NOT RESOLVABLE BY RE-PULLING: whether the rule should be scored
on a full chain grid or on a pre-selected candidate set. The full grid is what
a live scan would see, so it is the right denominator — which means the real
fire rate is the low one, and precision will need a far larger corpus than the
power note assumed.

---

# AMENDMENT 1 — 2026-11-13, BEFORE RUN 2 DATA EXISTS

Pre-registered: the four-year pull was launched at 2026-11-13 and
`sched_daily_33sess_2023-2026.csv` was 0 bytes when this was written.

**PRIMARY (direction) IS UNCHANGED.** So are all thresholds.

## Why the secondary had to change

The frozen secondary asked "does firing precede a big move?" against a base
rate. **That question passes for the wrong reason.** The clause fires on a
DORMANT WING STRIKE waking up, and a wing strike is only reachable when the
implied move is large:

      implied move     T-6     T-5     T-4     T-3     T-2     T-1
      UP10 (n=21)    18.9%   15.8%   17.1%   16.6%   16.1%   16.1%
      FLAT (n=28)    10.6%   10.2%   10.4%   10.0%    9.7%    9.0%

**1.8x on day ONE of the span, before any flow exists** ([[iv-gap-is-static]]).
So "dormant strike wakes up" is a reachability test, i.e. an IV test, and the
market set that reachability before we looked. The precedent is exact: an
enforcement-grade put signature separated events convincingly and, conditional
on implied vol, went NEGATIVE at -1.00 with a CI excluding zero
([[earnings-signature-is-iv-again]]) - the sixth input to collapse into IV.

And magnitude alone has no trade. It needs a long straddle, while the measured
edge runs the other way: selling pre-earnings vol pays +5.25%/case, 81% win,
monotone in IV ([[snare-short-vol]]). Priced against the market's own number,
the ramp filter's fires beat their implied move only 44% of the time, median
edge -2.6 pt ([[ramp-is-already-priced]]).

## SECONDARY, REPLACED — two tests

`imp_volatility` is on 98.7% of rows in this corpus and was DISCARDED by the
earlier pull, so neither test was previously runnable at scale.

**Measurement day is T-1 for EVERY case, fired or not.** Measuring fires at
their build day and non-fires at some other day would make the measurement day
itself a confound.

    implied(case) = median imp_volatility over CALL contracts within 10% of
                    spot AT T-1, x sqrt(dte/365), dte = expiry - T-1
    excess(case)  = |gap| - implied(case)

### S1 — THE STRADDLE ITSELF, from real closes. No IV arithmetic.

**The user, 2026-11-13: "If straddle makes money IV was less than RV."**
Correct, and it supersedes the `|gap| - implied` version drafted an hour
earlier. The straddle's P&L IS the IV-vs-RV comparison, so measure it instead
of proxying it. This removes the horizon mismatch at the source rather than
cancelling it: no sqrt(dte/365), no terminal-vs-jump comparison, nothing
modelled.

    ENTRY   at the T-1 close, buy 1 call + 1 put at the strike nearest spot(T-1)
    EXIT    at the ANCHOR+1 close - the event trade we would actually do, and
            the last session the corpus covers (the window ends at anchor+2,
            so settling at EXPIRY is not possible and is not attempted)
    P&L     (value at anchor+1 - cost at T-1) / cost at T-1
            both legs from the `close` field, which is 100% populated

    statistic   median P&L(FIRED) - median P&L(NOT FIRED)
    CI          95%, date-clustered on anchor
    CONFIRMS    excludes 0 and positive
    RETIRES     spans 0 or negative

**WHY A DIFFERENCE AND NOT "P&L > 0".** Post-event IV collapse means the
baseline straddle LOSES: selling pre-earnings vol pays +5.25%/case at 81% win
([[snare-short-vol]]), so the buyer's unconditional expectation is about -5%.
Testing against zero would therefore fail even a real signal, and testing a
level against -5.25% would import a number measured on a different sample. The
non-fired arm of THIS corpus is the right benchmark and the difference absorbs
the vol-crush baseline.

**ADMISSIBILITY GATE - report BEFORE the statistic.** Pricing survival in each
arm: the share of cases where both legs have a real close at T-1 AND at
anchor+1. [[otm-strangle-unpriceable]] found 63% of legs unpriceable and,
worse, survival of 37% on fires against 7% on non-fires - arms that are not
comparable. ATM legs should fare far better, but **if survival differs between
the arms by more than ~10 points, S1 is VOID and must be reported as void, not
as a result.** A fired case that can be priced and a non-fired case that cannot
are not two observations of the same thing.

### S2 — DOES IT SURVIVE CONDITIONING ON IV?

    statistic   P(|gap|>=10% | fired) - P(|gap|>=10% | not fired),
                computed WITHIN quintiles of implied(case), then averaged
                across quintiles weighted by fired count
    CI          95%, date-clustered
    CONFIRMS    excludes 0
    RETIRES     spans 0 while the UNCONDITIONAL lift is positive -> the
                detector is an IV SELECTOR and this is the seventh input to
                collapse into IV

S2 is the test most likely to kill the detector, which is why it is pre-
registered rather than run as a robustness check afterwards
([[iv-is-the-benchmark]]: measure the activity/IV ratio FIRST, match on it,
then judge).

## Reading the three together

      PRIMARY  S1   S2    conclusion
      pass     -    -     directional. The only tradeable outcome.
      fail     pass pass  unpriced magnitude - a straddle, worth pricing
                          against [[snare-short-vol]] before believing
      fail     fail pass  moves more than base but not more than priced:
                          NOT tradeable
      fail     -    fail  IV selector. Line closes on evidence.

---

# AMENDMENT 2 — 2026-11-13, still before run-2 data exists

**The user: "it will not be profitable. And even if it did, I see no logic why
it would."** Correct, and it retires S1 as a pass line one hour after it was
written.

## The mechanism argument, which S1 has no answer to

An informed buyer knows the SIDE. They buy the call, not the straddle. So
whatever information a dormant-strike build contains is DIRECTIONAL by
construction, and a straddle is the one structure that discards exactly that.

For a straddle to pay, the options market would have to systematically
under-price the SIZE of scheduled earnings moves. That is a vol-selling
question with no causal link to informed buying, and it has been measured in
the other direction: selling pre-earnings vol pays +5.25%/case at 81% win,
monotone in IV ([[snare-short-vol]]). The only mechanism I can even construct -
wing buying steepens the smile while ATM stays cheap - runs into
[[smile-slope-no-edge]]: the local IV step is noise and skew carries no
directional information.

**So S1 was a fallback that could PASS while delivering nothing tradeable.**
That is a bad test, independent of what it returns.

## THE STRUCTURE NOW HAS ONE PASS LINE

    PRIMARY   direction, conditional on a big move, vs a 46.6% UP base
              on this corpus (143 UP10 / 164 DOWN10). UNCHANGED since the
              original freeze.

    S2        KEPT, as a DIAGNOSTIC with a pass line of its own only in the
              negative direction: if the unconditional magnitude lift is
              positive but vanishes within IV quintiles, the detector is an IV
              selector and that is a FINDING - the seventh input to collapse
              into IV ([[iv-is-the-benchmark]]).

    S1        DEMOTED. Still computed and printed, because the code is written
              and the number costs nothing, but it is a DIAGNOSTIC ONLY and
              carries NO pass line. A positive S1 does not revive the detector.

## The consequence, accepted in advance

If the PRIMARY interval spans zero, the honest outcome is **"the detector has
no tradeable content"** - not a retreat to magnitude, not a retreat to
"detects events". Both of those are already recorded as worthless
([[detector-is-iv-plus-clip]], [[option-dollars-are-magnitude-not-direction]])
and re-deriving them is not a result.

The one legitimate hedge is POWER: a spanning interval at n~25 fires means
"not detectable here", which is different from "absent". That distinction may
be stated. A weaker claim may not be substituted for the failed one.

---

# AMENDMENT 3 — 2026-11-13, before run-2 data exists. THE CLAUSE LADDER.

**The user: "And if dormancy clause the only one helping the direction, it's
the one."** Right, and it exposes a design error in the original freeze: it
tested ONE operating point, the full stack, and that point has the smallest
sample of any level.

## The problem with freezing only the full stack

      level                                 fire rate      fires/yr on the
                                            (run-1 corpus)  433-name band
      L1  dormancy only                        3.70%             53
      L5  full frozen rule                     0.53%              8

**The extra clauses cost a factor of 10 in sample and nobody has ever checked
whether they buy anything directional.** They were each argued on mechanism -
"a position not a tick", "it stuck", the arithmetic conversion ceiling - and
none was ever scored against direction, because direction has only ever been
read on n=9.

## THE LADDER, scored at every level

    L1  UNHELD <= 40 over 5 consecutive prior sessions, build day in the
        10-session fire window, d+2 strictly pre-anchor, calls only
    L2  L1 + BUILD dOI >= 50
    L3  L2 + MAXCONV dOI <= 1.00 x volume(d)
    L4  L3 + STUCK OI(d+2) >= 0.80 x OI(d+1)
    L5  L4 + H25 put offset  == the originally frozen rule

**PRIMARY MOVES TO L1.** It has the mechanism the whole idea rests on - nobody
held this contract, now somebody does - and roughly 10x the sample, which is
the binding constraint on the only pass line left.

    statistic   P(UP10 | fired AND |gap|>=10%) - P(UP10 | |gap|>=10%)
    base        this corpus's own UP share among big movers
    CI          95%, date-clustered on anchor
    CONFIRMS    excludes 0 (either sign)

**L2-L5 ARE A MONOTONICITY CHECK, NOT FIVE SHOTS.** The prediction, stated
before the data: if direction is real AND the extra clauses purify it, the
directional difference should RISE along the ladder while n falls. Flat or
noisy along the ladder means the extra clauses are sample destruction and L1 is
the rule. Rising only at L5 on single-digit n is noise, not purification.

Because five levels are reported, **no level other than L1 may be claimed on
its own p-value.** A nested ladder has one degree of freedom in the ordering,
not five independent tests; the shape across levels is the evidence, and
[[search-noise-floor]] applies (nothing below ~2.6 SE counts).

## ALSO: WHAT ACTUALLY LIMITS THE TEST UNIVERSE — and it is NOT the price file

First attempt was wrong and is corrected here. I claimed switching from
`data/equity_daily.json` (1,187 names) to `broad_daily.json` (3,447) would add
48% more testable names, because 355 band names have history in the second file
against 240 in the first. **Rebuilt on broad_daily: 2,128 cases and 153 names,
against 2,129 and 153. The switch gained nothing.** I counted name-level price
coverage without checking those names also reach the other gates. The change is
kept because broad_daily is weakly better, but it is not the fix.

The real funnel, measured:

      universe_band.json, the DEPLOYABLE set                433
      ... with broad_daily price history                    355
      ... AND in the 8-K earnings calendar                  346
      ... AND with a known market cap                       161   <- LOSES 185
      ... AND in-band point-in-time at a 2023+ event        153
      ... AND produced >=1 usable case                      153

**185 of 346 band names have NO entry in `mcap.json`** - AAL, ADM, AEP, AFL,
AIG, AGNC, ALB and so on. `universe_band.json` was built FROM `mcap.json`, so a
band member with no cap means the two files are OUT OF SYNC: band is stale, or
mcap was rebuilt on a smaller set. No script in the repo writes mcap.json -
six read it, none builds it - so it cannot be regenerated as things stand.

**This is the binding constraint on every test in this theme, not just this
one.** Filling it from SEC shares-outstanding x price (the `sec_cache/`
companyconcept pattern already on disk, CIKs already in `filings.json`) would
take the test universe from 153 names toward ~340 and roughly double the corpus
and the expected fire count - which is the only thing that moves the one
remaining pass line. NOT done yet; recorded so the 153 is not mistaken for a
property of the market.

**Corrected fire-rate arithmetic.** An earlier note in this session said "~3
fires a year", computed on the 153-name TEST universe. That conflated the test
limit with the trading limit. On the 433-name deployable band, which generates
~1,424 8-K item 2.02 events a year, the rates give ~8 fires/year at L5 and ~53
at L1.

---

# AMENDMENT 4 — 2026-11-13. mcap FILLED; HOW THE EXPANDED CORPUS IS SCORED.

`fill_mcap.py` filled 138 in-band caps from SEC `dei:EntityCommonStockShares
Outstanding` via the xbrl FRAMES endpoint (3 requests, not 185) x latest close.
All 185 missing band names resolved to a CIK; 166 returned shares; 138 landed
inside $1-100B. Spot-checked: AAL 9.3, ADM 33.7, AEP 70.3, AFL 62.8, AIG 42.9,
APO 72.5, BKR 49.1, AWK 29.8 ($B) - all correct. Nothing was overwritten;
`mcap.json.bak-20261113` holds the prior state.

**SIDE EFFECT, FLAGGED NOT HIDDEN:** `roll_watch.py` runs on the 6:45 schedule
and requires a KNOWN cap to consider a name, so the live scanner's universe
widens from tomorrow morning. Intended, but it is a live change.

## THE MULTIPLICITY PROBLEM AND ITS FIX

Scoring the 153-name corpus and then the ~291-name corpus would be TWO LOOKS at
one pass line, with the second containing the first. That is not a replication,
it is a second shot.

    RUN 2   the 2,128-case, 153-name list, snapshotted as hist_cases_RUN2.json
            BEFORE the fill. Scored once, as frozen. This is THE test.

    RUN 3   the expanded list. Scored on the ADDED (sym, anchor) cases ONLY -
            the set difference against RUN2 - which makes it an INDEPENDENT
            sample of fresh names rather than a superset re-look.

            Reported as a REPLICATION with its own CI. Agreement in SIGN
            across two disjoint samples is the evidence. A run-3 pass does
            not rescue a run-2 fail, and the pooled number may be reported
            only alongside both halves, never instead of them
            ([[feedback-bootstrap-before-comparing]]).

Declared before either was scored.

---

# RUN 2 — 2026-11-13 02:10 — VOID (NETWORK), AND CONTAMINATED. Read this.

## What happened

A DNS outage hit at roughly case 900 of 2,129. Every later chunk raised
`[Errno 8] nodename nor servname provided`, the collector ground through all
twelve split scales returning nothing, and then printed **"1,219 cases EMPTY AT
EVERY SCALE (not split: thin or delisted chain)"** - a message that names the
wrong cause. The corpus held 901 of 2,129 cases.

`overnight.sh` reached its scoring step before the failure was noticed and
scored anyway. Output kept at `SCORE_RUN2_VOID_network.log`.

## THE CONTAMINATION, stated plainly

**I have seen a 750-scorable-case partial score of the frozen rule.** RUN2 is
therefore no longer a blind test and cannot be made one. What it showed:

      outcome    fired  base   lift        fires: 21 cases, 25 fires
      UP10           1   6.8%  0.70x       P(big|fired)  2/21 =  9.5%
      UP_SOME        3  17.2%  0.83x       P(big) base   109/750 = 14.5%
      FLAT           8  48.8%  0.78x       magnitude lift 0.66x
      DN_SOME        8  19.5%  1.96x       CI on the difference [-15.4, +9.5]
      DOWN10         1   7.7%  0.62x
      direction: 1 of 2 fired big movers UP, base 46.8%, CI [-51, +58]

**On the data that did arrive there is no magnitude lift at all (0.66x, below
one) and only 2 of 21 fires preceded a big move.** The fires concentrate in
DN_SOME, mild down moves, at 1.96x. The in-sample 2.81x does not appear.

This is NOT a verdict: 57% of the corpus was missing, the sample is a roughly
contiguous slice of the case list, and n=2 on direction is nothing. But it is
seen, and it is recorded here rather than quietly re-run.

## WHY A CLEAN TEST STILL EXISTS

AMENDMENT 4 split the scoring into RUN2 (the 153-name list) and RUN3 (the
**ADDED cases only**, the set difference). That decision was made to control
multiplicity and it now does something better: **the 2,238 added cases have
never been scored and are untouched by this.**

    RUN2   VOID (network) and CONTAMINATED (seen). Reported for the record,
           never as the test. No pass line may be claimed on it.
    RUN3   2,238 added cases, never seen -> THE TEST. Pass lines unchanged.

## TWO GUARDS ADDED, BOTH FOR THIS FAILURE

1. **`NETFAIL_MAX = 25`** consecutive chunk failures aborts the collector with
   an explicit network message, leaving cases UNMARKED so a later run retries
   them. Previously it would have ground on, and `MAX_TRIES = 3` would have
   marked 1,219 cases done-with-no-data, making the loss permanent.
   (It did not: 910 markers, zero with zero rows. That was luck of ordering.)
2. **Coverage guard in `overnight2.sh`**: refuses to score at all unless at
   least 3,000 of 4,366 cases carry data. Scoring a truncated corpus is the
   specific mistake that voided this run.

## Also learned: the "empty at every scale" message lies

It attributes every empty case to a thin or delisted chain. It must distinguish
NO DATA RETURNED (network, retryable) from DATA RETURNED BUT NO STRIKES MATCHED
(split scale, informative) from CHAIN GENUINELY ABSENT. Until it does, treat
that count as an upper bound on thinness, not a measurement of it.
