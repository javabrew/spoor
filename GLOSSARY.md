# GLOSSARY

Every term this project invented or repurposed, with the distinctions that
caused real errors flagged. Source of truth: this file and
`memory/spoor-vocabulary.md`.

Terms marked **(borrowed)** come from published work, not from us.

---

## 1. Units of observation

**CASE** — the unit: one `(symbol, anchor)` pair plus its option tape. One case
= one feature row + one label. **Say "53 cases".** Never count contracts,
strikes, expiries or contract-days as if they were observations.

**ANCHOR** — the session the price event happened on. **Price-derived, not
filing-derived**: an after-16:00 release gaps the *next* session, and that
session is the anchor. Anchor = span 0 and is **excluded from measurement**.

**SPAN** — sessions counted *back* from the anchor. Span 1 is the session
immediately before it.
- *measurement span* — spans 1..7, where features are computed
- *baseline span* — spans 8..17, establishing what "dormant" means for a name
- span 0 — the anchor, excluded
- negative spans — *after* the anchor, i.e. post-event

**SEGMENT** — the kind of event plus direction: `AMBUSH_DOWN`, `EARN_UP`,
`CTRL`. Kinds are EARNINGS / QUIET / DOCKET / AMBUSH / CLOCKWORK. Direction is
always UP/DOWN, never long/short — "long" is ambiguous once options are
involved, since long puts is a long position expressing a short view.
**Never pool segments.**

**CELL** — one bucket of a *contingency table*: the group of cases sharing a
filter outcome ("put only 33, call only 33, both 116, neither 175").
**A CELL IS NOT A KIND OF EVENT** — that is a SEGMENT. Using one word for both
is the mistake that got "window" banned.

**~~WINDOW~~** — **BANNED.** It named both the unit and the time range. Say
CASE for the unit, SPAN for the range, *retention period* for data
availability.

---

## 2. Objects in the flow

**TRACE** — one 5-minute bar where an OTM put traded, **≥ $25k of PREMIUM**
went through (a dollar test, never a contract count), most of it at the **ASK**,
with **no offsetting sale** in another strike that bar (not a spread leg), and
it **created OI still present at the event**. Two of those five clauses are
impossible at daily resolution.

**POSITION** — all traces in the *same contract* within a case: repeated
accumulation in one strike. Whether that is one account or several is NOT
observable; see SINGLE ORDER vs GROUP. Five hits of $200k is a bigger position than one of
$500k, which is what "repeated hits" implies.

**CLIP** — **the size of ONE DECISION.** At time-and-sales resolution there are
THREE distinct sizes and conflating them has produced two wrong readings:

```
  PRINT     one row in the time-and-sales file. NOT a decision - 54% of prints
            are fragmented fills of a single order, split across venues by the
            router. FFIV: 1,061 prints -> 533 orders. KEYS: 3,639 -> 1,417.
            Median print size: 1 contract.

  ORDER     every print sharing (date, timestamp, expiry, strike, side).
            *** THIS IS CLIP. *** One decision, one order ticket.
            NOT one person - headcount is not observable. See
            SINGLE ORDER vs GROUP.
            FFIV's "27-lot strangle" read from a print was really a 226-lot
            order fragmented across 13 venues in 48 prints.

  CAMPAIGN  every ORDER in one contract on one day. One actor working a parent
            order too large for a single fill. GPN: the Dec-18 95C in SEVEN
            identical 200-lot clips between 18:36:59 and 18:46:26, ~1,682 lots
            in ten minutes. HXL: 4,4,4,4,4,3,5 lots at ~15s intervals - the
            same signature at 1/50th the size.
```

**THE BAR-ERA DEFINITION IS OBSOLETE.** `volume / count` per contract-day was
the best available from bars, but it AVERAGES over every order in that contract
that session, so a single 250-lot block and fifty 5-lots give the same number.
It is a concentration measure, not a decision size. Every "clip" figure in this
project before 2026-11-07 is that weaker quantity - including the `clip_near`
feature that cross-validated at 0.679 ([[detector-is-iv-plus-clip]]).

