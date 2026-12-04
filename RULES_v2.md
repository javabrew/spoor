# Spoor selector, v2 — rules after the 15-case test

## OUTPUT SPACE: **UP10 or UNKNOWN. Nothing else.**

*The user, 2026-11-07: "yes UP10 and unknown".*

```
  UP10     the case contains a qualifying order per R4 -> predict a gap >= +10%
  UNKNOWN  everything else. Scored as coverage, never as a miss.
```

**DOWN is not in the output space at all** (R2, R3, R13). Not "rarely used" -
unavailable. The put wing scored 1/4 against a 23% base rate, and both bearish
expressions are camouflaged by systematic programs, so there is nothing to emit
it from until side-of-quote exists.

**On batch 1 this means 61 of the 96 cases should produce NO FIRE** - the 13
DOWN and 48 FLAT cases are the population the selector must stay silent on.
That is the test: precision on fires, coverage reported separately.

Every rule below is traceable to an error or a measurement in
`RESULTS_15.md`. Not yet frozen: these are the rules to freeze once
side-of-quote exists, because R3 and R8 depend on it.

---

## R0 — PREMISE, NOT A FINDING: DIRECTION, NEVER MAGNITUDE

**The user has stated this repeatedly since the start of the project and I have
re-derived it as if new at least four times.** It is a premise. Do not test it,
do not rediscover it, do not present it as an insight.

A scheduled event has high IV before the announcement with no informed trading
whatsoever — the date is public. So:

- **every volatility-derived feature is downstream of a public calendar.** IV,
  IV rank, IV vs the name's own baseline: all fire on every earnings case
  including the 60-70% where nothing happens.
- **magnitude is already priced.** The straddle says how big; the market is
  roughly right and charges for it. Buying either wing is near break-even by
  construction.
- **what is NOT priced is which wing.** The implied split is near 50/50 after
  skew. An edge must beat that, at a price set on the assumption nobody can.

Already on file in four places and ignored each time:
[[iv-is-the-benchmark]], [[iv-gate-was-the-wrong-filter]],
[[earnings-iv-gate-economics]], [[spoor-premise-is-small]].

The user's own words, 2026-11-06: *"high IV is BS. Any high IV is more likely to
have events. I think you found NOTHING."* And: *"If it isn't a direction it is
not our spoor."*

**Consequence for this selector:** no volatility quantity may enter it. The v2
rules happen to satisfy this already — R1, R2, R4, R7 and the dOI test are all
order-structure, none touches pricing. Keep it that way.

## R1 — UNBOUNDED PAYOFF IS A STRONG FAVOURITE, NOT A PRECONDITION

*The user, 2026-11-07: "For spoor to make a bounded profit put sell is possible
but not decisive."*

An actor who knows a large move is coming wants payoff proportional to the
move. Every bounded structure caps the value of knowing:

```
  outright long option      payoff scales with the move        STRONG evidence
  vertical / debit spread   capped at the spread width         WEAK
  short option (credit)     capped at the premium collected    WEAK
  strangle / straddle       directionless by construction      NO evidence
  collar (put + call)       the standard institutional hedge   NO evidence
```

**Discount bounded structures even when they are directional.** This is the
rule that would have prevented the largest error in the test: APG's 2500x2500
put vertical, $455k, 97% of the case — maximally directional-looking, bounded at
$1.25M for a $245k outlay. Called DOWN; the stock rose 8.8%.

**SOFTENED 2026-11-07 on the user's objection:** *"Unbounded may not be a strict
precondition but it may be a big favourite."* Correct — a bounded structure is a
worse expression of knowing, not an impossible one. Someone constrained on
margin, or deliberately avoiding the attention a large outright purchase draws,
may choose a spread. So R1 WEIGHTS evidence, it does not veto it. A bounded
structure can still fire if everything else in R4 is emphatic.

## R2 — DIRECTION COMES FROM THE CALL WING ONLY, FOR NOW

```
  calls   6/7 = 86%   vs P(UP) = 50% population     (4/7 at the UP10 threshold)
  puts    1/4 = 25%   vs P(DOWN) = 23%              +2 pt = nothing
```

*The user, 2026-11-07: "Intuitively large put is NOT a tell." Confirmed, and the
reason generalises further than the hedging argument alone.*

### BOTH bearish expressions are camouflaged. Only one bullish expression is not.

```
  expression    view       the systematic program competing with it
  buy puts      bearish    PROTECTIVE HEDGING - ~100% of float is long. Enormous.
  sell calls    bearish    COVERED WRITING - a huge institutional program.
  sell puts     bullish    income writing - large.
  BUY CALLS     bullish    SPECULATION ONLY - no systematic program exists.
```

**Nobody runs a mandate whose job is buying upside calls.** Pension funds hedge
with puts, income funds overwrite, put-writing has billions behind it — but
there is no continuous institutional flow buying calls. So a large outright call
purchase has no crowd to hide in. That is the structural reason the call wing
read 86% and the put wing 25%, and it is not a sampling accident.

### It also makes DOWN10 harder than scarcity alone implies

Not merely that fewer people know bad news ([[spoor-premise-is-small]]) — both
ways of expressing it look identical to a program that runs regardless of
information. A bear buying puts looks like a hedger. A bear writing calls looks
like an overwriter. Short interest is 3-5% of float against ~100% long, so the
asymmetry in hedging demand is an order of magnitude.

Only the EXECUTION SIGNATURE could separate them — lifted at the offer, cheap,
OTM, episodic, no collar — and every one of those needs the quote. Hence R3.

## R3 — DO NOT CALL DOWN UNTIL SIDE-OF-QUOTE EXISTS

Measured at 25% against a 23% base rate. Abstain on every DOWN until a put
order can be shown to have been LIFTED at the offer. With four DOWN calls there
is no basis for a put rule of any kind, and the three errors all had plausible
bullish readings (credit spreads, hedges) that the tape cannot exclude.

## R3b — A BEARISH SPOOR IS A VETO, NEVER A TRADE — 2026-11-12

The user: *"if there BEARISH spoors (the we haven't defined yet) similar to
bullish spoors, we would not trade it (LATER when defined BEARISH spoors)"*,
and separately *"We are NOT YET considering PUTS for trading short"*.

**This is what the exclusivity clause was always reaching for, and it has been
stated wrongly until now.** `FROZEN_accum` says "NOT the same pattern on the
put side" and R4 clause c says "2x the largest OPPOSING outright order". Both
compare WINGS. The thing that should disqualify a long is a **BEARISH SPOOR** -
evidence that someone informed is positioned for a fall - and the put wing is
only a crude proxy for that.

**THE PROXY IS WRONG IN BOTH DIRECTIONS, because wing is not view:**

```
    LONG CALL   bullish        SHORT CALL  bearish
    SHORT PUT   bullish        LONG PUT    bearish
```

Caught live on LUNR, 2026-11-12: the largest outright order in the whole
pre-anchor tape was **500 lots of the 12-strike put SOLD at the bid** - the
largest BULLISH order present. Read as a wing it looked like the opposing side
and killed clause c at 500-vs-300; signed by view it is confirming, and clause
c reads 500 bullish against a 320-lot bought put = 1.56x. I made this exact
error once before, on the mirror test, where 4 of 5 signed "put" orders were
SHORT and therefore bullish.

**WHY THE PROXY WAS TOLERABLE AND NO LONGER IS.** In-sample, quote coverage was
4.4%, so nothing could be signed and the wing was the only thing observable.
dxFeed TimeAndSale carries `aggressor_side` on **100%** of prints (measured on
LUNR: 3,574 BUY, 3,581 SELL, 3 UNDEFINED). Forward, the view is observable, so
the proxy has no excuse.

**THE STANDING RULE:**

```
  1. The output space is UP10 or nothing. A bearish spoor NEVER opens a short
     and never buys a put. It only VETOES the long. (R2, R3, R13.)
  2. A bearish spoor is NOT DEFINED YET. Until it is, the veto uses the best
     available proxy, and the proxy must be signed BY VIEW, not by wing.
  3. When a bearish spoor IS defined, it is defined on its own evidence and
     tested as its own rule - not assumed to be the bullish rule mirrored.
     Earnings reactions are symmetric in frequency, which is not a reason to
     assume the FOOTPRINT is symmetric. [[spoor-segments]] already says
     UP-DOWN is not long-short and the cells must never be pooled.
  4. A veto is allowed a precision a signal is not. Excluding a trade costs an
     opportunity; taking a bad one costs the debit. The bar for the veto side
     is therefore lower than the bar for the fire side, and must be set
     separately rather than inherited.
```

**CONSEQUENCE FOR THE FROZEN SPECS.** `FROZEN_accum`'s exclusivity clause and
R4's clause c are both wing-based and both now known to be mis-specified. They
are NOT being silently re-written - the specs are frozen and unscored. The
correction is recorded here and applies to the NEXT spec that is frozen.

## R4 — A QUALIFYING ORDER, precisely

A case fires UP10 when it contains an order satisfying ALL of:

