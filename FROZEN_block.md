# FROZEN SPEC — the BLOCK detector

Written 2026-11-07 from ONE case (FFIV, anchor 2026-10-28, gap −20.6%).
Derived in-sample on that case. **NOT TESTED.** Scored once on fresh cases.

The user's instruction that produced it: *"On this set try to figure out how to
best detect"*, after three blind tests on bar panels returned nothing
(47.5%, 48.0%, and 55% at 67% abstention with DOWN precision 45% vs a 40%
base rate).

## Why order reconstruction comes first

The tape is PRINTS, not orders. In FFIV, 967 prints collapse to 442 orders at
2.2 prints per order, and the largest package appeared as a 27-lot print when
it was really a 226-lot order fragmented across 13 venues. **Any size measured
on prints is wrong, and any size measured on a bar is wronger.**

    ORDER   = every print sharing (date, timestamp, expiry, strike, side)
    SWEEP   = an order whose prints hit >= 3 distinct exchanges
    PACKAGE = >= 2 orders at the SAME instant whose sizes match within 10%
    BLOCK   = an order with exactly 1 print on exactly 1 venue

## THE RULE

A case FIRES when, in the pre-anchor span, it contains an order that is:

  1. **OUTRIGHT** — not part of a PACKAGE
  2. **A BLOCK** — 1 print, 1 venue (a negotiated cross, not liquidity-taking)
  3. **>= 50 contracts**
  4. **>= $100,000 premium**
  5. a **PUT** -> predict DOWN;  a **CALL** -> predict UP

Direction comes from the wing, because side-of-quote was unavailable when this
was written (IB weekend outage, see [[quote-at-the-trade]]). **AMEND THIS
BEFORE SCORING IF QUOTES EXIST**: clause 5 becomes put-at-the-ask -> DOWN,
put-at-the-bid -> UP, and the same mirrored for calls. That is the version
worth testing; the wing-only version is the fallback.

## What it finds in FFIV

2 orders of 442 fire. Both puts. The gap was −20.6%.

```
  Oct 23 18:35:17  Nov-20 470P  spot 454.5   -3.4% OTM   99 lots  $351k  cond e
  Oct 27 19:14:26  Nov-20 420P  spot 460.2   +8.7% OTM  250 lots  $282k  cond i
```

Everything else large in the case is structure, and the rule correctly rejects
it: a 66/64 put spread (Oct 20, 14-16 venues), the 226x226 strangle (Oct 22,
12-13 venues), a 101/87 put spread (Oct 22, 16-18 venues), an 86/87 call spread
(Oct 23), and 75/41 plus 94/75 call spreads (Oct 27).

## The condition-code observation — NOT part of the rule

`e` and `i` each appear EXACTLY ONCE in all 967 prints, and both land on these
two blocks. Tempting and deliberately excluded: unusual trades plausibly get
unusual codes by construction, which would make it tautological. Decode `a`,
`e`, `f`, `g`, `i`, `j`, `n`, `S` against the OPRA spec first. If `e`/`i` turn
out to be the block/cross indicators, clause 2 can be read off the code instead
of inferred from print and venue counts.

## PASS LINE, fixed now

On >= 40 fresh cases drawn from the earnings calendar, one per company, anchors
excluded:

    P(correct direction | fires) >= 60%, with a date-clustered 95% CI
    excluding the majority-class rate of the test pool.

Anything less is a FAIL. Report the fire rate alongside: a rule that fires on
<5% of cases cannot be deployed whatever its precision, and one that fires on
>50% is not selecting blocks.

## Known reasons this may be nothing

- **n = 1 case.** Two orders. The direction could not be more thinly evidenced.
- **Every chain has a sweet spot** in hindsight ([[feedback-sweet-spot-is-guaranteed]]).
- A block print may be a DEALER laying off inventory, in which case the
  customer's side is the opposite of what the wing suggests.
- Blocks are negotiated, so the natural counterparty is an institution hedging
  a stock position — i.e. protective puts, which carry no view
  ([[wing-asymmetry]]).
- The 2,209-case bar panel says the side of the largest pre-event clip carries
  no direction at all (46.8% vs 47.7% DOWN, CI [−4.7,+3.1]). This rule differs
  only by measuring orders instead of contract-days.

Code: `orders.py` (reconstruction), `tape_FFIV.csv` (the one case).

---

# AMENDMENT 1 — within-case only

Written 2026-11-07 ~01:25 ET, **before any of the 28 collected cases was
inspected** (collection had been running 90 seconds; `ticks_set.csv` had been
wiped and not read). The freeze therefore still holds.

**The user's instruction:** *"Only base your judgement on what you see inside
one case (symbol)."*

## What was wrong with clauses 3 and 4