**And it is NOT premium per contract-day**, which is what `panel_signed` and
`panel_parts` computed and called clip, since neither carries a `count` column.

**The measure that matters is clip RELATIVE, never absolute.** Three failures
from absolute dollar or contract floors (SMG, HXL, LH) and one from a
case-median denominator (ZWS fired on a 40-lot order because its case median
was 2). The frozen candidate uses the strike's own baseline:

```
  mean clip of an outright-call campaign / that strike's median daily volume
    size arrives in few large orders, not many small ones
    KEYS: 1,060 lots in 86 orders = 12 lots each  -> dispersed
    GPN:  2,298 lots in 22 orders = 104 each      -> concentrated
  On the 15-case rehearsal: UP10 median 19.6x vs 3.5x for everything else.
```

**WING** — one side of the chain: put wing below spot, call wing above. The two
have **opposite backgrounds** — puts are dominated by protective *buying*,
calls by covered *selling* plus retail speculation — so a call feature must
never be a mirror of a put feature.

**LADDER** — cumulative breadth: strikes trading almost nothing across the
baseline span and real size across the measurement span. A count of STRIKES.

---

## 3. Measures

**REACH / reach_w** — strike distance in **implied moves**, not dollars or
percent: `(spot − strike) / (spot × IV × √(dte/365))`. `reach_w` is the
premium-weighted mean over put bars with ask share ≥ 0.75. A hedger buys a
fixed percentage OTM; someone who knows the size of the move buys inside it,
and only implied-move units show the difference.

**RAMP** — week-1 TRACE RATE minus week-2 TRACE RATE. **A difference, never a
ratio** — zeros are common and dropping a zero denominator while keeping a zero
numerator manufactured a false finding.

**LIFT** — a measurement-span quantity divided by the *same case's* baseline
span. The within-name form. Distinguish from the **ABSOLUTE** form (the level,
compared across names), which inherits whatever the control arm was selected
for.

**TILT** — net over gross, signed. For delta: `Σ signed_vol·delta·100` over
`Σ (ask+bid)·|delta|·100`. 0 = perfectly offsetting, ±1 = entirely one-sided.

**PERSIST** — signed-flow one-sidedness: `Σ(ask−bid) / Σ(ask+bid)` over 1h
bars. Daily bars destroy it by construction.

**BUSYNESS** — how much option premium a name carries, in absolute dollars.
**The confound behind most of this project's dead ends**: event names ran
12.85x busier than price-matched controls, so any "does a large trade exist"
marker measures the name, not the event.

**OPPORTUNITY** — the number of signed contract-sessions (or bars) in the
measurement span: how many *chances* a case had to contain any trace. Busier
cases must be matched on it before fire rates are compared.

**O/S RATIO** **(borrowed)** — option dollar volume over *stock* dollar volume.
Cancels the name's size in numerator and denominator at once.

**VOLATILITY SPREAD** **(borrowed, Cremers & Weinbaum)** — `IV(call) − IV(put)`
at the *same strike and expiry*, OI-weighted. A price measure, not a flow
measure. Under put-call parity it should be zero.

---

## 4. Method

**CEILING TEST** — fit features directly to the answer, in-sample, no holdout
discipline. If the ceiling does not clear its own **permuted** floor, nothing
downstream can. **The bar is never 0.5**: freely fitting k weights to n cases
reaches AUC 0.56–0.65 on shuffled labels.

**NOISE FLOOR / MAX-STAT** — the distribution of a statistic when the labels
are shuffled through the *identical* procedure. When the statistic was chosen
after looking, compare against the **maximum** across everything tried, not the
per-feature value.

**POSITIVE CONTROL / PLANT** — a signal of known strength inserted into the
data to prove the harness can find it. Required because a broken feature
computation produces output identical to "no edge", and nulls go unscrutinised.