```
  a.  OUTRIGHT    the print is NOT flagged multi-leg by the exchange.
                  NOTE THIS IS A NEGATIVE TEST: it excludes codes KNOWN to be
                  multi-leg and keeps everything else. It is "not known to be a
                  spread leg", never "known to be outright". Any residual
                  multi-leg contamination sits in the blank bucket, which is
                  52% of prints and whose leg type is UNKNOWN.
                  *** REWRITTEN 2026-11-08 - was a size-match heuristic ***
                  IB passes the Cboe/OPRA special condition code through in
                  specialConditions, and it states leg type directly:
                      a = SINGLE LEG,    electronic auction (AIM / SAM)
                      f = MULTI-LEG,     electronic book / COA
                      g = MULTI-LEG,     electronic auction (C-AIM / C-SAM)
                      i = MULTI-LEG FLOOR TRADE (manual, open outcry) - NOT a
                          block; uppercase I would be single-leg auto
                          electronic, and this tape contains no uppercase I
                      j = complex
                      h = pre-arranged option-only spread/straddle, elec cross
                      o = pre-arranged OPTIONS+STOCK package, elec cross
                      p = institutional BLOCK TIED-HEDGE, physical floor pit
                      c = SINGLE leg, customer-to-customer cross - KEEP
                      '' = UNKNOWN LEG TYPE, 52% of prints. This is the
                           ABSENCE of a flag - "no special condition applied" -
                           NOT a statement that the trade is single-leg.
                           Consistent with single-leg but NOT established:
                           size-matched cross-contract co-occurrence is 15% for
                           blank against 3% for the documented single-leg 'a',
                           and BOTH climb with how busy the case is (blank
                           3/6/18%, 'a' 0/1/4% from quiet to busy), which is
                           coincidental simultaneity, not unflagged spread
                           legs. 8% among blank call prints >= $5k.
                  Full set: COMPLEX = {f, g, i, j, h, o, p}
                  KEPT = everything else, INCLUDING the unknown blank bucket.
                  h, o and p scored 0% on the size-match test because their
                  other leg is STOCK or they are pre-arranged crosses - an
                  option-only co-occurrence test is blind to them BY
                  CONSTRUCTION. Only the exchange flag catches them.
                  A TIED-HEDGE (o, p) is delta-neutral: it looks like enormous
                  conviction and expresses no view. 31.8% of prints and 33.9%
                  of all premium are multi-leg; 29% of call orders >= $25k.
                  Verified before adoption: size-matched co-occurrence in a
                  DIFFERENT contract is 3% for 'a', 64% for 'f', 75% for 'g' -
                  the data reproduces the documentation exactly.
                  THE OLD HEURISTIC (same instant, different contract, sizes
                  within 10%) WAS WRONG BOTH WAYS on 104,676 prints: it missed
                  10,182 real spread legs (31% of them) and falsely condemned
                  8,726 genuine outright trades. Complex prints are 31.4% of
                  the tape and 27.3% of all premium, so this is not a detail.
  b.  LARGE       *** SUPERSEDED 2026-11-12 - IT IS AN ACTIVITY MEASURE ***
                  was: >= 20x that case's own median order size
                  The user: "I seriously doubt that LARGE is needed" and
                  "meaninful = yes, but 20x median??? not really".

                  MEASURED on the 137 scheduled cases with >= 20 outright
                  pre-anchor orders, expressing the clause in DOLLARS because
                  dollars are what an actor decides:

                      DEA    median 1 lot  ->      $420
                      CUBE                         $680
                      NI                           $700
                      ...
                      RGEN                      $93,000
                      FIX                      $148,000
                      SNDK   median 1 lot  ->  $150,000

                      p10 $2,400   median $9,000   p90 $30,960
                      a 357x spread in what "large" means

                  Rank correlation between a case's ORDER COUNT and its own
                  clause-b dollar threshold: +0.34. The busier the chain, the
                  larger an order must be to qualify - which is backwards. A
                  busy chain is where an actor can HIDE, so that is where the
                  bar should be lower, not higher. This is the activity
                  confound that killed chain share, the earnings signature and
                  vol/OI, arriving dressed as a size clause
                  ([[spoor-trace-is-busyness]], [[chain-share-is-thinness]],
                  [[vol-oi-is-thinness]]).

                  IT ALSO IMPOSES A FLOOR WE MEASURED TO BE HARMFUL. The
                  premium sweep ran $1,500-$2,500 at 2.71-2.75x and $10,000 at
                  1.60x. Clause b's MEDIAN case threshold is $9,000 and its p90
                  is $30,960, so in half of all cases it is demanding at or
                  above the level that measurably hurts - hardest in exactly
                  the busy chains.

                  REPLACED BY: the ABSOLUTE premium floor already in
                  FROZEN_accum, >= $2,500 per order. An absolute floor is
                  needed - 67% of LUNR's 2,836 pre-anchor orders were ONE LOT,
                  and nothing is computable through that - but it must not be
                  a function of how busy the chain is.

                  Consistent with the target as the user stated it on
                  2026-11-10: "Unusual, subtle, reasonable size, confident,
                  one legged calls." Subtle and REASONABLE size. Not large.

  b-old. LARGE    >= 20x that case's own median order size   [RETIRED, above]
  c.  DOMINANT    >= 2x the largest opposing outright order in the case
  d.  UNBOUNDED   a long call, not a spread leg or short structure (R1 weights
                  this, does not veto it)
  e.  *** DELETED 2026-11-08 — IT WORKED AGAINST PRECISION ***
      was: CHEAP, premium per contract a small fraction of spot, ~<= 4%
      Measured on 20 UP10 cases vs 77 others, all other clauses unchanged:

          clause e      fires  UP10 found  precision  recall   lift
          KEPT at 4%       12           1         8%    1/20   0.40x
          REMOVED          26           7        27%    7/20   1.31x

      At 0.40x lift the clause made the detector WORSE THAN RANDOM. It killed
      8 of 20 UP10 cases on its own (OSPN 6.6%, SDGR 5.0%, AGIO 6.1%,
      CNXC 6.0%, Z 5.7%, AEHR 12.5%, TWST 13.3%, ASST 4.3% of spot).

      WHY IT WAS WRONG IN FORM, not just in its number. The clause existed to
      capture LEVERAGE - an informed buyer wants payoff proportional to the
      move. But premium measured against SPOT is not leverage. A call costing
      10% of spot on a name with a 30% implied move is excellent leverage; one
      costing 3% of spot on a utility is poor leverage. Against spot, "cheap"
      just means LOW VOLATILITY, and low-volatility names do not gap 10%. The
      clause selected against its own target.

      IF A LEVERAGE CLAUSE IS EVER REINSTATED it must be scale-free: premium
      relative to the name's IMPLIED MOVE, the same normalisation frozen
      reach_w uses for strike distance. It must be specified on the mechanism
      and frozen BEFORE scoring - the 8%/15% variants tried on 2026-11-08 came
      from a 9-cell sweep and are an upper bound, not evidence.
  f.  OPENING     dOI/size positive. A CLOSE carries no view - it is somebody
                  leaving a position established earlier.
  g.  SURVIVES    OI at the anchor is most of the peak OI built. If the position
                  was unwound before the event, the actor was never positioned
                  for it.
  i.  AGGRESSOR   A TIE-BREAKER, NOT A GATE.  *** revised 2026-11-08 ***
      LEAN        The user: "consider this LEAN as a feature we should pick up
                  when in doubt."  As a hard requirement this clause forced
                  UNKNOWN on every case without quotes, which is most of them.
                  It is applied ASYMMETRICALLY, because a clean short is more
                  informative than a clean long:

                    lean <= -0.9   DISQUALIFY. The aggressor hit the bid and
                                   went SHORT the call - that is a writer, and
                                   no amount of size makes it bullish.
                    lean >= +0.9   CONFIRM. The aggressor lifted the offer.
                                   Raises confidence; does not fire on its own.
                    otherwise      IGNORE. Fall back on the other clauses -
                                   never abstain merely for want of a quote.

                  A long lean is consistent with informed buying AND with
                  ordinary speculation, so it cannot carry a fire by itself.
                  A short lean positively identifies the wrong side.

                  SEPARABILITY, measured on 39 true-aggressor orders >= $5k
                  across 6 UP10 cases (crosses and auctions excluded, since
                  neither has an aggressor):
                      at the ask   (>= +0.9)   9   23%   clean LONG
                      at the bid   (<= -0.9)  11   28%   clean SHORT
                      ambiguous    (|l|<0.1)   2    5%
                  So HALF of the economically relevant orders sign cleanly and
                  only 5% sit on the midpoint. Median relative spread is 13.3%,
                  so a fill at the ask is a choice, not a rounding artefact -
                  only 9% of these orders are in markets a nickel wide.

                  WHAT IT DOES NOT SHOW: among those signed orders the split
                  was 9 LONG against 11 SHORT before moves of +11% to +15%.
                  The measure separates; the separated orders do not lean
                  bullish ahead of up moves in this sample.

      (superseded) the initiator went LONG the option, not short.
      WENT LONG   *** ADDED 2026-11-08 *** The user: "we'd better know if the
                  aggressor went long or short option."
                  At the ASK the aggressor BOUGHT (long); at the BID the
                  aggressor SOLD (short). For a call that is the difference
                  between bullish conviction and someone WRITING with urgency,
                  and nothing else in the tape separates them. Market makers
                  quote rather than initiate, so the aggressor IS the customer.
                  Measured by `lean` = (price - mid) / (ask - mid), running -1
                  at the bid to +1 at the ask. A binary at-ask test signs only
                  ~18% of large orders (82% print inside the spread); the lean
                  signs every quoted order. Price-improvement auctions (code
                  'a', 15% of large outright call orders) print inside BY
                  DESIGN and will cluster near 0.
                  THRESHOLD NOT YET SET - it must be fixed on PLAY80 and frozen
                  before SCHED_TEST156 is scored.
                  Until quotes exist for a case this clause is UNEVALUABLE and
                  the case must return UNKNOWN, never a fire. The detector
                  firing on 22% of DN_SOME against 20% of UP10 is what this
                  clause exists to fix: without it, writers look like buyers.

  h.  SINGLE      the order is a large share of that CONTRACT'S WHOLE DAY
      ORDER       volume.
                  *** 2026-11-08: THIS IS THE ATTRIBUTION GATE, NOT A
                  HEADCOUNT TEST. *** The user: "OI is daily. And we are at
                  1 tick."  Exactly - OI is ONE NUMBER PER CONTRACT PER DAY and
                  an order is one instant, so nothing in the data says which
                  order opened those positions. Clauses f and g borrow a daily
                  number to describe a tick event. They are only trustworthy
                  where ONE ORDER DOMINATES THE CONTRACT-DAY, and this clause
                  is what establishes that.
                  Measured on 444 outright call orders >= $25k:
                      share >= 90%   44 (10%)   daily OI is essentially this order
                      share >= 70%   72 (16%)
                      share >= 50%  108 (24%)
                      share <  30%  273 (61%)   OI unattributable
                      median share 18%
                  AT THE CURRENT 30% THRESHOLD, UP TO 70% OF THE OI CHANGE
                  BELONGS TO SOMEBODY ELSE. Either raise it (70%+ makes f and g
                  honest, at the cost of 84% of candidates) or stop leaning on
                  the OI clauses and use clause i (AGGRESSOR), which is measured
                  at tick resolution and needs no attribution at all. Renamed from "ONE ACTOR" 2026-11-08: the clause tests
                  that size arrived in ONE ORDER TICKET, which is not the same
                  as one person. HEADCOUNT IS NOT OBSERVABLE. This clause is
                  blind by construction to five informed traders sending 100
                  lots each; that structure is caught by the GROUP screen
                  (day volume vs prior OI), not here. See GLOSSARY,
                  SINGLE ORDER vs GROUP.
```

No absolute dollar threshold anywhere - gating on dollars penalises thin chains
where the noise floor is lowest and an informed actor is most visible. It pushed
me to abstain wrongly three times (SMG, HXL, LH).

### i AGGRESSOR LEAN — PROMOTED FROM TIE-BREAKER TO GATE, 2026-11-08

*The user: "So you are using the wrong detector. Ours should look at long calls"
and "We don't need 'written' calls".*

**The old behaviour was indefensible.** Clause i disqualified a candidate whose
lean was <= -0.9, confirmed one >= +0.9, and IGNORED everything else - including
a missing quote, with the explicit note "never abstain merely for want of a
quote". So a large opening call order with no quote fired regardless of whether
it had been BOUGHT or WRITTEN.

**The premise of the whole detector is that somebody BOUGHT calls because they
knew. A written call is the opposite trade.** With no quote we cannot tell which
we are looking at, so we do not have a candidate - we have an unknown.

**What the permissive version did on partial PLAY80 (55 cases, clean tapes):**

```
  band        in pool   fires   fire rate
  UP10              5       0         0%
  UP_SOME           6       2        33%
  FLAT             36       7        19%
  DN_SOME           3       1        33%
  DOWN10            5       3        60%

  all 3 fires among the 10 big movers landed on the DOWN side
  hypergeometric P = 0.083
```