They were absolute: `>= 50 contracts` and `>= $100,000 premium`. Both encode a
NAME's liquidity level, not an event. A 50-lot order is unremarkable in LMT and
enormous in PACS. That is the busyness confound that has already destroyed
several measures here — [[spoor-trace-is-busyness]] (a +29pt effect vanished to
−2pt once arms were matched on activity), [[chain-share-is-thinness]],
[[put-ask-share-is-a-name-trait]]. An absolute size threshold is a liquidity
filter wearing a spoor costume.

## Clauses 3 and 4 are REPLACED by

  3'. the order's size is **>= 20x the MEDIAN order size of this case**, and
  4'. the order is in the **top 1% of this case's own order-size distribution**

Everything else stands unchanged: outright (not a package leg), a block
(1 print, 1 venue), and the wing gives the direction. No cross-case constant
appears anywhere in the rule, so a case is judged only against itself.

Every statistic is computed from that case's own pre-anchor orders. Nothing is
pooled. No threshold is fitted on the collected set.

## Effect on the one case it was derived from

FFIV's own order distribution: median 1, p75 3, p90 10, p99 99, max 250. Both
blocks — the 99-lot 470P and the 250-lot 420P — clear 20x the median and sit at
or above p99, so the amended rule still selects exactly those two and still
rejects the 226x226 strangle and all four spreads. The amendment is not a
loosening; it is the same two orders reached without a cross-case constant.

## Output per case, and UNKNOWN is a real answer

    no qualifying order            -> UNKNOWN
    qualifying PUT block only      -> DOWN
    qualifying CALL block only     -> UP
    both wings qualify             -> UNKNOWN

The user: *"if you don't know, say UNKNOWN."* Abstention is scored as coverage,
never as a miss, and precision is computed only on the cases that fire. The
pass line from the original spec is unchanged: >= 60% direction accuracy when
it fires, with a date-clustered CI excluding the test pool's majority class.

## Why my knowing the outcomes does not contaminate this

The rule is mechanical and written down. I apply it with a script, not with
judgement. Nothing I know about which names fell can enter a fixed threshold on
a case's own percentile. This is the only way to answer the user's repeated
request — *"pretend you don't know which was UP and which were DOWN"* — that
does not depend on my pretending anything.

---

# CORRECTION 1 — the derivation example was misidentified

Found 2026-11-07 on the COMPLETE FFIV pull (1,061 prints / 533 orders, vs the
967 prints the outage left me with).

**The 250-lot 420P was never an outright block.** It is one leg of a
CROSS-EXPIRY package:

```
  2026-10-27 19:14:26   Nov-20 420P   250 lots  $281,750  SAPPHIRE  cond i
  2026-10-27 19:14:26   Dec-18 540C   250 lots  $218,000  SAPPHIRE  cond i
```

Same instant, same size, same venue, same condition code, one print each — a
strangle across two expiries. My original package detector contained
`if k1[0] != k2[0]: continue  # same expiry only`, so it could not see this by
construction.

**PACKAGE DETECTION MUST NOT REQUIRE A SHARED EXPIRY.** Diagonals, calendars
and cross-expiry strangles are ordinary structures. `read_case.py` now matches
pairwise on size alone, excluding only an identical (expiry, strike, side).

FFIV therefore contains exactly **ONE** outright block of 50+ lots, not two:

```
  2026-10-23 18:35:17   Nov-20 470P   99 lots   -3.4% OTM (ITM)  $351,450  cond e
```

The rule still returns DOWN on FFIV through that single order, so the spec
survives — but its evidence base is one order in one case, which is thinner
than the original text implied.

# CORRECTION 2 — wing weight and outright blocks are DIFFERENT SIGNALS

They disagree, and not consistently in one direction:

```
  case   wing weight (premium)            outright blocks
  FFIV   UP    calls $4.74M vs $2.99M     DOWN   the one block is a put
  HAS    DOWN  span1 puts $4,392k/$1,350k UP     every large put is a spread
                                                 leg; every outright is a call
  KEYS   UP    calls 3.6:1                UP     275-lot 380C block
```

**Why they must differ.** Total premium is dominated by packages — 186 of
FFIV's 533 orders and 267 of KEYS's 1,417 are package legs. A strangle adds
premium to BOTH wings and expresses no direction; a vertical adds to one wing
and expresses a bounded view. Premium-weighted wing ratios therefore measure
how much structure traded, not what anyone believed.

**This predicts something specific and testable:** premium-weighted wing
measures should carry no direction, while outright-order direction should carry
whatever signal exists. Every bar-based measure in this project was
premium-weighted ([[option-dollars-are-magnitude-not-direction]] found exactly
that both wings rise 1.5-1.6x before moves in BOTH directions — which is what
pooling strangles into a wing ratio would produce).

To test on the sealed holdout: score wing-weight direction and outright-block
direction as two separate predictors on the same cases.