**DORMANCY** — a case qualifies only if nothing was *already* happening: no
session beyond ±5% anywhere in spans 1..17, and no material 8-K 2–10 days
before the anchor. In half of all event cases the baseline span was not a
baseline. The dormancy threshold must **match** the event threshold.

**INGEST FILTER** — the rule applied to each trade *as it arrives*, deciding
store or discard, because the full feed cannot be kept. Three of its five
clauses (spread_leg, aggressor_side, price vs NBBO) are impossible from bars.

**LABELLING DEVICE** — identify positions with hindsight (OI round-trip, exited,
paid), then characterise how they *entered*, since only the entry is visible
live. **Post-event data builds labels, never a deployed feature.**

**HINDSIGHT vs FORWARD** — a hindsight number may use the outcome; a forward
number may not. A *frozen spec* fixes feature, sign, threshold and pass
condition in writing before the data exists.

---

## 5. Economics

**BASE RATE** — how often the outcome occurs in the population actually
scanned. **Measured, not assumed**: a down move ≥10% is 0.54% of sessions,
≥5% is 3.21%, ≥3% is 8.60%.

**FIRE** — the filter says yes on a case. *Recall* = share of real events it
fires on. *Precision* = share of fires that are real events. Precision depends
on the base rate; recall does not.

**DEBITS PER WINNER** — `1 / P(event | fire)`. With a long option, a miss loses
the whole debit, so this is how many losses each winner must cover.

**BREAKEVEN PRECISION** — `1 / E[payoff multiple | event]`. If it exceeds
100%, no hit rate pays and the trade is dead regardless of any signal.

---

## 6. Rules that are really definitions

- **A control defined by the *absence* of the outcome cannot test a feature
  correlated with the outcome's volatility.**
- **Never average across contracts within a case.** Compute per contract-day or
  finer, then take counts or extremes.
- **The outcome variable must be the payoff of the instrument you intend to
  trade.** A proxy correlating with "something happened" cannot be compared to
  an option price.
- **CRUSH** is volatility collapsing. **CRASH** is the price falling. For a put
  buyer a crash pays and a crush hurts.


---

## OUTCOME LABELS — always carry the threshold (added 2026-11-07)

*The user: "Maybe let's change UP to UP10 or UP8 to be clear."* Bare "UP" and
"DOWN" hid which threshold was meant, and the thresholds behave very
differently. Never write a bare UP or DOWN again.

```
  UP10    reaction-session gap >= +10%
  DOWN10  reaction-session gap <= -10%
  FLAT10  |gap| < 10%
```
Same pattern for any threshold: UP5 / DOWN5 / FLAT5, UP8 / DOWN8 / FLAT8.
**UP10 is the default trading target.**

### Measured base rates, 34,624 earnings reactions from SEC 8-K item 2.02
(acceptance time sets the reaction session, see [[earnings-calendar-sec]])

```
  threshold      UPx     DOWNx    FLATx    1 in N up
  +/-5          22.3%    22.8%    54.9%        4.5
  +/-6          19.3%    19.6%    61.1%        5.2
  +/-8          14.6%    14.5%    70.8%        6.8
  +/-10         11.3%    11.0%    77.7%        8.8      <- default target
  +/-12          8.8%     8.5%    82.6%       11.3
  +/-15          6.1%     5.8%    88.1%       16.3
```

**EARNINGS REACTIONS ARE SYMMETRIC.** up/down ratio 0.98 at both 5% and 3%,
1.03 at 10%. Stable across regimes: 1.09, 0.99, 0.89, 0.97 for 2023, 2024,
2025, 2026, with median reactions +0.11%, -0.10%, -0.19%, -0.10%. **There is no
bull-market skew to mistake for detection skill.**

### Why this matters for every past result