It fired on **60% of DOWN10 and 0% of UP10** - CHRW -11.1%, ENPH -15.9%,
RBLX -18.2%, every one a large concentrated OPENING CALL order. That is
consistent with call-blocks-before-crashes: the largest blocks before down gaps
are 54-92% CALLS, MOSTLY WRITTEN. The detector was finding real informed
activity and reading its direction backwards.

**NEW RULE: clause i requires POSITIVE evidence the aggressor lifted the offer.**
lean > LEAN_MIN (default 0.0, i.e. above the midpoint). No quote -> ABSTAIN. No
aggressor (codes a, c) -> ABSTAIN. `SPOOR_LEANGATE=0` restores the old
behaviour; `SPOOR_LEANMIN` sets the floor.

**IMMEDIATE EFFECT: 0 fires on 55 cases.** Fifty candidates reached clause i and
all fifty were rejected:

```
  i NO QUOTE (cannot tell long from short)    34
  i no aggressor exists                       16
```

That is the honest state, not a failure. The 34 are a DATA gap and a quote fill
is running. **The 16 are PERMANENT**: auctions and crosses have no aggressor by
construction, so the lean can never sign them. That is 32% of large call
candidates unsignable by this method, and it is the first quantified case for
Cboe Open-Close, which reports side from CLEARING records regardless of how the
trade executed.

### AND A DEFECT FIXED IN THE QUOTE FILLER

`fill_quotes_all.py` opened its output with "w" and wrote only the rows in the
current work set, so running it with a premium floor DISCARDED every quote
already resolved below that floor. On 2026-11-08 that would have destroyed 4,679
rows. It now writes back any resolved quote outside the run's scope first.

### c DOMINANT — RETIRED 2026-11-08, on a false premise

The clause required the candidate call order to be **>= 2x the largest opposing
PUT order in the case**. The idea was that a big put alongside a big call means
the two cancel, so the call is not a directional statement.

**The premise is contradicted by measurement.** 87% of large pre-crash put buys
carry a SHORT LEG (precrash-flow-is-spreads), and the put wing overall is
dominated by PROTECTIVE buying while the call wing is dominated by covered
selling (wing-asymmetry). Large puts are therefore HEDGES, not opposing views.
A name whose holders hedge heavily gets its genuine call candidates rejected for
a reason that has nothing to do with whether anyone knew anything.

Measured on partial SCHED_PLAY80, 55 cases, clean tapes, 11 positives at UP>=3%:

```
  setting                  fires  coverage  precision  lift   recall   P(>=hits)
  as frozen                    3       5%        0%    0.00   0 of 11     1.00
  LARGE 5 / SHARE .10          5       9%        0%    0.00   0 of 11     1.00
  + clause c OFF              10      18%       30%    1.50   3 of 11     0.32
  + c, g and j all OFF        11      20%       36%    1.82   4 of 11     0.16
```

It rejected 325 candidate orders and **cost all 11 positives**.

**This is a REASONED removal, not a tuned one.** The justification is that the
premise is false, established by a separate measurement on different data. The
precision improvement is a consequence and is NOT evidence - 11 fires cannot
separate a 1.8x lift from nothing (p = 0.16). The coverage move toward the
PRE-STATED 20% target is also a side effect, not the reason.

Also learned from the same sweep: **the LARGE and SHARE thresholds are not the
binding constraint.** Coverage moves only 5% -> 11% across a 10x range of both,
so the long argument about where to set them was misdirected effort.

`SPOOR_DOM=2.0` restores the old behaviour.

### f, g, h added 2026-11-07 — *the user: "Incorporate OI in your metrics also" ... "And daily volume may also be useful"*

Each has a mechanism; none is fitted. ENPH's largest order shows all three
reading together:

```
  Oct 6  19:51:32  Nov-20 30P  11.5% OTM  1300 lots  $211k
    open%  +95     opened new positions
    surv%  100     still there at the anchor
    share  0.96    ONE ORDER WAS 96% OF THE CONTRACT'S ENTIRE DAY
    prior  0.6x    a fresh strike, not an established one
    unus   12.7x   the contract traded 12.7x its own median day
```

Five independent measurements of one order. (f) alone identified the rehearsal's
only wrong UP call - KEYS's 275-lot 380C had **dOI -170 on 275 lots**, a CLOSE.
Excluding it takes the call wing from 6/7 to 6/6.

### j CREATED — added 2026-11-08 — *the user: "Add, we need disqualify DOWNS and FLATS"*

Clause f is a SIGN test on the OI change: is the build positive. Clause j is a
MAGNITUDE test: is the build a real fraction of the order's OWN size.

```
  cover = dOI / order size          dOI = OI(d+1) - OI(d)
  require cover >= 0.50             SPOOR_COVER, default 0.50
```

An order of 1,000 lots in a contract whose open interest rose by 5 passes
clause f today. It is a TRANSFER: a thousand contracts changed hands and almost
no new position was created, so the counterparty was CLOSING. Nothing was
created, nobody took on new risk, and a roll looks exactly like this.

Only reachable after clause h, so the order is already a large share of the
contract-day volume and the build is attributable to it rather than to the
day's other flow (see daily-oi-cannot-describe-a-tick: 81% of large orders are
under 30% of their contract-day, and for those dOI describes the DAY).

Measured on 2,344 large outright OTM call orders across 81 cases:

```
  cover >= 1.0   both sides opened                      1617   69.0%
  0.5-1.0        mostly opening                          139    5.9%
  0-0.5          MIXED - transfer, clause j catches it    137    5.8%
  <= 0           net CLOSING - clause f already catches   451   19.2%
```

Among orders that clear the clause-h attribution gate, the 25th percentile of
cover is +0.00 — a quarter of gate-clearing orders create essentially no open
interest despite being most of the day's volume.

Set on the MECHANISM at 0.50, never swept against outcomes. The CHEAP clause
(R4 e) had a sound-sounding mechanism too and made the detector worse than
random; the defence is that the threshold is not fitted.

**Status on the playground: INERT so far.** On the 28 of 80 SCHED_PLAY80 cases
collected at the time of writing it rejected 1 candidate order and changed 0
case calls. Nothing is claimed about precision.

### WHAT OI AND DAILY VOLUME CANNOT DO — *the user asked; this is the answer*

Neither carries SIDE information, and this is arithmetic rather than a gap in
the data. Every trade has a buyer and a seller. Open interest counts contracts
outstanding, not who is long them: when OI rises by 500, exactly 500 new long
positions and 500 new short positions were created. Daily volume is likewise
side-blind.

Joined to time-and-sales they give one thing the tape alone cannot: OPEN versus
CLOSE for a specific order, which is clauses f, h and j. That is a different
axis from direction and it is worth having. It is not direction.

The things that CAN carry side are: who crossed the spread (clause i), a
hedging footprint in the underlying (R12, still dead - see below), the
execution mechanism in the condition code, and external data that reports the
split directly. Cboe Open-Close (~$600/mo) reports customer/professional/firm/
market-maker crossed with buy-sell and open-close per contract per day. It
works exactly where clause i fails - crosses ('c') and auctions ('a') have no
aggressor at all - but inherits the same daily attribution limit.

### What is DESCRIPTIVE and must NOT become a clause

**`unus` - contract day volume vs its own median - is an ACTIVITY measure.**
Everything in this project that looked like signal collapsed into activity
([[iv-is-the-benchmark]], [[spoor-trace-is-busyness]]). Record it, never gate on
it. The within-case ramp detects that something is coming, never which way
([[ramp-is-already-priced]]).

### MISSING OI IS NOT A FAILED TEST

**OI coverage is 54% of orders** - both OI(d) and OI(d+1) must be present, and
`open_interest <= 0` is MISSING, not zero ([[oi-zeros-are-missing]]). An order
without OI cannot be assessed on (f) or (g); it must not be rejected for failing
a test it could not take. Absent data reported as a measurement has already
produced two false results here.

Thresholds for f, g and h are deliberately left as "positive", "most of" and
"a large share". **Do not fit them on the rehearsal.** Batch 1 sets them, or
they stay qualitative.

## R4-LOOSE — TEMPORARY OPERATING POINT, 2026-11-08

*The user: "Loosen it temporarily."*

**WHY.** At 80 cases the 2x2 test has 74% power for a 2x lift only if the
detector fires on >=20% of them. At the strict settings it fires on **9%**,
which needs a **3x** lift to be visible at all. Abstention is free when
candidates are abundant; here the 34-day IB tick-retention window caps how many
cases can ever exist, so every abstention costs power that cannot be replaced.
R4b (abstain whenever unsure) is therefore in direct tension with the sample
size, and for the tuning pass the sample size wins.

**CALIBRATED ON COVERAGE ALONE.** The 20% target is a label-free property of
the pool. No outcome was consulted in choosing these numbers - that would be
fitting ([[feedback-sweet-spot-is-guaranteed]]).

```
  clause        strict      LOOSE     coverage on 100 collected cases
  b LARGE        20x          5x      20x/2.0x -> 9%
  c DOMINANT     2.0x        0.5x     10x/1.0x -> 14%
  h SHARE        0.30        0.30     5x /0.5x -> 20%   <- chosen
  g SURVIVES     0.70        0.70     3x /0.5x -> 21%
```

Set by environment: `SPOOR_LARGE`, `SPOOR_DOM`, `SPOOR_SHARE`, `SPOOR_SURV`.
Defaults in `detect.py` remain the STRICT values.

**WHAT THE LOOSENING COSTS, stated plainly.** DOMINANT at 0.5x does not merely
relax the clause, it INVERTS its meaning. At 2.0x it required the call order to
be twice the largest opposing put - the call side had to dominate. At 0.5x it
only asks that the call not be less than half the put, so a case with heavy
simultaneous put activity now qualifies. That is a weakening of the thesis
itself, not a parameter tweak.

**RESTORE THE STRICT VALUES BEFORE ANY ECONOMIC CLAIM.** A precision figure
measured at the loose operating point describes a different detector from the
one that would be traded.

## R4b — ABSTAIN WHENEVER UNSURE

*The user: "Obviously, if you are not sure, say UNKNOWN, it's better than being
wrong."* Abstention costs coverage, which is cheap — candidates vastly exceed
capital. A wrong call costs the debit and corrupts the measurement. Scored as
coverage, never as a miss.

In the 15-case test I labelled 11 of 13 (85% coverage) and scored below the
baseline. Fewer, firmer calls would have scored better: dropping KEYS on its own
stated objection alone would have taken the call wing to 6/6.

## R5 — A SELF-RAISED STRUCTURAL OBJECTION DISQUALIFIES

KEYS was the only wrong UP call, and the objection was already in my own notes
before scoring: buying into a 15% decline, activity tapering before the event.
I discounted confidence instead of abstaining. **Honouring it would have made
the call wing 6/6.** A structural objection is not a confidence adjustment; it
is a disqualification.

One named disqualifier from that case:
- activity PEAKED more than 2 sessions before the anchor and tapered into it

**The other one is DELETED.** I had listed "the buying went INTO a sustained
adverse move (dip speculation, not foresight)" as a disqualifier. Same error as
the retracted R11 candidate: prior drift carries no information about what a
buyer knows. If they are buying, they are buying.

