# FROZEN SPEC — NAKED BOUGHT CALL IN THIN NAMES — 2026-11-13

Frozen the moment it cleared its own search, BEFORE any band edge was tuned.
Nothing below may be changed by whoever scores it.

## Where it came from

**The user, 2026-11-13: "May be thinner names with lower volume but yet
tradeable options."** The mechanism is dilution, not a new feature: in a busy
name hundreds of naked $25k+ call orders exist and perhaps one is informed, so
a fire is 1-in-many coincidence. In a thin name there may be one or two orders
at all, so a fire is far more likely to be the real thing. Thinness shrinks the
DENOMINATOR of coincidence ([[dilution-arithmetic]]).

## The rule

    universe   earnings cases, scheduled only
    THIN GATE  the NAME's median vol20 (20-day option volume) < 2,000
               NOTE: this is a NAME trait, measured before the event. An
               earlier split on pre-event ORDER COUNT is semi-circular,
               because informed activity itself makes a case busier.
    order      leg_type == SINGLE          (blank cond counts as single-leg;
                                            see [[naked-single-leg-direction]])
               side == CALL
               aggr == LONG                (a REAL quote at the trade put it
                                            at the offer - never inferred)
               strictly pre-anchor
    FIRE       the case contains >= 1 such order
    PREDICT    gap >= +10%

## In-sample result, 274-case October playground, 13 anchor dates

      band                 cases  base   fires  hits   prec    lift      p
      <2k   THIN              83  13.3%     11     5  45.5%   3.43x  0.0094
      2k-8k                   78  15.4%     18     4  22.2%   1.44x  0.296
      8k-30k                  45  24.4%     21     8  38.1%   1.56x  0.117
      >30k  liquid            25  16.0%      7     2  28.6%   1.79x  0.311

**MAX-STAT: 4 of 3,000 date-clustered label shuffles matched p=0.0094, so the
corrected p is 0.0013** against a shuffled best-of-four median of 0.217. The
shuffle permuted UP10 labels WITHIN anchor date, so the 13-date clustering is
preserved. It survives its own four-band search.

Fire rate 13.3% of cases in the band - the lowest of the four, which is the
dilution argument working as predicted.

## What the max-stat does NOT cover

Choosing the four band EDGES (2k/8k/30k). 2,000 was taken from roll_watch's
existing tradeability floor rather than fitted, but it was still a choice.
Also uncovered: calls rather than puts, LONG rather than SHORT, the
single-leg gate, and this corpus.

## The honest problems

1. **11 fires, 5 hits, 13 dates.** Max-stat says the pattern is not a search
   artefact; it says nothing about the effect size being stable.
2. **THE BAND IS BELOW OUR OWN TRADEABILITY FLOOR.** Median half-spread on the
   fired legs is 12.0% of mid, p75 18.7%, worst 67.7%. Buy at the ask and sell
   at the bid and any multiple is cut ~21%. CSWC's fires were $145 and $24 of
   premium - not positions.
3. No clean vol20 separation between hits and misses INSIDE the band: hits at
   1302/1552/1323/1893/420, misses at 1599/739/727/1309.
4. The hits are 1-50 lots, $900-$23,000 - retail-sized, matching the user's
   stated target, but also the size at which coincidence is cheapest.

## PASS / FAIL — scored ONCE, on cases not in the October playground

Both required:
  1. precision in the THIN band beats that sample's own UP10 base rate, with a
     date-clustered 95% CI on the difference excluding 0;
  2. at least 8 fires, so [[dilution-arithmetic]]'s floor is met (8 fires with
     5 hits is p=0.003 against a 15% base; fewer than 8 is untestable).

A pass on fewer than 8 fires is NOT a pass - report it as underpowered.

Do not adjust the 2,000 edge, the side, the aggressor requirement, or the
+10% outcome threshold. If an edge looks wrong, that is the point.

## How to score it

The forward dxFeed corpus carries `aggressor_side` at 100% with no
quote-matching step, so `aggr == LONG` is directly available rather than
resolved one request per trade. 17 names are collecting with anchors
2026-11-19 to 11-26; of those, FLO (vol20 6,250) and LUNR (16,382) are the
only ones near the band, so this needs a deliberate THIN watchlist to fill.

**roll_watch.py currently EXCLUDES vol20 < 2,000.** Scoring this spec requires
collecting names it screens out. That is a collection decision, not a spec
change, and it is the one thing standing between this and a real test.

---

## AMENDMENT 1 — 2026-11-13. EXECUTION AND PAYOFF. The spread objection FAILS.

**The user: "Will try to buy at the mid."** Measured against the tape rather
than assumed, and it overturns the cost objection in the section above.

      WHERE TRADES ACTUALLY PRINT  (lean: -1 bid, 0 MID, +1 ask)
      band        prints  median  |lean|<=.25  at/below mid  at ask
      <2k THIN       403    0.06         31%          46%     22%
      2k-8k        1,045    0.00         40%          54%     14%
      8k-30k       2,405    0.00         43%          57%     12%
      >30k         1,745    0.00         43%          50%     21%

**The median thin-band print is at mid + 0.06 of the half-spread.** 46% print
at or below the mid. With a 12% half-spread that is 0.7% over mid, so the round
trip costs ~1.4% of the multiple, NOT the ~21% I claimed from ask-to-bid.
Price-improvement auctions are the mechanism: blanks plus `a` are 77% of
thin-band prints and fill customers inside the spread by construction.

**CAVEAT THIS DATA CANNOT ANSWER:** these are trades that HAPPENED. A mid order
that never fills is invisible in a print tape, so "prints occur at the mid" is
not "a mid order fills". Thin names are also the WORST of the four bands here -
22% at the ask against 12-14%. A forward test must log unfilled mid orders.

### PAYOFF, per case, after a correction that mattered

      PER-ORDER mean was 3.64x and is WRONG - HRI is 47 of 74 legs, so one
      case voted 47 times. Unit of observation is (stock, event)
      ([[feedback-one-stock-per-event]]).

      per-case equal-weight       1.88x   median 1.73x   win rate 73% (8 of 11)
      per-case premium-weighted   1.70x
      REWEIGHTED to true earnings base rates   1.74x
        after mid-fill x0.986                  1.72x
        after ask-to-bid x0.786                1.37x
      if a DOWN10 fire pays ~0.2x at true 11% weight    1.50x

**It survives both corrections that have killed previous results**: the
true-base-rate reweight (which took the full-tape scan from 1.811x to 1.180x)
and execution. ~1.5-1.7x per case either way.

**PREMIUM-WEIGHTED IS BELOW EQUAL-WEIGHT**, i.e. the BIG orders did worse:
BAND $36,330 at 0.81x, CHRD $22,020 at 1.15x, GTX $20,300 at 0.20x. Size
selects protection, not conviction - the same finding as [[wing-asymmetry]] and
[[full-tape-scan]], and an argument FOR the user's retail-size framing.

### Still 11 cases on 13 dates, and the band edge was my choice

The economics are now interesting enough that the temptation to tune the 2,000
edge is real. It is frozen. The PASS/FAIL above is unchanged and the >=8 fire
floor still applies.

### The one blocker, restated

`roll_watch.py` screens out vol20 < 2,000, so the band where this lives is the
band we deliberately stopped collecting. A forward test needs a THIN watchlist
that deliberately breaches that floor, and it must log mid orders that do not
fill - otherwise the execution assumption above goes untested.
