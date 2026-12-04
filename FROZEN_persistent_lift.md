# FROZEN SPEC — AN OPENED BULLISH CALL POSITION THAT SURVIVES — 2026-11-12
# REVISED the same day, BEFORE any score. See REVISION at the bottom:
# the patient-clip pattern is now a RECORDED ATTRIBUTE, not a required clause.

Frozen the day it was conceived, before any forward case exists. Derived from
ONE observation. Read the WEAKNESSES section before the rule.

The user, on seeing it: *"This actor did the opposite — deliberately small,
repeated, patient, at the ask — is what we are looking for."* And the target as
stated 2026-11-10: *"Unusual, subtle, reasonable size, confident, one legged
calls."*

## The observation — LUNR, 2026-11-13 C11, session 2026-11-10

```
  23 separate outright call orders, ALL lifting the offer, one contract,
  one session, 14:48 to 19:13 ET

  25 25 25 25 22 26 25 25 13 27 25 25 21 13 22 24 10 30 19 12 15 25 15  lots
  clip CV 0.26      494 lots      $58,615      median clip $2,549
  average cost $1.19      bid two sessions later $2.58      2.17x

  THE LEAN, measured on all 143 prints in that contract-session:
      96 prints at lean exactly  1.00   (paid the offer)
      34 prints at lean exactly -1.00   (hit the bid - a different party)
      almost nothing in between; the distribution is BIMODAL
      72% of SIZE sits in [0.75, 1.0]
      size-weighted mean lean 0.50 - which is why a MEAN IS USELESS here: it
      averages a buyer paying the offer with a seller hitting the bid and
      reports something neither of them did ([[aggregation-across-contracts-
      is-the-killer]], and the user: "Averages are nothing").

  Every 25-lot clip was at lean 1.00, four and a half hours, never once
  bidding:
      14:48:50  24 lots  bid 1.22  ask 1.29  paid 1.29
      14:59:32  25 lots  bid 1.31  ask 1.41  paid 1.41
      15:16:46  25 lots  bid 1.28  ask 1.33  paid 1.33
      15:21:09  25 lots  bid 1.31  ask 1.38  paid 1.38
      16:22:16  25 lots  bid 1.10  ask 1.14  paid 1.14
      18:15:34  25 lots  bid 0.96  ask 0.98  paid 0.98
  Paying the offer repeatedly while the price DECAYED from 1.41 to 0.98 is the
  part that reads as conviction: the buyer kept lifting into a falling market
  rather than waiting for a better fill.
```

A 25-lot child order worked by an algorithm; the odd sizes are partial fills.
LUNR gapped +17.8% at the open on 2026-11-12 on record Q3 results.

**NO EXISTING CLAUSE CATCHES IT.** R4 clause b (20x the case median) is cleared
only barely by a 25-lot clip. Clause c (2x the largest opposing order) is
nowhere near. `FROZEN_accum` counts ~10 of these as ten unrelated orders and
never as one actor. Every prior construction in this theme hunted ONE LARGE
ORDER. This actor was deliberately the opposite.