## R6 — NEVER USE PREMIUM-WEIGHTED WING RATIOS

46% on 13 cases, below chance, below always-UP. A strangle adds premium to both
wings while expressing no view, so a premium ratio measures how much STRUCTURE
traded. This is probably the whole of
[[option-dollars-are-magnitude-not-direction]]. Count and classify ORDERS;
never weight wings by premium.

## R7 — SCREEN ON CUMULATIVE DRIFT, NOT JUST SINGLE SESSIONS

KEYS passed a dormancy filter requiring no session above 5% while falling 14.7%
over eight sessions. Add: reject if the baseline span drifted more than ~8-10%
in either direction.

## R8 — WHEN QUOTES ARRIVE, THE FIRST TEST IS THE INVERSION

If APG's 2500-lot 40P and BTSG's two put sweeps were SOLD rather than bought,
those cases were correctly bullish and the rule becomes **"large puts SOLD ->
UP"**, converting 3 errors into 3 hits. Score that before anything else.

Record side as DISTANCE FROM THE QUOTE as a fraction of the spread, not as a
three-way label — a negotiated block printed through the offer is urgency
despite discretion, and a binary label cannot show that
([[quote-at-the-trade]]).

## R9 — EXECUTION SIGNATURES ARE DESCRIPTIVE UNTIL TESTED

Observed and worth measuring, used in no rule yet:
- **identical repeated clips** — GPN: seven 200-lot clips in ten minutes
  (correct UP, 80% confidence, the strongest footprint in the set)
- **timed drip** — HXL: 4,4,4,4,4,3,5 at ~15s intervals
- **multi-venue sweep** — 17-19 venues in one instant
- **condition codes** `e` and `p` on several of the largest blocks. Decode
  against the OPRA spec before using; unusual trades plausibly attract unusual
  codes by construction.

---

## What this predicts, so it can fail

### A disclosure about the sealed 96, and a problem with it

When `HOLDOUT_sealed.json` was created I printed its MARGIN TOTALS only — 96
cases, 26 DOWN / 70 UP, 73% majority — and no names, dates or per-case gaps.
That was deliberate: a precision figure is uninterpretable without the base
rate beside it.

**But the user is right that this is a real contamination channel.** Knowing the
holdout is 73% UP gives me an incentive to call UP, inflating apparent precision
with no skill involved. R2 already points me at the call wing, which makes it
worse, not better.

**Fix: score a BALANCED draw from the holdout**, equal DOWN and UP, where the
base rate is 50% by construction and tilting to either wing gains nothing. The
26 DOWN cases cap that at 26+26 = 52 cases, which is adequate. The remaining 44
UP cases stay sealed and unused.

On that balanced 52 (majority class 50% by construction):

- R1-R4 fire only on call-side cases, so coverage should be LOW and skewed to UP
- precision on fires should exceed 73%, or the rule adds nothing over
  always-UP
- wing weight scored on the same cases should again land near or below chance
- if R8's inversion holds, a put-sold rule should fire on some of the 26 DOWN
  cases with precision above the 27% base rate

**The honest prior: none of this is established.** 7 of 11 has a 95% interval
of about [31%, 89%], and the call-wing result is 6 of 7. These rules are a
hypothesis shaped by one night's errors, not a finding.

---

## R10 — FORWARD COLLECTION: 10 SESSIONS BACK

*The user, 2026-11-07: "Going forwards, after the gap we need to look 10
sessions back."*

Batch 1 (the rehearsal) uses **6** pre-anchor sessions; the forward collector
uses **10**. Affordable forward because there is no retention pressure and only
~10 cases a night: ~1,000 option requests per case, ~35-40 min, ~6-7 h overnight.

**CONSEQUENCE, so it is not forgotten:** batch 1 and the forward set are NOT
directly comparable on anything span-dependent — order counts per case, premium
totals, "activity peaked on span N", the ramp. Any measure that counts across
the span must be normalised per session before the two sets are pooled, or they
must not be pooled.

## Why forward collection is the real test, and this batch is a rehearsal

Batch 1: 48 gapped cases on **11 distinct dates**, DOWN arm 13 cases on 7 dates.
Effective n for direction is roughly the number of dates, so ~7-11. It cannot
confirm anything ([[sector-clusters-one-name]]).

This is structural, not a draw problem: option tick depth is ~34 days, so the
whole retrospective window is ~22 trading sessions and gapped events bunch on
earnings dates inside it. **Retrospective tick testing can never have good date
diversity.**

Forward collection, at ~5 qualifying gapped cases per session:

```
  6 days     ~30 cases    6 dates
  1 month   ~100 cases   ~22 dates
  3 months  ~300 cases   ~65 dates
```

It also fixes every confound hit during the rehearsal:
- **no retention pressure** — pull the tape the morning after, one day old
- **FLAT arm matched on DATE** — impossible retrospectively, since late October
  2026 had ZERO names flat enough to qualify on Oct 28/29/30
- **genuinely blind** — tapes read before anyone has scored them

Two variants. REACTIVE: each morning pull the 10 prior sessions for yesterday's
qualifying gappers plus a date-matched set of non-gappers. PROACTIVE: pull tapes
for a watchlist BEFORE the event, call it, and wait — the only version that
tests what would actually be deployed.

---

## R11 — WHAT THE STOCK TAPE IS AND IS NOT GOOD FOR

*The user, 2026-11-07: "in your selection make use of stock prices also in a
meaningful way if possible."* Two uses tested on the 15 scored calls. One fails,
one is a candidate.

### FAILS — option/stock divergence does not select direction

```
  DIVERGENCE = (option premium late/early) / (stock $volume late/early)

  calls I got RIGHT (n=7):  median  2.1x
  calls I got WRONG (n=4):  median  4.1x        <- wrong calls scored HIGHER
```

**Using it as a filter would have made things worse.** APG, the single largest
error, has the highest divergence in the set at **352x** — a filter ranking on
divergence would have promoted my worst call to the top.

This is consistent with what was already recorded and I failed to apply: the
within-case ramp is an EVENT-DETECTION measure, not a direction measure
([[spoor-within-case-ramp]], [[ramp-is-already-priced]]). It says something is
coming and never which way.

**One exception kept:** KEYS had the LOWEST divergence, 0.2x — option activity
actually FELL relative to stock volume — and KEYS was the only wrong UP call. A
low-divergence FLOOR may screen out cases where nothing option-specific is
happening. One observation, not a rule.

### RETRACTED — "do not call UP into a stock downtrend"

Proposed, then withdrawn the same hour. **The user: "The idea must be logical,
I don't see the logic here." Correct — there is none, and the mechanism that
does exist runs the OPPOSITE way.**

**The user, correcting my correction: "'more suspicious' - I don't believe in
that. If they are buying, they are buying. Period."**

Right, and I had replaced one story with another in the same breath as
announcing a mechanism-first discipline. I first said buying into weakness is
less suspicious, then said it is MORE suspicious because they are buying cheap.
Both are inventions.

**Prior drift is simply IRRELEVANT.** The evidence is the purchase: somebody
bought size, outright, cheap, in a hurry. What the stock did in the preceding
sessions says nothing about what that buyer knows, in either direction. Do not
weight it, do not penalise it, do not credit it.

The data shows the ambiguity directly:

```
  KEYS   stock slid 15%,     heavy call buying,  then fell further  -8.8%
  FDXF   stock slid 110->104, heavy call buying,  then rose        +14.7%
```

Same setup, opposite outcomes. Drift alone distinguishes nothing. The 83% vs
40% separation I quoted was the UP/DOWN asymmetry restated, and what remained
after controlling for it was one case.

**It was a rule fitted to the error I had just made** — the failure mode
recorded in [[feedback-sweet-spot-is-guaranteed]].

### THE DISCIPLINE THIS ADDS — a rule needs a MECHANISM, not a separation

A separation on 15 cases is worth nothing without an account of WHY the
behaviour would occur. Every surviving rule has one; the retracted one did not:

```
  buy cheap OTM            max contracts per dollar on a move of known size
  outright over spread     payoff scales with the move; a spread caps it
  put size is hedging      institutional long books need constant protection
  sweeps mean urgency      paying the spread everywhere buys immediacy, which
                           matters only if you know the DATE
  repeated identical clips an algorithm working a parent order too big for one
                           print
  divergence               option-specific positioning rather than general
                           interest - mechanism real, but measured it detects
                           EVENTS not direction
  drift agreement          NONE. prior drift is IRRELEVANT to what a buyer
                           knows. RETRACTED.
```

**Order of operations from now on: state the mechanism first, then test it.** A
pattern found first and explained afterwards is a story, and this project has
already generated several.

### Still untested uses of the stock tape

- stock move in the minutes around a QUALIFYING order specifically, rather than
  case-wide (the print->stock->print isolation control from
  [[option-flow-is-reactive]])
- whether the qualifying order prints during a stock volume spike or into
  silence
- time-of-day: whether informed orders avoid the close

---

## R12 — DEALER HEDGE DIRECTION: TESTED, DROPPED

*The user, 2026-11-07: "Dealer's hedging may move the stock on size, maybe."*
A real mechanism, properly derived, feasibility confirmed, and it does not work.
Dropped 2026-11-07.

### The mechanism, which is sound

```
  customer BUYS a call   -> dealer short call, short delta -> BUYS stock  -> firms
  customer WRITES a call -> dealer SELLS stock                            -> sags
  customer BUYS a put    -> dealer short put, long delta   -> SELLS stock -> sags
  customer WRITES a put  -> dealer BUYS stock                             -> firms
```

Its value would have been **direction without quotes**.

### Feasibility: confirmed

Hedge size against the stock's normal 5-minute volume, on the orders the
selector actually fires on:

```
  APG  40P   2500 lots  112,500 sh   2.84x a normal 5-min bar
  TXT  78C    626 lots   31,300 sh   2.49x
  GPN  95C   1682 lots   42,050 sh   2.49x
  HAS 100C   1000 lots   50,000 sh   1.68x
  FDXF 120C   632 lots   15,800 sh   1.41x
  ... small orders 0.11x - 0.64x, undetectable
```

6 of 12 imply a hedge of one or more normal 5-minute bars. On APG, GPN and TXT
the hedge is roughly HALF the volume in the measurement window. So the thing is
big enough to see.

### Result: 1 of 8

```
  APG   bought puts  -> DOWN     actual UP     no
  HAS   bought calls -> UP       actual UP     YES
  GPN   wrote calls  -> DOWN     actual UP     no
  TXT   wrote calls  -> DOWN     actual UP     no
  FDXF  wrote calls  -> DOWN     actual UP     no
  RMD   wrote puts   -> UP       actual DOWN   no
  BTSG  bought puts  -> DOWN     actual UP     no
  KEYS  bought calls -> UP       actual DOWN   no
```

**Inverting gives 7 of 8. NOT ADOPTED** — there is no mechanism for an
inversion, and fitting a sign to eight observations because it works is exactly
the error made with the drift rule the same hour. n=8, p約0.07 either way.

### Three candidate explanations, only one of which is checkable now