The 15-case rehearsal pool ran 10 UP / 3 DOWN = 77% up. **That was a selection
artefact of a 13-case sample, not a property of earnings.** It made
"always-guess-UP" score 77% and my 64% look like a loss to a trivial baseline.
Against the population's true 50/50 the same calls read very differently.

**Draw every future test set 50/50.** It is not an artificial balance — it is
the natural composition, and it makes the baseline an honest 50% instead of
whatever a small screen happens to throw up. Batch 1's gapped half is 13 DOWN /
35 UP and carries the same skew; fix it before scoring, not after.

### A caution about comparing thresholds on base rate alone

Required lift is NOT simply breakeven/base-rate, because the payoff scales with
the threshold. From the rehearsal's real prices, a 5% target pays ~1.5x
(breakeven ~67%) while 12-15% moves paid 2.5-4x. The net required lift is far
flatter across thresholds than the base rates suggest, and may favour the
larger moves. Any threshold comparison needs real option prices per threshold.

---

## LIFT (added 2026-11-07 — *the user: "remind me 'lift'" ... "it is not obvious"*)

**LIFT = breakeven hit rate / base rate.** The factor by which a selector must
multiply the base rate to reach break even. A MULTIPLIER, never percentage
points.

Worked for UP10:

```
  base rate            11.3%   of random earnings events give a +10% up move
  breakeven hit rate   ~20%    what the call you bought needs to break even
  LIFT                 1.8x    the selector must find a subset where UP10
                               happens 20% of the time instead of 11.3%
```

```
  lift 1.0x   the base rate alone breaks even; the selector adds nothing
  lift 2.0x   events must be concentrated twice as densely as random picking
  lift 10x    what the UNSCHEDULED side needs (3% base rate -> ~29% breakeven)
```

**Why it is the number that matters.** "65% direction accuracy" sounds
impressive and means nothing on its own — it has to be compared with what
breakeven demands. Lift puts the signal and the cost on one scale.

**Lift is PRECISION divided by the BASE RATE** — the same arithmetic as the
entry below, written as a multiplier. Precision 18% against a 36% base rate is
a lift of 0.51x: worse than firing at random. Two cautions added 2026-11-10:

  - **Never quote a lift from a pooled pool.** The detector scored 1.24x on
    `MIXED_tick_pre4_allbands_open.json`, which is the average of 0.51x in the
    scheduled cell and 2.33x in the unscheduled one. It describes neither.
  - **A lift above 1.0x is not yet an edge.** The base rate in the denominator
    is also roughly what a fairly priced option charges you, so the bar is the
    IMPLIED probability of the move at entry, not the realised frequency.

See [[PRECISION, RECALL, POWER]] for the 2x2 those terms come from, and for
what sample size any given lift needs before it can be measured at all.

### Both inputs are easy to get wrong, and I got both wrong on 2026-11-07

```
  BASE RATE    used my 13-case sample's 77% up-skew instead of the population's
               11.3%. A small screen's composition is not a base rate.
               -> [[earnings-reaction-base-rates]]

  BREAKEVEN    invented a 3.5x payoff. Observed pre-earnings option prices give
               ~2.3x for a 10% OTM call (the rehearsal's real prices: 15% OTM
               cost 1.6% of spot, 12% OTM 1.9%, 14% OTM 2.1%, ATM 4.3%).
               -> halves the breakeven, so lift fell from 2-3x to near 1x
```

**Rule: never quote a lift without stating which base rate and which payoff it
came from.** The figure moved by 3x in one evening purely from input errors.

### The breakeven also depends on what a MISS recovers

Breakeven = (1 - R) / (W - R), where W is the win multiple and R what a loser
returns. Holding to expiry makes R=0; exiting days after the event makes it
substantial:

```
  R = 0.0   breakeven 29%   (hold to expiry, with W=3.5)
  R = 0.3   breakeven 22%
  R = 0.5   breakeven 17%
  R = 0.7   breakeven 11%
```