## THE RULE — revised 2026-11-12, never scored in either form

    universe    outright call orders (not flagged a spread leg), strictly
                pre-anchor, scheduled earnings only (R18)
    unit        one (contract, session)
    VIEW        bullish by VIEW, not by wing: a bought call. A SOLD PUT is also
                bullish and is NOT counted here only because this spec is about
                the call side; it must never be treated as opposing (R3b,
                [[wing-is-not-view]]).
    direction   *** AMENDED 2026-11-12: LEAN IS CHANNEL-DEPENDENT ***
                lean > 0 on >= 70% of qualifying size, COUNTING ONLY PRINTS
                ROUTED STRAIGHT TO AN EXCHANGE (condition code `I`). Prints
                routed to a price-improvement AUCTION (`a`) are UNSIGNABLE and
                are excluded from both numerator and denominator; a spread leg
                (`f`/`g`) is meaningless here and already excluded.

                WHY: lean measures the ROUTING CHANNEL, not urgency. Measured
                2026-11-12 -
                    I (straight route)  46% at ask · 43% at bid ·  5% INSIDE
                    a (auction)         12% at ask · 12% at bid · 41% INSIDE
                    f/g (spread legs)                          · 32-52% INSIDE
                An auction fills a customer INSIDE the spread BY DESIGN, so a
                retail market order placed with total conviction prints in the
                middle. Requiring lean >= 0.75 across all prints therefore
                selects for the straight-routed population rather than for
                conviction - and the retail-plausible population this spec
                exists to find (`a`, median $604) is precisely the one it
                would discard. [[aggressor-lean-is-an-attribute]]

                The LUNR sequence that motivated the original clause was 96 of
                143 prints at lean exactly 1.00 - and dOI was -450. It was a
                LIQUIDATION. The most convincing offer-lifting in the data was
                somebody buying back a short.
    size        session total between $15,000 and $150,000 in the contract.
                "Somewhat meaningful in size" - meaningful enough to matter,
                not so large it is the whole chain. A BAND, because the premium
                sweep peaked at $1,500-$2,500 per order and ran at 1.60x by
                $10,000.
    THE GATE    dOI = OI(d+1) - OI(d) > 0 on that contract-day.
                *** THIS IS THE ONE CLAUSE EVERYTHING ELSE DEPENDS ON ***
                A position must EXIST the next morning. On 2026-11-10 LUNR's
                $11 call showed 23 clips, $58,615, every one at lean 1.00 over
                four and a half hours - and dOI was -450. It was a position
                being CLOSED. Price, size, timing and aggressor all read
                perfectly and nothing was there afterwards.
    SURVIVES    OI on the anchor session is >= 60% of the peak OI reached after
                the build. An actor who unwound before the event was never
                positioned for it.
    FIRES when  all of the above hold on >= 1 contract-session
    predicts    a gap >= +10% on the anchor

Output space is UP10 or nothing. A bearish spoor vetoes but never trades (R3b).

## EXECUTION SHAPE IS RECORDED, NOT REQUIRED

The user, 2026-11-12: *"patient-clip pattern is NOT a must"*. Correct, and the
first version of this file made it a gate on the strength of a single session
that later proved to be an unwind.

Recorded per fire, tested later, gating nothing:

    n_orders        how many separate orders built the session's volume
    clip CV         dispersion of their sizes
    lean profile    share of size at [0.90,1.0] / (0,0.9) / below the mid
    concentration   largest single order as a share of the session
    duration        first to last qualifying order, in minutes

The two LUNR sessions sit at opposite ends of every one of these and only one
of them opened a position:

```
                    2026-11-06 (dOI +957, OPENED)   2026-11-10 (dOI -450, CLOSED)
    n_orders        2 blocks                        23 clips
    concentration   38% in one 5-min bar            largest clip 5% of session
    duration        10 minutes                      4h 25m
    ask share       53%                             72% at lean 1.00
```

If execution shape carried the signal, the patient one would have been the
build. It was the unwind. That is one observation and settles nothing - which
is exactly why it is an attribute and not a clause.

## PRE-DECLARED GRID — reported alongside, never substituted

    size band     $5,000-$500,000 / $25,000-$100,000
    lean share    >= 50% / >= 90% of size above the mid
    SURVIVES      >= 40% / >= 80% of peak OI held into the anchor
    dOI           > 0 (the gate, not swept) and additionally dOI >= 25% of the
                  session's volume, which demands the build be real rather
                  than marginal

## WEAKNESSES — all of them, before any score