1. **Desks don't hedge in that window** — they net across a book, hedge on a
   schedule, or lay off with another dealer in the options market. Then there is
   nothing to find.
2. **The window is swamped** — even at half the volume, 15 minutes of ordinary
   flow moves the price more than one absorption does.
3. **The orders are not what I think** — if a supposed outright block is really
   an undetected package leg, or a CLOSING rather than opening trade, the delta
   sign is wrong. Open interest on the following session distinguishes opening
   from closing, and a closing trade reverses the hedge direction entirely.

Dropped for now at the user's direction. If revisited, check (3) first: it is
the only one answerable with data in hand, and it is the only one that would
rescue the mechanism rather than bury it.

---

### RE-TESTED 2026-11-08 — *the user: "Also dealer hedging"* — VOLUME SUGGESTIVE, SIGN STILL NULL

Two things had changed since the drop, so it was worth one more pass.

**The 2026-11-07 test aimed at the wrong target.** It predicted the EVENT
direction from the hedge ("wrote calls -> DOWN"), which chains two steps. A
hedge footprint can only reveal what the AGGRESSOR DID. That is the useful
question anyway and it is separately checkable.

**R12's own recommended fix became available.** Its explanation (3) was "the
orders are not what I think - a package leg, or a closing trade." Condition
codes now give leg type directly and clauses f/j give opening-versus-transfer,
so both are now excluded by construction.

#### Step 1 — is there a footprint at all? Volume only, no side needed.

1,707 large outright opening OTM call orders, collapsed to one observation per
(sym, anchor, MINUTE) because four orders in one instant are one observation.
Stock volume in the 5 minutes after the print, as a percentile of that SAME
SESSION's other eligible minutes - which holds name, day and liquidity fixed.

```
  hedge >= 1 normal 5-min stock bar     n=16   81st percentile
  hedge <  1 bar  (too small to see)  n=1091   54th percentile
  cluster-bootstrap 95% CI on the difference:  [-7, +42] points
```

**The CI includes zero. Not established.** 3.3% of resamples at or below zero.
Window-edge artefacts were checked and excluded: all 16 have complete 5-minute
windows on both sides and none is within 15 minutes of the open or close.

Coherent but unadopted: the misses all had the stock ALREADY MOVING before the
print (before >= 1.0 normal -> 40th percentile; quiet before -> 91st). That is
the reactive-flow case of option-flow-is-reactive. Splitting on it would be
fitting 16 points.

#### Step 2 — the SIGN, which is the part that would have made a disqualifier

Volume says the dealer traded. Price says which way. Stock's 5-minute move,
z-scored against the same session's other minutes:

```
  mean z                                      -0.377   (n=14)
  reads as BOUGHT (z>0)                        6 of 14
  cluster-bootstrap 95% CI on the mean z   [-1.36, +0.73]
  agrees with "went UP >= 3%"                  7 of 14
  always-guess-majority on the same 14          9 of 14
```

**Worse than guessing the majority.** BRZE gapped +51.7% and reads as WROTE;
HAL reads as WROTE. R12 STANDS: no hedge-derived disqualifier.

#### The one variant not yet tried

A 5-minute window may simply be swamped - R12's explanation (2). The untried
version is TICK-level stock data in a 30-60 second window, where one absorption
is a far larger share of total flow. Only batch1_stock.csv holds true stock
ticks; p1-p4 are 1-minute bars. Not a reason to believe the mechanism, just the
only measurement left.

---

## R13 — WORK THE UP SIDE. DOWN STAYS OPEN, PARKED ON POWER.

*The user, 2026-11-07: "I wouldn't discard DOWN just now. But I don't mind if
we concentrate on UP."*

### Why UP is workable now

Two independent mechanisms both favour it:

**1. The informed population is larger.** Positive events are CONSTRUCTED — an
acquisition involves bankers, lawyers, accountants, two managements, boards,
financing partners; a major customer win involves sales plus procurement on the
other side. Dozens of people holding material non-public information for weeks.
Negative events are often known to a CFO and a handful of others, who face the
most obvious insider-trading exposure imaginable if they trade it.

**2. The noise sits on the opposite side of the wing from the signal.**

```
  call wing   noise is in SELLING  (covered-call writing, a huge program)
              -> informed BUYING stands out against it
  put wing    noise is in BUYING   (protective puts, ~100% of float is long)
              -> informed buying is camouflaged by a population doing the
                 identical thing in larger size
```

Short interest is typically 3-5% of float, so call-hedging demand is smaller
than put-hedging demand by an order of magnitude.

Measured in the rehearsal: UP calls 6/7, DOWN calls 1/4.

### What the UP line needs, and it is NOT more direction accuracy

86% direction accuracy among cases that already gapped is not tradeable. In
deployment the rule fires on candidates and most will not move. The binding
quantity is **P(big up move | the rule fires)**, which is what the FLAT arm
measures.

Payoff from the rehearsal's actual trades:

```
  GPN   95C  14.2% OTM   $1.75 -> ~$4-6    ~2.5-3x
  FDXF 120C  12.0% OTM   $2.06 -> ~$8-9    ~4x
  TXT   78C   0.6% OTM   $2.44 -> ~$10     ~4x
```

At ~3.5x on winners, **breakeven is a ~29% hit rate** — roughly 3 fires in 10
must produce a real up gap. That single number decides whether UP-only is a
strategy or a well-behaved statistic.

### DOWN: what is actually established, and what is not

**NOT ESTABLISHED: "no edge on the put side."** Every DOWN test in this project
ran on 13-50 down cases. At the ~8% spoor rate measured in
[[spoor-premise-is-small]], such samples contain ONE TO FOUR spoors. They never
had the power to detect anything, so the nulls are unmeasurable, not negative.

```
  DOWN cases in sample     spoors expected at 8%
  26 (holdout down arm)         ~2        undetectable by any method
  48                            ~4        undetectable
  300                          ~24        detectable
```

At 27% of qualifying gapped cases being down, ~1.4 per session, 300 down events
is ~210 sessions ≈ **ten months of forward collection.**

**The one cheap DOWN test worth running now: the QUOTE PASS**, because it
distinguishes the two competing explanations rather than just signing trades:

```
  CAMOUFLAGE  the spoor is there, drowned in protective buying
              -> conditioning on put-lifted-at-the-offer, cheap, OTM, no
                 collar, episodic SHOULD reveal signal
  SCARCITY    few people know bad news and they dare not trade it
              -> that conditioning reveals NOTHING, because nothing is under it
```

If the conditioning shows nothing on the cases in hand, stop spending analysis
effort on DOWN and simply accumulate.

**One place scarcity weakens:** a FAILED deal, a lost major customer or a trial
failure all have the same large constructed participant base as their positive
counterparts. If a DOWN spoor exists anywhere it should concentrate there — not
in earnings misses, which is the only segment tested at scale.

---

## R14 — DETECTION AND EXECUTION ARE DIFFERENT OPTIMISATIONS

*The user, 2026-11-07, on "read far-OTM cheapness as their footprint, buy
nearer the money ourselves": "I like that."*

**Read far-OTM cheapness as THEIR footprint. Buy nearer the money OURSELVES.**

These are not in conflict because the two parties solve different problems:

```
  THEY know the size and the date      -> maximise leverage per dollar
                                       -> cheapest strike the move will clear
                                       -> FAR OTM
                                       -> their miss case DOES NOT EXIST

  WE know only that something may come -> must survive being WRONG
                                       -> ~half the expected move OTM
                                       -> NEARER THE MONEY
                                       -> our miss case is MOST of our trades
```

**The informed trader optimises for being right. We must optimise for being
wrong.** At a base rate of 11.3% for UP10, lifted to perhaps 20-30%, we are
wrong two times in three. A far-OTM call decays to nothing when the stock sits
still; a near-money call retains most of its value. That recovery term is worth
more to us than extra leverage, and worth nothing to them.

Confirmed in the rehearsal's own prices — the nearer strike paid MORE on a
comparable move:

```
  GPN   14.2% OTM   +13.2%   ~2.5-3x     far strike barely cleared
  TXT    0.6% OTM   +11.7%   ~4x         near strike fully in the money
```

And it matches the measured optimum of ~half the expected move
([[otm-strike-choice]]: ~8% OTM for a ~16% expected move; past 16% OTM you
cannot exit when wrong).

**Consequence for R4(e):** the cheapness clause is a DETECTION criterion only.
It says what to look for in their order. It must never be applied to our own
strike selection, which is a separate calculation driven by expected move size
and by what a miss recovers.

---

## R15 — SCREEN ON MARKET DIRECTION, NOT ON HOW BUSY THE DAY WAS

*The user, 2026-11-07: "sympathy moves, not spoors 100%" — then "Just last week
earnings what was the breakdown?" which exposed that my first version of this
rule measured the wrong thing.*

### First version, WRONG: "reject if >= 25 names gapped >= 10% that date"

That cannot tell a market selloff from a busy earnings Wednesday. Oct 29 2026
carried **206 earnings reactions** in one session; of course dozens of names
gapped. The count is a calendar artefact.

### The right test: DIRECTION SPLIT plus the MARKET MEDIAN

```
  date        n>=10%  down share  market median   verdict
  2026-10-30     113      73%        -1.35%       SELLOFF
  2026-10-14      69      84%        -1.25%       SELLOFF
  2026-10-16      63      83%        -1.09%       SELLOFF
  2026-10-22     115      78%        +0.03%       down-tilted, market FLAT
  2026-10-28      43      42%        +0.22%       just busy
  2026-10-29      42      43%        +0.54%       just busy
```

Oct 28 and 29 had 42-43 big movers split almost evenly, with the market UP.
That is many independent events — exactly the population we want. The raw-count
clause would have discarded them for nothing.

**CLAUSE: reject a case when the session's MARKET MEDIAN move is below about
-1% AND the big-mover direction split is >= 70% one way.** A selloff is a
correlated directional move; a name falling inside one is falling with the
market. Dispersion with a flat market is not.

### Batch 1's DOWN arm, re-read with the correct test

```
  genuine selloff sympathy   AVGO DT (Oct30)  ENPH LAZ (Oct14)  UAL (Oct16)   5
  ambiguous - sector not market   WBI CSTM GTX ITT (Oct22, 78% down, mkt flat) 4
  probably fine                   GRMN DAN (Oct28)  DASH  MLKN                4
```

**5 of 13 contaminated, not the 9 of 13 I first reported, and 4 usable rather
than 1.** I overstated the damage by counting busy days as selloffs.

### What still stands

The DOWN arm remains too small to test (13 cases, ~1 spoor at an 8% rate) and
the UP arm is the active line. But the screen defect is narrower than I claimed
and the fix is a different measurement, not a stricter one.

### Last week, for the record (2026-10-26..30, 538 earnings reactions)

```
  UP5  22.9%   DOWN5  18.4%   FLAT5  58.7%   u/d 1.24
  UP10 11.2%   DOWN10  8.7%   FLAT10 80.1%   u/d 1.28    median +0.44%
```
UP10 at 11.2% matches the four-year average of 11.3% almost exactly, and the
week was UP-tilted despite containing two selloff sessions. The prior week
(Oct 19-23, 219 reactions) ran UP10 5.0% / DOWN10 3.7% / FLAT10 91.3% — half
the big-move rate, because far fewer companies reported.