So exit discipline changes the required lift as much as accuracy does, and it
is entirely under our control. See [[R14]] in `RULES_v2.md`: the informed
trader optimises for being right, we must optimise for being wrong.

### LIFT decomposes — use the decomposition to DIAGNOSE, lift to DECIDE

*The user, 2026-11-07: "Your lift measure is better, I think."* It is, because
it folds both terms into one number comparable with the option economics. But
it hides which term is working.

```
  hit rate = P(big move | we fire)  x  P(direction right | big move)
  lift     = hit rate / base rate                      base rate = 11.3% UP10
```

The two terms, and what we know about each:

```
  P(direction right | move)   the rehearsal measured THIS - 6/7 = 86% - because
                              its 15 cases had ALL already gapped. n=7, do not
                              trust it, but it is the term we have evidence for.

  P(move | we fire)           NEVER MEASURED. Needs the FLAT arm. This is the
                              binding term ([[spoor-event-frequency-binds]]).
```

```
  direction   event rate   hit rate   lift
     65%         20%         13%      1.15x
     65%         30%         20%      1.73x
     86%         20%         17%      1.52x
     86%         30%         26%      2.28x
     86%         40%         34%      3.04x
```

**Consequence for where effort goes.** Reading tapes harder improves the term we
may already have. The event term is unmeasured and is probably what binds, and
it needs FLAT cases rather than more care. A 30% event rate means the selector
has already tripled event frequency over the 11.3% base before direction enters
at all.

**Never report a lift without its decomposition** when the purpose is to decide
what to work on next.

### TICK DATA vs TIME AND SALES (added 2026-11-07 — I contradicted myself on this inside three messages)

**"TICK DATA" NAMES THE RESOLUTION, NOT THE CONTENT.** It means trade-by-trade
rather than aggregated into bars, and it comes in two kinds:

```
  TRADE TICKS  = TIME AND SALES   one record per print
  QUOTE TICKS                     one record per bid/ask change, trade or not
```

**Time and sales is ONE KIND of tick data, not a synonym for it.** On
2026-11-07 I wrote "tick data for options IS time and sales" and then two
messages later "tick data is a superset of time and sales". The second is
right; the first was an identity claim I did not mean.

In IB it is the same call with a different argument:

```
  reqHistoricalTicks(..., whatToShow="TRADES")    -> time and sales
  reqHistoricalTicks(..., whatToShow="BID_ASK")   -> quote ticks
```

**The volume difference is ~4,700x.** Measured: 1,000 BID_ASK ticks covered
only the last ~50 MINUTES of one contract-session, so ~7,800 quote updates per
contract-session against a few dozen trades. Across 100 contracts x 6 sessions
that is ~4.7M quote ticks per case vs ~1,000 trades.

### What this project collects, settled

```
  option TRADES   time and sales, in full          clip, venue, condition,
                                                   order and package structure
  option QUOTES   BID_ASK, ONE REQUEST PER
                  QUALIFYING ORDER ONLY            side of the offer (R3, R8)
  stock           1-MINUTE BARS, not ticks         spot at the trade
  open interest   dxFeed daily candles             opening vs closing trade
```

**Never pull the quote STREAM.** Infeasible and unnecessary — the quote is only
needed at the instant of a trade we care about. The user, 2026-11-07:
*"per-trade, we don't need empty ticks."*

Measured cost of the stock fix: 51 min/case with stock ticks (128k rows/case)
-> **8 min/case with 1-minute bars** (2,340 rows/case). The option side was
never the expensive part — 112 KB against 164 MB.

### FIVE-WAY OUTCOME LABELS (added 2026-11-08)

*The user: "If 9% gap and you detected it as UP, it is strange to call it a
mistake" -> "Maybe more granular, UP_SOME, DOWN_SOME?"*

A binary at +/-10% treats a +9% fire and a -11% fire identically. They are not
the same event.