1. **ITS FOUNDING OBSERVATION WAS AN UNWIND, AND THE REVISED RULE DOES NOT FIRE
   ON LUNR AT ALL.** The 2026-11-10 session it was derived from had dOI -450.
   The 2026-11-06 session that genuinely opened +957 contracts fails the
   direction test at 53% ask share - it was two-sided, 500 sold at the bid at
   12:10 and 508 bought at the offer at 12:20. So this spec would have caught
   NOTHING in the one name that prompted it. That is deliberate: it is now
   built on principles that survived today's tests (a position must exist
   afterwards, the actor must be a buyer, size meaningful but not huge) rather
   than on the shape of a case that turned out to be the wrong session.
   It is entirely possible LUNR had no detectable bullish spoor and simply
   reported good numbers.
2. **THE STRUCTURAL HALF IS ALREADY NULL IN-SAMPLE.** Repeated uniform clips
   WITHOUT the aggressor term, on the 181 scheduled playground cases, 32
   settings: max lift 1.57x against a date-block-shuffled null whose MEDIAN is
   1.57x. **Max-stat p = 0.504.** Dead centre of the noise. The clip band made
   it slightly worse than a plain floor. That is a point AGAINST this spec, not
   a neutral result, and it is recorded here rather than in a footnote.
3. **The half that defines it has never been measured anywhere.** IB quote
   coverage on the playground is 7.9% of >= $1,000 call orders, and 63% of
   those resolve to INSIDE, leaving ~5 cleanly signed orders per case. You
   cannot see 23 consecutive ask-lifts with 5 signed orders. So "persistent
   lifting" is untested, not supported. dxFeed TimeAndSale carries bid, ask
   and price on every print, so the lean is computable on 100% of forward
   data - which is the ONLY reason this spec can ever be scored. 34 prints hit the bid in the
   same contract-session, including a 92-lot cascade at 18:15:35 one second
   after the buyer took 25 at the offer. That reads like a market maker laying
   off inventory, but nothing here establishes it, and if it is a second actor
   with the opposite view the "conviction" reading is wrong.
4. **13 anchor dates** behind the in-sample null, so even that is weak
   ([[count-independent-dates]]).
5. **An execution algorithm is not an informed actor.** Uniform clips identify
   a WORKED ORDER. Market makers, index rebalances and dispersion desks all
   work orders. Nothing here distinguishes a worked order with information from
   a worked order without.
6. **LUNR had already run +42%** ($8.61 to $12.19) before the first clip, so
   even this one observation is of flow following a public move.
7. **THE INTERLEAVED SELLING IS UNEXPLAINED.** 34 prints hit the bid in the
   same contract-session, including a 92-lot cascade at 18:15:35 one second
   after the buyer took 25 at the offer. That reads like a market maker laying
   off inventory, but nothing here establishes it, and if it is a second actor
   with the opposite view then the "conviction" reading is wrong.
8. **A FALLING PRICE IS NOT NECESSARILY CONVICTION.** The buyer lifted at 1.41
   and was still lifting at 0.98. I read that as paying up regardless. It is
   equally consistent with a VWAP or TWAP schedule that is indifferent to
   price, which is the null version of the same observation.

## PASS / RETIRE — declared now, forward only

Scored ONLY on dxFeed forward data, where aggressor is on 100% of prints.
The in-sample playground may not be used: its aggressor coverage cannot
express the rule.

    CONFIRMS   >= 25 fires on >= 20 distinct anchor DATES, precision >= 25%
               against the measured UP10 base of the collected pool, and
               p < 0.01 date-clustered.
    RETIRES    precision <= 12% on >= 25 fires, OR the fire rate exceeds 25%
               of collected cases (at which point it is measuring chain
               activity, not an actor).
    AMBIGUOUS  anything between. Not traded, spec not edited.

At ~16 names in the collection window and a quarterly earnings cycle, 25 fires
on 20 dates is MONTHS away. That is the cost of the only honest test available.

## WHAT WOULD MAKE IT INTERESTING SOONER

Not a better threshold. A discriminator between an informed worked order and an
ordinary one - something like whether the same contract was dormant before the
sequence began, or whether the actor returned across sessions. Those are new
hypotheses and must be frozen separately, not folded in after a fire.