---

## R16 — SPLIT THE SELECTOR IN TWO: EVENT GATE, THEN DIRECTION GATE

*Proposed 2026-11-07 after running R4 mechanically on the 15 and finding it
fired on a $3,000 order in an $11,000 case. The user: "think what was wrong in
this exercise and propose rules modifications. Also consider dOI and dV."*

### What was wrong

```
  1  THE SAMPLE COULD NOT ANSWER THE QUESTION. No FLAT cases, so the UP10 base
     rate was 47% not 11.3%. The 15 can test DIRECTION GIVEN A GAP and nothing
     else. The 60% precision I reported is ~4x inflated for deployment.
  2  R4 CONFLATES TWO JOBS. All eight clauses are direction clauses. Nothing
     asks whether anything will happen. That is why ZWS fired.
  3  RELATIVE-ONLY SIZING ADMITS TRIVIAL ORDERS. ZWS's 40 lots were 20x its
     case median because the case was noise.
  4  INVENTED THRESHOLDS DID REAL WORK. HAS - the strongest footprint in the
     rehearsal, a 1000-lot $425k block - was rejected at 4.3% of spot against
     a 4.0% bar invented an hour earlier. PNR was rejected as "not dominant"
     for having size on BOTH wings, which may be information.
```

### The structure that fixes it

```
  hit rate  =  P(move | fire)   x   P(direction | move)
               ^^^^^^^^^^^^^^       ^^^^^^^^^^^^^^^^^^^
               GATE 1: EVENT        GATE 2: DIRECTION
               never measured       R4's current clauses
```

**GATE 1 — EVENT. Is anything coming at all?** Case level, direction-blind.
```
  dV        case option premium/volume vs ITS OWN baseline span. This is the
            within-case ramp - the one existence result that survived activity
            matching ([[spoor-within-case-ramp]]). It detects that something is
            coming and says NOTHING about which way, which is exactly the right
            division of labour. ENPH's contract ran 12.7x its median day; ZWS
            ran nothing.
  READABLE  the CASE must have enough activity to be read at all. An absolute
            case-level floor, NOT an order-level dollar floor - the distinction
            matters, because order-level floors penalise thin chains where an
            informed actor is most visible, while a case-level floor only
            excludes cases that are pure noise. ZWS: $11k total, median order 2.
```

**GATE 2 — DIRECTION. Which way?** Order level, R4's clauses a-h, plus:
```
  dOI chain net call OI build vs net put OI build across the whole chain over
            the span. OI rises ONLY when positions are opened, so this is
            directional evidence needing NO quote. Caveat: chain-level OI
            accumulation tested flat on BARS (LR ~1.1 over 24 settings,
            [[oi-accumulation-no-edge]]) - but that was unattached to any
            identified order. Attached to one, it is a different measure.
```

### Threshold handling, changed

**Stop using invented hard cutoffs.** Replace with WITHIN-BATCH PERCENTILE
RANKS: rank every case on each measure across the batch, fire on the top decile
of the joint rank. That removes the arbitrary bar and makes coverage an explicit
choice rather than an accident of where I happened to put 4.0%.

Clause (c) DOMINANT is suspended pending evidence. PNR had a 210-lot call and a
comparable put; calling that disqualifying assumes a one-sided actor, which is
an assumption, not an observation.

### What this predicts, so it can fail

On batch 1: gate 1 should stay silent on most of the 48 FLAT cases and fire on
most gapped ones, REGARDLESS of direction. If it does not separate FLAT from
gapped, the event term is undetectable and the UP10 line is finished whatever
direction accuracy we have. **That is the single most informative measurement
available, and it does not need the direction work at all.**

---

## R17 — DOWN10 REVISIT, 2026-11-08: three ideas, two tested null, one untried

*A quick revisit at the user's request while DOWN10 stays parked. Logged so none
of it gets rediscovered.*

All three are hedger-EXCLUSION ideas, not bear-detection ideas. They can only
raise precision by removing contamination, which costs recall on a side that
already has ~1 spoor per 13 cases.

### 1. EXPIRY CHOICE — TESTED, NULL

Mechanism: a bear needs the first expiry SPANNING the event (minimum time
premium for the coverage required); a hedger picks by their own holding period,
which is uncorrelated with the reporting date.

**The user: "two expiries after the event should be enough really" — correct,
and I wrongly called this untestable first.** Two post-event expiries ARE the
comparison.

```
  cross-sectional, put premium share in the NEARER expiry
    DOWN (n=5)  75%      UP10 (n=7)  79%          no separation

  within-case shift, early sessions -> last two before the anchor
    DOWN (n=5)  -7 pt    UP10 (n=7)  +12 pt       wrong sign, and
    individual values span -82 to +78             variance swamps it
```

Underpowered, not untestable. 5 DOWN cases cannot answer it either way.

### 2. COLLARS — classification WORKS, adds nothing to UP10

A collar is built near zero cost and buys protection NEAR spot while selling
upside FAR away, so it is asymmetric. A strangle is roughly symmetric. Both
measurable without quotes:

```
  pair                asym   prem ratio   shape
  FFIV 420P/540C      1.99       1.29     COLLAR-shaped
  LH   320P/360C      4.09       4.41     COLLAR-shaped
  FFIV 410P/500C      1.31       1.13     strangle-shaped
  LH   290P/360C      0.85       0.71     strangle-shaped
  PNR  48P/62C x2     0.95,1.27  1.06,2.54 strangle-shaped
```

LH's instant is three legs (290P, 320P, 360C) — a put spread financed by selling
a call, the cheap form of a collar, and the asymmetry measure picks the right
pair.

**But R4 already discards every package leg wholesale**, so a collar and a
strangle are treated identically on the UP10 line. The classification only earns
its keep when the question is "is this put buyer a hedger?" Keep for DOWN10.

### 3. ROLL EXCLUSION — UNTRIED, and the cheapest of the three

A hedger maintaining protection ROLLS: closes the near put, opens a further one.
That appears as a close in one expiry paired with an open in another, similar
size, often the same session. Detectable with the two expiries already
collected, using per-expiry dOI. Any put open paired with a put close in a
different expiry is a roll and carries no view.

**This is where to start when DOWN10 comes off the park.**

## R19 — THE FULL-TAPE SCAN, 2026-11-08: what reading every case trade by trade gave

*The user: "We need to look at the entire tape and look for spoors, how many
times I told you that" / "Case by case and trade by trade not averaging
blindly" / "Largest may not be the tells. Meaningful in size and strike" /
"start with opened calls that eventually won a lot of x ... sniper calls" /
"of course, only label" / "The absence of those in FLATS will help a lot also"
/ "remember far OTM vs OTM depends on a underlying at the time".*

Every earlier pass narrowed BEFORE looking: $5k floor, OTM only, calls only,
outright only, OI-opening only. This one builds the per-session order sequence
for EVERY contract that prints and reads the cases one at a time.

```
  prints                120,367      CONTRACTS      2,750
  ORDERS                 79,785      CASES            145
  contracts printing on >=3 sessions   708, across 86 cases, 38,358 orders
```

### The detector throws the time dimension away

Its only temporal content is clause g (the contract's OI path reduced to
anchor/peak) and R5 (per-session premium POOLED ACROSS ALL CONTRACTS, asking
only whether the busiest session was among the last three). It finds one
qualifying order ANYWHERE in the span and fires. The sequence is never read.

### THE PICK WAS WRONG TWICE, both caught by the user

1. **"Largest order" is not the tell.** Ranking by premium returns deep-ITM
   calls (a stock substitute: no leverage, no information) and large
   institutional puts (hedges). Repicked on an OTM call in the band where
   leverage is real, sized against THAT CONTRACT's own baseline.
2. **Ranking by own-multiple with first-appearance = infinity** selects the
   EARLIEST session in every case, the opposite of an approach to the anchor.
   AXGN's tell is 2,062 lots on T-1; that ranking returned 45 lots on T-6.

### SNIPER CALLS — the labelling device, and why it does not scale

Label = realised multiple from REAL option closes (`oi_exact.close`), never a
model. Hindsight labels, never a feature.

```
  OTM call orders >= $25,000 with a real anchor close:  627 across 58 cases
    >= 5x                  4 orders    3 cases    $242k
    2-5x                 277 orders   21 cases    $20.0M
    1-2x                 136 orders   26 cases    $10.6M
    < 0.5x (lost most)   121 orders    8 cases     $8.3M
```

**Of the 20 cases gapping >= +10%, ONE has a $25k+ OTM call that made 5x.**
Without the floor the 5x set is penny options: $0.01 paid on 3 lots returning
90x, i.e. $3 of premium. The label needs a size floor or it is a lottery ticket
(deep-otm-put-side-is-known).

The geometry is the whole story: BRZE's 16.4x was +15% OTM paid at $0.80. Real
money sits at +3..7% OTM where the payoff is ~2.5x. So "we just need that 1"
depends entirely on WHICH one:

```
  payoff  2.5x  (median winner in a >=+10% case)  -> break-even precision 39.5%
  payoff  8.2x  (ramp-payoff-and-breakeven)       -> 12.2%
  payoff 16.4x  (BRZE, the best in the tape)      ->  6.1%
```

Copying every $25k+ OTM call: mean multiple **1.811x, CI [0.98, 2.41]** on this
pool - but the pool is ENRICHED (UP10 is 34% of it against a true 11%, DOWN10
2% against 11%). **Reweighted to the true earnings base rates it is 1.180x**,
before spread.

### "ABSENCE IN THE FLATS" IS CIRCULAR AS STATED, and the non-circular version fails

A flat stock CANNOT make a call 5x, so zero snipers in flats is arithmetic. The
non-circular version is an ENTRY property: far-OTM call SIZE. It fails.

```
  band sweep, 72 bands, activity-matched arm, 400 label shuffles
    best REAL band       0-30% OTM   +23.5 pts   p = 0.035
    null best band       median +8.6   95th +20.8   max +46.0
    the 10-25% band I PRE-SPECIFIED  +9.6 pts   p = 0.364
```

The band was chosen after seeing BRZE at +15% OTM and it does not clear its own
ceiling. The band that does is 0-30% - which is "OTM calls", not "far OTM
calls" - and its top ten bands are all 0-x for every x >= 25 at an IDENTICAL
+23.5, so the upper bound does nothing.

### AND THAT +23.5 WAS A DENOMINATOR BUG

Numerator excluded packages, denominator included them. Since 0-30% covers
nearly all OTM calls, the measure was 1 MINUS THE PACKAGE SHARE, not moneyness.
Separated properly, with the same denominator in each:

```
                                    UP10-FLAT      UP10-busyFLAT     UP10-DOWN
  outright share of OTM call $    +7.7 [-2.9,16.3]  +23.5 [9.1,52.2]  +4.0 [-9.8,29.3]
  far >=10% share WITHIN outright +13.7 [-0.1,30.6] +8.6 [-3.6,28.9]  +6.7 [-18.9,27.0]
```