```
  UP10        gap >= +10%        base 11.3%     full win
  UP_SOME     +3% to +10%        base 19.3%     partial - paid something
  FLAT        -3% to +3%         base 38.3%     premium decayed, small loss
  DOWN_SOME   -10% to -3%        base 20.2%     real mistake
  DOWN10      gap <= -10%        base 11.0%     real mistake
```

Base rates from 34,624 earnings reactions. Up side 30.6%, down side 31.1%,
flat 38.3% - symmetric at this granularity too
([[earnings-reaction-base-rates]]).

**THE BOUNDARIES ARE NOT INVENTED.** +/-10% is the trading target, where a cheap
OTM call pays properly. +/-3% is the user's own FLAT definition - "absence of a
more than 3% move" - which also defines the designed QUIET arm of batch 1.

**TWO BASELINES, AND BOTH MATTER.**
```
  11.3%   for a FULL win          (UP10 only)
  30.6%   for DIRECTION RIGHT     (UP10 + UP_SOME)
```
A selector firing with 45% direction-right has a 1.5x lift on the second
baseline even if its UP10 rate is unimpressive. Report both.

### QUIET vs FLAT - do not conflate (added 2026-11-08)

Two different things were both called FLAT until the user asked what exactly
qualifies:

```
  QUIET   the DESIGNED arm - 48 constructed cases, flag `flat=True`.
          |move| <= 3% on the pseudo-anchor AND each of the next 3 sessions,
          same dormancy screen, same anchor dates and spot range ($21-$345)
          as the gapped set, one per company.
          REAL anchor moves: median +0.43%, range -2.78% to +2.94%.
          They were stored as gap=0.0 until 2026-11-08 - a FICTION that would
          have made a +2.9% near-miss look like a clean false positive.

  FLAT    the OUTCOME BAND, -3% to +3%. Contains QUIET cases AND gapped cases
          that happened to land small.
```
Same word, two meanings, one screen apart - the exact ambiguity that got
"window" banned ([[spoor-vocabulary]]).

**SINGLE ORDER vs GROUP** — added 2026-11-08 after the user asked "when you say
one-actor is it really just 1? Can we not have 5 informed ppl?" The answer is
that **headcount is not observable** and the old term "ONE ACTOR" claimed it was.

What the data distinguishes is how size ARRIVED, not how many people sent it:

  SINGLE ORDER   one large order ticket. Measured by CLIP, or by an order whose
                 size exceeds the contract's prior OI. Catches one whale.
                 BLIND to five informed traders sending 100 lots each - that
                 reads as five ordinary orders.

  GROUP          the day's total volume against prior OI, or OI_BUILD, which is
                 a NET change across every participant and does not care how
                 many orders produced it. Catches dispersed accumulation and
                 one actor deliberately slicing. Also catches ordinary busy
                 days, so it needs a baseline.

These are screens for DIFFERENT leak structures, not better and worse versions
of one screen. Run them separately and report them separately. Never average
across them - aggregating across contracts is the specific error that has
inverted results in this project ([[aggregation-across-contracts-is-the-killer]]).

Worked case: five traders buy 100 contracts each, prior OI 50. OI updates only
overnight, so all five orders are compared against the same 50 and each clears
it - the single-order test survives. At 20 contracts each, no order clears 50
but the day's aggregate 100 does, and only the group test fires.

---

## PRECISION, RECALL, POWER (added 2026-11-10 — *the user: "I don't fully understand precision ... Define precision"*)

Three different questions. Only one of them sets the P&L.

Every case the detector sees ends in one of four boxes. Worked on the SCHEDULED
cell as it stood on 2026-11-10, 53 cases, 11 fires:

```
                      FIRED (11)   ABSTAINED (42)   total
    truly UP               2             17           19
    not UP                 9             25           34
```