Five of six CIs include zero; the sixth is an activity-matched n=25 found by a
six-way search. **NOTHING HERE IS ESTABLISHED.** UP10 minus DOWN includes zero
on both measures, so no direction either.

### Two checks that came back CLEAN

- **Moneyness is from spot at the trade.** 120,619 of 120,619 rows agree with
  `100*(strike/spot_at_trade-1)`, no missing spot, worst disagreement 0.03 pts.
  (The user raised this; it is the 5th time - feedback-spot-at-the-time.)
- **Strike migration is not a confound.** A fixed strike moves between
  moneyness buckets if the underlying drifts, and that drift could correlate
  with the outcome. It does not: UP10 minus FLAT pre-anchor drift is
  **-0.83 pts, CI [-2.70, +2.16]**.

### THE ONE DURABLE OBSERVATION

In the FLAT cases the OTM call premium is overwhelmingly SPREAD STRUCTURE:
VRSN 95.6% packages, FLR 94.6%, WGS 88.2%, BXP 86.8%, DLR 80.7%, JBHT 75.1%.
Read trade by trade: APG's 2,500x2,500 put spread, AMRX's 1,000-lot code 'i',
ABNB's 170/190 call spread, COHU's run of code 'h'. **The large orders in quiet
cases are LEGS, not BETS.** Clause a removes them by the exchange's own flag,
which is why it is the only clause that has never failed a test.

### THE ROSTER AND THE SEPARATION TEST — *the user: "I just want to see informed make > 500K total" / "Can you separate these informed from flats"*

**THE ROSTER.** Screen, all visible at the trade except the payoff: OTM at the
trade (call before an up gap, put before a down gap), outright by condition
code, >= 100 lots, realised >= 3x on the REAL anchor close, and pre-anchor
drift within +/-3% so the EVENT paid rather than a run they were already riding.

```
  14 trades, 8 cases:  $2,374,706 profit on $677,341 staked = 4.5x
    FDXF +14.7%  4 trades  $238,635 -> $843,747     RSG  +5.0%  1  $36,391 -> $85,536
    TXT  +11.7%  2         $183,365 -> $709,240     KMB  +5.3%  1  $20,770 -> $53,656
    HRI  +22.7%  1         $144,524 -> $354,206     OSPN +27.1% 1  $12,800 -> $40,200
    BRZE +51.7%  1          $30,510 -> $265,550     NKE  +5.3%  3  $10,346 -> $22,571
```

NOT ONE PUT QUALIFIED. The screen allowed puts before down gaps; none passed.
This pool holds only 2 DOWN10 cases, so the put side is UNTESTED here, not
refuted. Entries cluster at T-3/T-4 (9 of 14). Strikes are +1% to +13% OTM -
TXT's biggest winner was +1% OTM, so far-OTM geometry is not the signature.
FDXF and TXT are 65% of the money and both only have outcomes because of the
`broad_gaps.json` fix.

**THE SEPARATION TEST — NOT SEPARABLE, AND THE CEILING SAYS WHY.**

18 deployable features (knowable at the instant of the trade; T-n, OI build and
the payoff excluded as label-only), 14 informed trades / 8 cases against 51
>=100-lot outright OTM call orders / 19 cases in FLAT cases. A perfect
predictor was planted and returns AUC 1.000, so the harness detects a real
signal when one exists.

```
  best REAL feature     fills_in_run   AUC 0.349  (|0.151| from 0.5)
  null best |AUC-0.5|   median 0.244   75th 0.305   95th 0.369   max 0.422
  labels shuffled BY CASE, whole 18-feature search repeated 300x   p = 0.930
```

**The real search did WORSE than the median label shuffle.** This is not
evidence that informed trades resemble flat trades. It is that 8 cases cannot
answer the question: at this n, |AUC-0.5| = 0.244 is a coin-flip coincidence, so
an AUC of 0.74 would be average noise and only ~0.87 could clear.

**WHAT IT WOULD COST.** The ceiling falls as ~1/sqrt(n). Taking the 95th
percentile from 0.369 to 0.10 - where a genuine AUC 0.60 registers - needs
~110 informed cases. At the observed 5.4% rate (8 of 148) that is ~2,000 cases
of tape. Forward-only, because IB holds option ticks ~34-49 days.

Inside the noise floor and therefore NOT a finding, but recorded because it
inverts the shape the session was chasing: `fills_in_run` points the WRONG way
at 0.349 - the informed trades had FEWER fills, single clean prints rather than
BRZE's iceberg.

Code: `informed_roster.py`, `separate.py`, `ride_along.py`, `fillrun.py`,
`snipers.py`, `dollar_winner.py`.

### THE RATE TEST — *the user: "The flats will not see any of good results. but are similar trades are there in proportion of all trades"*

The sharpest framing of the session, and it closes the roster line. A flat case
CANNOT produce a 4x winner, so comparing outcomes was circular. But a flat case
CAN produce a trade that looks identical AT ENTRY. If the shape occurs as the
same FRACTION of trades in flats, it is worthless.

SHAPE, entry-visible only, taken from what the 14 roster trades shared:
outright OTM call, 1-15% OTM against spot AT THAT TRADE, >= 100 lots, >= $20k.

**PER ORDER, THE FLATS HAVE MORE OF THEM.**

```
  shape as a share of ALL orders        UP10 0.401%  FLAT 1.111%  lift 0.36x
  shape as a share of OTM-call orders   UP10 0.768%  FLAT 1.336%  lift 0.57x
```

PER CASE it looked like a signal, and the economics appeared to clear:

```
  case-level fire rate   UP10 52% (17/33)   FLAT 29% (19/65)   +22 pts  CI [+1,+42]
  reweighted to the measured earnings base rates:
    P(fire) 29.8%   P(UP10|fire) 19.5% vs 11.3% base = 1.73x
                    P(up>=3%|fire) 39.9% vs 30.6% base = 1.30x
  break-even precision 12.2%  ->  19.5% CLEARS IT
```

**IT IS ACTIVITY. MATCHED, THE RATES ARE IDENTICAL.**

```
  premium >= the UP10 median        UP10 52% vs FLAT 52%   -1 pts  CI [-28,+26]
  order count >= the UP10 median    UP10 52% vs FLAT 52%   -0 pts  CI [-27,+26]
```

Not attenuated - EQUAL. UP10 cases carry 2.41x the premium and 1.56x the order
count, so they are likelier to contain at least one of anything. Within matched
order-count bands: 0-200 orders gives UP10 13% vs FLAT 15%; 600-2000 gives 75%
vs 100%; only 200-600 looks strong (83% vs 27%) on 12 cases against 15 - one
band of four, i.e. a sweet spot (feedback-sweet-spot-is-guaranteed).

### THE PATTERN OF THE WHOLE DAY

EIGHT shapes were defined and EIGHT were matched by flat cases once busyness was
held fixed: the far-OTM band, the outright share, the fill-run, the
distinct-actor count, strikes touched, the roster shape per order, the roster
shape per case, and the ride-along P&L (drift, which is the same disease in the
time dimension). Add the six markers already recorded in iv-is-the-benchmark and
the trace in spoor-trace-is-busyness.

**OPERATING RULE: no shape may be reported until its arms are matched on case
premium AND case order count.** Unmatched, every one of them looks like a
signal. This is no longer a caution, it is the first step of any shape test.

### ACTIVITY IS A TELL YOU PAY FOR — *the user: "Activity is not a 'tell'?"*

The right pushback: calling activity a confound presumes it is noise, and if it
predicts the outcome then matching it away DISCARDS the edge. Measured directly
rather than cited.

**1. It IS a tell - for the EVENT.** That is exactly why it contaminates every
shape: any shape is likelier to appear in a case where more is happening. In
THIS pool it does not even show for magnitude (total premium AUC 0.579 CI
[0.461,0.696]; earnings-drawn only 0.571 CI [0.370,0.760]; ramp-vs-own-base
0.504 and 0.432) because every case here was DRAWN for having something, so the
activity range is compressed.

**2. It is NOT a tell for direction.** 0.504, consistent with 26+ prior tests.

**3. AND IT IS OVERPRICED.** The decisive economic test - realised move against
the move the chain was IMPLYING at the time, from the near-the-money straddle on
the last pre-anchor session, 89 cases:

```
  median implied move          10.8%
  median realised |gap|         5.3%        ratio 0.44
  cases beating their implied  15 of 89 = 17%

  buy the straddle on every case, hold to the anchor close
    all cases      mean -42.2%   median -55.7%   win 17%
    busiest third  mean -60.7%   median -75.6%   win  7%
```

The busiest third loses MORE, not less. Part of the -42% is the ordinary
variance risk premium (buying vol the session before earnings is a known
loser), but the COMPARISON is what matters: activity does not locate underpriced
events, it locates the most overpriced ones. Consistent with the IV/RV = 2.27x
calibration in put-trade-economics-earnings and with ramp-is-already-priced.

**THIS CORRECTS THE FRAMING OF THE MATCHING RULE.** Matching on activity is not
right because activity is noise. It is right because **activity is the part that
is already priced, and overpriced.** Any edge must live in the residual after it
is removed - and the residual is where direction lives, which is 0.504.

Code: `activity_tell.py`, `activity_priced.py`.

### THE CONTROL ARMS WERE NEVER COMPARABLE — *the user: "Are flats any different from UP10 by construction? Lower IV? Or else?"*

Yes, and in TWO OPPOSITE DIRECTIONS depending on which flats, so neither group
is a clean control. Traced by provenance: UP10 comes from GAP LISTS
(`broad_gaps.json` 34, `broad_gaps_10pct` 28, `ARM18` 18); FLAT comes from
CONTROL DRAWS (`CTRL_matched` 10, `quiet_draw` 2, `random_draw` 1, plus
`PLAY148` rows carrying `ctrl_matched` and the `w17` dormancy screen). FLAT
appears in the gap lists ZERO times, by definition.

```
  arm                     cases   med implied move   med spot   med option $
  UP10, all                  34        15.8%           57.06       600,420
  FLAT, all                  80         9.6%           85.94       171,184
  FLAT, control-drawn        12        19.5%           71.63       677,014
  FLAT, calendar-drawn       26         9.1%          138.89        72,443
  UP10, calendar-drawn        7        14.6%           59.60       612,688
```

**The control-drawn flats OVERSHOT** - matched on price and dollar volume, they
came out BUSIER and HIGHER-IV than the UP10s (19.5% vs 14.6%, ratio 0.75x).
**The calendar-drawn flats UNDERSHOT** - 9.1% IV, and they are much BIGGER
companies: median spot 138.89 against 59.60.

**A COMPANY-SIZE CONFOUND SITS UNDER EVERYTHING.** UP10 cases are SMALLER
stocks carrying MORE option premium. "UP10 vs FLAT" has been partly
"small-cap vs large-cap" in every comparison in this file.

The subset where both arms came off the SAME mechanism (the earnings calendar)
is **7 UP10 against 26 FLAT**; the implied-move difference there is +5.5 pts
CI [-0.9, +7.4], comparable, but at n=7 that CI carries no information.

**THIS QUALIFIES THE "EIGHT SHAPES WERE ALL ACTIVITY" CONCLUSION ABOVE.**
Matching on activity between populations that differ in IV AND company size by
construction does not isolate activity. That the shapes vanish under matching
remains true as an OBSERVATION; what it MEANS is not settled, because the arms
were never comparable.

**WHAT THE NEXT DRAW MUST DO.** One mechanism for both arms - draw every case
off the earnings calendar and let the outcome fall where it falls. Never draw
the treated arm from a gap list and the control from a matched/quiet screen:
that fixes the comparison before any measurement happens. See
`control-arm-not-independent`, which said this and was not applied here.

Code: provenance trace in this session; `activity_tell.py`, `activity_priced.py`.

### THE IV GAP IS THERE ON DAY ONE AND NEVER WIDENS — *the user: "Basically you say that UP10 have higher IV than flats? From the start?"*

Measured per session instead of inferred from the eve alone. Implied move from
the tape's own near-the-money straddle (both legs within 4% of spot AT THAT
TRADE), same construction every session.

```
  implied move     T-6     T-5     T-4     T-3     T-2     T-1
  UP10 (n=21)    18.9%   15.8%   17.1%   16.6%   16.1%   16.1%
  FLAT (n=28)    10.6%   10.2%   10.4%   10.0%    9.7%     9.0%

  FIRST session    UP10 17.10  FLAT 10.21  diff +6.89  CI [+1.37,+10.03] DIFFERENT
  LAST  session    UP10 16.09  FLAT  9.01  diff +7.08  CI [+2.56,+10.95] DIFFERENT
  RATIO last/first UP10  0.97  FLAT  0.93  diff +0.04  CI [-0.06,+0.12]  comparable
```

**~1.8x the implied move on DAY ONE of the span, and the ratio into the anchor
is IDENTICAL.** Both arms decline slightly. There is no IV ramp in either.

So it is a STATIC property of which names were drawn, not anything that
accumulates: UP10 came off gap lists, which selects high-volatility names.

**THIS SUBSUMES THE REST OF R19.** Every UP10-vs-FLAT comparison in this file
was a high-vol population against a low-vol population, measured six sessions
before anything happened. The eight shapes did not fail because shapes do not
work; they failed because the treated arm carried 1.8x the volatility of the
control arm before the clock started, so anything scaling with volatility
separated the arms and anything else did not.

**AND IT SPLITS THE RAMP.** The documented within-case ramp - option premium at
6.5x its own baseline by T-1 (spoor-within-case-ramp) - CANNOT be an IV effect,
because IV is flat across the span here. **That ramp is VOLUME, not PRICE.**
Which is why activity rises while the option does not get more expensive: the
chain set that price a week earlier. Consistent with activity being priced and
overpriced (the straddle section above).

Code: `iv_path.py`.

### A GAP-LOADING BUG THAT INVALIDATED A ROUND OF COUNTS

Gaps were read only from the sealed pools, so 15 forward-collected cases printed
"?" when the outcome was on disk in `broad_gaps.json` (FDXF +14.7%, GPN +16.0%,
LH +8.8%, PNR +12.8%). Every count conditioned on the gap was wrong until fixed.
`feedback-validate-inputs-first`, again.

Code: `scan_tape.py`, `case_by_case.py`, `case_tell.py`, `sniper.py`,
`farsize.py`, `farband_ceiling.py`, `burst.py`.

---

## R20 — THE BALANCED-ARM DESIGN, AND WHAT IT NEEDS

*The user, 2026-11-08: "In this case we need to select high IV and compare UP10
and DOWN10 groups. They shoid be undistinquishable at the time of selection" /
"Without ticks you don't have the OPRA labels, but try" / "And we are back
averaging again... Subtle sppors that's what we need" / "It should not be very
easy to detect spoors. that's what I mean"*

### THE DESIGN IS CORRECT AND IT BALANCES

UP10-vs-FLAT was broken by construction (R19: 1.8x implied move on day ONE,
different draw mechanisms, a company-size confound). UP10-vs-DOWN10 behind a
common IV gate fixes all of it: same segment, same panel draw, same gate on
PRE-anchor data, arms differing ONLY in the direction of the outcome.

Measured on `panel_sched.csv` (2,267 earnings cases; 660 UP, 497 DOWN, 1,110
quiet; imp_volatility on 78.4% of rows; PRE/POST/ANCHOR split):

```
  UNGATED           UP 649 / DOWN 486    option premium $5.42M vs $3.37M
                                         CI [+7.6e4,+3.87e6]  DIFFERENT
  TOP HALF BY IV    UP 319 / DOWN 249    EVERY property's CI straddles zero:
    ATM IV 0.7604 vs 0.7574   premium $7.02M vs $5.98M   volume 25,560 vs 26,120
    spot 32.81 vs 36.07       ask share 0.5012 vs 0.4969   clip 3 vs 3
```

**The first properly-constructed arm comparison in this file.** 319 vs 249 is
real power - compare the 8 vs 19 that R19's separation test had.

### AND ON THOSE ARMS, DIRECTION IS ABSENT

```
  8 signed-flow features, TRAIN 209 UP / 138 DOWN
    every feature within 0.012 of 0.5; best askshare_build_put 0.480
    null best |AUC-0.5| median 0.050  95th 0.086   real 0.020   p = 0.987
  SEALED 2026 holdout, scored once                             AUC 0.497
```

The noise floor was 0.050, so this test could have seen 0.09 and up. It saw
0.020. Not weak - absent.

### CONCENTRATION: NULL, AND THE HOLDOUT INVERTED

The user's idea that informed money clusters on the strikes it means, while
guessers spread across the chain. Scale-free by construction, so immune to the
activity confound that killed the eight shapes in R19. 24 measures (HHI, top1,
top3, n80, entropy, premium-weighted moneyness spread, on premium and on the OI
build, per wing):

```
  best TRAIN  top1_build_put 0.572   null median best 0.057   p = 0.256
  SEALED 2026 holdout, scored once                            AUC 0.481
```

All 24 point the same way, which is internal consistency rather than
independent evidence - they measure one thing on one dataset.

### A RARE STRICT DETECTOR IS STILL ONLY A MAGNITUDE DETECTOR

*"It should not be very easy to detect spoors"* - the minority requirement. A
population AUC asks whether a number differs ON AVERAGE and DILUTES a handful of
real signatures across hundreds of ordinary cases. So: a per-CONTRACT
conjunction (concentrated share of the case's OI build, extreme ask share ON THE
BUILD SESSIONS, clip large against that contract's own history), case fires if
ANY contract satisfies all of it, thresholds set on COVERAGE alone.

```
  share>=0.50 ask>=0.55 clip>=2.0x, picked for a ~10% fire rate
    TRAIN    35 fires   precision 60%   baseline 60%
    HOLDOUT  16 of 221 (7%)  precision 44%  baseline 50%  lift 0.88x  p = 0.776
```

**Its fires are the clearest statement of the whole problem:**

```
  GRAL -50.6%  call build 2,601  ask 0.57  clip 100x
  OSG  +43.4%  call build 1,004  ask 0.77  clip  12x
  GDYN +40.8%  call build 1,114  ask 0.78  clip  16x
  BBNX -37.4%  call build   129  ask 0.83  clip   3x
  PACS +28.9%  call build 1,178  ask 0.59  clip  15x
  PHR  -26.4%  call build   464  ask 0.69  clip  42x
  FIGS -24.4%  call build 9,474  ask 0.84  clip  73x
```

FOUR OF SEVEN preceded big DOWN moves. FIGS built 9,474 contracts of CALL open
interest at 84% ask share with a 73x clip and the stock fell 24.4%. The
detector detects THAT SOMETHING IS COMING, like every level and share before it.

### THE BINDING CONSTRAINT, NAMED

Those seven call builds may be outright bets or they may be spread legs,
collars, or hedges against short stock. **Without OPRA condition codes there is
no way to tell**, and the exchange's leg-type flag (clause a) is the only filter
in this project that has never failed a test. The panel cannot supply it; only
the tick tape can, and the tape holds 2 DOWN10 cases.

**SO: the balanced-arm design is right and requires the DOWN10 TICK ARM.**
Supply exists - 1,003 DOWN10 and 651 UP10 gap records sit inside IB's ~45-day
tick retention - but they must be drawn off the EARNINGS CALENDAR (R18) and
one-per-date (2026-10-30 alone carries 256 DOWN10 records, which is one market
move, not 256 events).

**HOLDOUT HYGIENE, STATED NOT HIDDEN.** The 2026 holdout was scored THREE times
today (direction 0.497, concentration 0.481, rare detector 44%). It is no longer
clean. The next frozen spec needs a fresh seal - the obvious one is 2027 anchors,
or the DOWN10 tick arm once collected.

Code: `updown_gate.py`, `updown_direction.py`, `concentration.py`,
`rare_detector.py`.

---

## R18 — NEVER MIX SCHEDULED AND UNSCHEDULED. EVER.

*The user, 2026-11-08: "We should never mix scheduled and unscheduled."*

A rule derived on one segment may not be tested on the other, and a pool may
not contain both. This is not a preference about tidiness — it cost a full
night's work on 2026-11-08.

**THE 15 REHEARSAL CASES WERE 12 OF 15 EARNINGS.**

```
  HAS  HXL  PNR  FFIV ZWS  LH   TXT  APG  FDXF REGN BTSG RMD   <- 8-K 2.02 within 1 day
  SMG  KEYS GPN                                                 <- 65-86 days away
```

Every clause in R4 was written by reading those tapes. So **R1, R2, R4, R4b, R5
and R13 all belong to the SCHEDULED segment.** They were then tested all night
against `PLAY148`, which is 90% UNSCHEDULED (ARM18 90%, CTRL_matched 97%,
FLAT 94%). Wrong cell for them from the start.

**This explains the clause-e failure exactly.** A near-dated call on a large cap
going into earnings really does cost ~2-4% of spot, so "CHEAP <= 4%" described
the 15 correctly. Applied to volatile small caps with no scheduled event it
excluded 8 of 20 UP10 cases and drove lift to 0.40x - worse than random. The
clause was not wrong when written; it was fitted to earnings names and then used
somewhere else.

### What follows

  - the rules as they stand are SCHEDULED-segment rules
  - `TEST328` (236 cases, 100% earnings, 15 UP10 / 20 DOWN10 / 114 FLAT,
    sealed, uncollected) is their correct test set
  - `PLAY148` cannot validate them; its 102 collected cases are an UNSCHEDULED
    pool and need their own rules derived from unscheduled tapes
  - every pool file must carry its segment, and every result must name it
  - the economics differ too: on a known date the UP10 base rate is 2.86%
    against 0.66% for a blind daily scan, so required lift falls from 18.5x to
    4.3x. Scheduled is both the right cell for these rules and the cheaper one.

### The check to run before any draw or any score

Classify every case against `data/earn_cal.json` - an 8-K item 2.02 within 4
days of the anchor is SCHEDULED - and refuse to proceed if a pool contains
both. Note the calendar is a snapshot (latest filing 2026-10-30), so it sees
filings at or before an anchor but not imminent ones after it; estimate those
from each name's own filing cadence.