**PRECISION = 2/11 = 18%.** Of the times we SAID UP, how often we were right.
The denominator is OUR FIRES.
  - It is the fraction of trades that win, so it sets the P&L directly: you
    only risk money on a fire.
  - FALSE POSITIVES are the same number counted the other way: 9 of 11 fires
    were wrong, and 9/11 = 82% = 1 − precision. Asking "how bad are the false
    positives" and "what is the precision" is one question.
  - **Precision depends on the UNIVERSE as well as the detector.** The same
    rule, with recall unchanged, scores higher precision wherever UPs are
    commoner. At earnings, UP10 runs 18.4% in the cheapest price quintile and
    7.4% in the priciest ([[base_by_size.py]], 34,607 events) — so pointing an
    unchanged detector at cheap names raises precision for free.

**RECALL = 2/19 = 11%.** Of the UPs that EXISTED, how many we caught. The
denominator is the TRUTH.
  - A property of the detector alone; the base rate cannot move it.
  - It costs OPPORTUNITY, never money. Missing an up-move loses nothing; firing
    on a flat one loses the premium. This is why missed UPs are the cheap
    failure and false positives are the expensive one.
  - Recall alone can always be driven to 100% by firing on everything, so it
    means nothing without precision beside it.

**POWER = the probability that a real effect of a given size would reach
significance in the sample we have.** Not a property of the detector — a
property of the SAMPLE SIZE.
  - Worked on the SCHEDULED cell, 2026-11-10: 53 cases, base rate 36%, the rule
    fires 11 times. One-sided binomial at alpha 0.05, power at 11 fires:

```
    if the TRUE lift were   1.25x    1.5x    2.0x    2.5x
    chance of detecting it     6%     17%     62%     98%
```

  - So at 11 fires a REAL 1.5x effect would be missed five times in six. "Not
    significant" at this n is not evidence of no effect — it is evidence that
    the sample cannot tell.
  - Power rises with the number of FIRES, not of cases. For a 1.5x effect:
    11 fires 17%, 20 fires 37%, 30 fires 59%, 50 fires 75%, 100 fires 97%. A
    rule that abstains on 80% of a large pool is still underpowered.
  - **Never quote a lift from a pooled pool.** On 2026-11-10 the detector
    scored 1.24x on `MIXED_tick_pre4_allbands_open.json` — which is the average
    of 0.51x in the scheduled cell and 2.33x in the unscheduled one, and
    describes neither. Score a cell. See [[PANELS.md]].

**HOW MUCH PRECISION IS ENOUGH.** For a long call, with winner paying W and
loser retaining L: **breakeven p = (1 − L) / (W − L)**. Measured out-of-sample
(W ~ 2.1x, losers retaining 0.36–0.97):

```
    loser retains 0.70  ->  breakeven precision 21%
    loser retains 0.50  ->  breakeven precision 31%
    loser retains 0.30  ->  breakeven precision 39%
```

So useful precision is 25–40%, not 80%. **But the bar is the IMPLIED
probability, not the realised base rate.** A fairly priced option has an
expected payoff of 1.0 by construction, so its breakeven precision IS the
market's own probability for that move. The edge is precision minus implied.
Precision merely above the realised base rate is not an edge, because the base
rate is what you are being charged for. See [[LIFT]], which puts the same
comparison on a multiplier scale.

## SWEEP (added 2026-11-10 — *the user: "Define SWEEP in the Glossary"*)

**A SWEEP is ONE contract executed across MANY venues in the same instant.**
One actor wanted a particular strike badly enough to take liquidity off every
order book that had it, rather than wait at one.

In the playground, `is_sweep` is true when all three hold:

```
  n_contracts_at_instant == 1     one contract, not several
  n_venues               >= 4     the same order printed on 4+ exchanges
  leg_class              != MULTI the exchange did not flag it complex
```

**It is the MIRROR IMAGE of a package.** A spread or combo prints SEVERAL
contracts at ONE instant on ONE venue, because it comes off a complex-order
book. A sweep is one contract on MANY venues. Same timestamp, opposite
signature:

```
                       contracts at the instant     venues
    PACKAGE / spread            many                  one
    SWEEP                        one                  many
```

**Why it was worth testing.** Every other UOA marker is a size or busyness
question, and size is priced. A sweep is not: it asks about EXECUTION
BEHAVIOUR — urgency and liquidity-taking — which is why it was the only one of
eight markers to survive matching on activity. Measured 1.99x against 1.14x for
packages on an earlier pool, and recorded there as a MAGNITUDE result: sweeps
before big moves either way, never a direction call. [[sweep-vs-spread]]

**DIRECTION TEST, SCHEDULED CELL, 2026-11-10 — null.** 53 earnings cases, base
rate UP>=+3% of 36%:

```
    any call sweep                 33 fires  33% precision  0.93x   p 0.78
    call sweep, bought (lean>0)    20 fires  30% precision  0.84x   p 0.83
    call sweep, bought, >=20 lots  18 fires  33% precision  0.93x   p 0.72
    bought, >=6 venues             22 fires  27% precision  0.76x   p 0.92
    bought, >=8 venues             19 fires  26% precision  0.73x   p 0.93
    bought, >=10 venues            16 fires  31% precision  0.87x   p 0.78
```

Every variant at or below the base rate, and no dose-response as the venue
threshold rises.

**It also fails as a FILTER.** 33 of 53 earnings cases contain a call sweep, so
"there was a sweep" is true of nearly two thirds of them. The median sweep is 6
venues, 28 lots, $8,385 of premium — ordinary retail-scale routing, not a
footprint. **Modern option orders are split across venues by the broker's own
router**, so a high venue count is partly an execution artefact and only partly
intent. That is the main reason to distrust the marker.

**Status.** Not used by any clause in R4. The magnitude result stands on its own
pool; direction is null in scheduled events. Unscheduled untested.

## UOA — UNUSUAL OPTIONS ACTIVITY

The industry label for options-flow scanning. Not our term; used here because
outside sources (qntcore.ai, the standard trade press, commercial scanners) all
draw on the same small set of measures. Recorded so the term is not ambiguous
when it appears in notes, and so each measure's status is in one place.

```
  measure                            our status
  volume / open interest             BACKWARDS - lift 0.90x -> 0.55x as the
                                     ratio rises; >100x is 67% packages
                                     [[vol-oi-is-thinness]]
  volume / average daily volume      fires on 65% of cases, lift 0.96x
  sweep vs block                     THE ONE THAT WORKED - one contract across
                                     >=4 venues 1.99x vs 1.14x for packages
                                     [[sweep-vs-spread]]
  premium size thresholds            tested repeatedly; the dollar-winner table
  OTM + short-dated filters          ~8% OTM optimal; far-OTM band p=0.364
                                     [[otm-strike-choice]]
  ask-side vs bid-side ("bullish")   our aggressor lean; signs ~51% of large
                                     orders, UP10 vs FLAT identical
  opening vs closing                 clause f (OI build > 0) + clause j (the
                                     build is a real fraction of order size)
  repeat / escalating activity        retired for lacking a monotone dose-
                                     response [[escalating-volume-trace]]
```

**WHY MOST OF IT FAILS, IN ONE LINE.** Six of the eight are different ways of
asking HOW THIN OR HOW BUSY this contract is relative to normal. A high
volume/OI ratio, a high volume/ADV ratio, a large premium print and a dormant
strike coming alive all get large for the SAME underlying reason - and that
reason is already in the option's price (activity is priced AND overpriced: 17%
of cases beat their own implied move, the busiest third loses 60.7%).

This is why matching on activity dissolved eight separate shapes in one
afternoon, and why the sweep survived: sweep-versus-spread is not a magnitude
question. It asks whether ONE ACTOR crossed MANY ORDER BOOKS in ONE CONTRACT -
execution behaviour, not size.
