# FROZEN SPEC — ONE-LEGGED SHORT CALL AS THE DOWN SIGNATURE — 2026-11-13

Written before its data exists, and the data does not exist yet by a wide
margin — see THE HONEST TIMELINE. Nothing below may be changed by whoever
scores it.

## Where it came from

**The user, 2026-11-13: "We still have a DOWN_CRITERIA. Let's come up with
one? Written agressive short calls?"** then, on reading the draft: **"I am not
sure re aggressor, but it should be one legged short calls."**

Then, resolving it: **"Trader initiated"** and **"yes, use LEAN."**

So LEAN IS IN THE PRIMARY RULE. I had demoted it to a refinement; the user put
it back. The rule identifies a TRADER-INITIATED short call, and lean is the
measure of initiation - how far through the bid the print landed. The no-lean
variant is kept as a REFERENCE arm, which is the reverse of the previous draft.

**Why SOME aggressor signal is unavoidable.** Every trade has a buyer and a
seller; only the aggressor says who INITIATED. Without it "short call" is not
identifiable at all - the same print is a write to one party and a buy to the
other. dxFeed states `aggressor_side` on 100% of prints, so SELL is the
identification, not an extra hurdle. `lean <= -0.9` is a FINER cut on the same
axis (how far through the bid), and that is the part that is conjecture.

## THE MECHANISM, which is the whole idea

Written calls failed every test today because **covered writing dominates the
call wing** ([[wing-asymmetry]]) — a stockholder overwriting for income. But a
covered writer and an informed bear behave differently in one observable way:

      COVERED WRITER   patient. Posts at the OFFER and waits to be filled.
                       Collecting premium IS the trade, so paying a spread
                       to transact defeats it.
      INFORMED BEAR    urgent. HITS THE BID, giving up the spread to be short
                       before the event. The premium is incidental.

**So the discriminator is URGENCY, not size.** That matters because every size
marker in this project has collapsed into busyness, and size preferentially
selects institutional overlay flow in the first place
([[dilution-arithmetic]], [[full-tape-scan]]). Urgency is cheap to measure and
has no obvious overlay interpretation: nobody pays the spread to collect
premium.

It is also the exact MIRROR of the UP arm, where the buyer lifts the offer —
which makes the pair symmetric rather than two unrelated rules.

## THE RULE

    universe   scheduled earnings, THIN names: vol20 in [250, 2000]
    order      OUTRIGHT, which is TWO independent tests, not one:
                 (a) leg_type == SINGLE from the OPRA condition code, AND
                 (b) n_contracts_at_instant == 1 - no other contract in the
                     same underlying printed at that instant
               side == CALL
               TRADER-INITIATED SHORT: aggressor == SELL  AND  lean <= -0.9
                   aggressor_side says WHO initiated (dxFeed, 100% stated);
                   lean = (price - mid) / half-spread says HOW FAR through the
                   bid they went. -0.9 or beyond means they paid essentially
                   the whole spread to get short.
               OPENING:    dOI > 0        (new position, not a close-out)
               strictly pre-anchor
               premium floor: the pre-registered sweep from
               FROZEN_conflict.md AMENDMENT 1 — $0/$250/$1k/$2.5k/$5k,
               PRIMARY $250, max-stat across the five
    EXCLUDE    condition codes `a` and `c`. An auction or a customer cross has
               NO AGGRESSOR BY CONSTRUCTION, so lean there measures the routing
               channel and not intent ([[aggressor-lean-is-an-attribute]]).
               32% of large call candidates are unsignable this way, forever.
    FIRE       >= 1 such order in the case
    VETO       if the UP arm of FROZEN_conflict.md also fires -> NO TRADE
    PREDICT    gap <= -5%   (see AMENDMENT 2 - this is a DETECTION
                            threshold, not a trading one)

## THE HONEST TIMELINE — this is not scorable now

      THIN_TEST_CASES.csv   148 thin cases      DOWN10: 4
      weight to true base   4.07x               -> still 4 observations

**Proportions can be corrected; they cannot be created.** Measured over
2023-2026, up and down are near-symmetric in both bands —

      THIN  vol20 250-2,000   3,273 events   UP10 6.2%   DOWN10 5.7%
      MID   vol20 2k-25k      5,609 events   UP10 6.1%   DOWN10 5.0%

— so our pool's 68%-UP tilt was pure COLLECTION artefact, not a market
property. The market supplies 185 thin DOWN10 events across 3.9 years.

      thin DOWN10 available        47/year, 12/quarter
      8 fires at a ~13% fire rate needs ~62 cases
         thin only                 ~1.3 years forward
         band 250-25,000           ~0.5 years forward

**And the 185 historical thin DOWN10 cases cannot be used**: their contracts
have expired, so IB cannot resolve an aggressor at all (Error 200) and dxFeed
TimeAndSale reaches ~4 days. Daily OI survives for years; the AGGRESSOR does
not. This spec is forward-only.

## WHAT CAN BE TESTED NOW, cheaply, as a partial

The OI half of the rule — dormancy, build, stuck, conversion ceiling — needs no
aggressor and the 185 historical thin DOWN10 cases have recoverable daily OI
(`sealed_oi.py` demonstrates the pull; candles serve expired contracts). That
would establish whether the OI SHAPE differs before thin down gaps, which is a
necessary-but-not-sufficient part of this rule. **It is not a test of this
spec** and a pass there must not be reported as one.

## PASS / FAIL — scored ONCE, when >= 8 DOWN fires exist

  1. precision beats that sample's own DOWN10 base rate, date-clustered 95% CI
     on the difference excluding 0
  2. >= 8 fires. Fewer is untestable at any precision ([[dilution-arithmetic]])
## THE REFERENCE ARM, reported beside the primary and never instead of it

    REFERENCE   the same rule with the LEAN CLAUSE REMOVED (aggressor == SELL
                only, no requirement on how far through the bid)

Why keep it: if the primary beats the reference, URGENCY is doing work and the
covered-writer-versus-informed-bear mechanism is supported. If they are equal,
lean is costing sample for nothing. If the reference is BETTER, the mechanism
is wrong - a result worth having, since it is the only reason to expect
anything from the call wing at all.

Report both at every premium floor in the sweep. A rule that only works at one
floor is a sweet spot ([[feedback-sweet-spot-is-guaranteed]]).

**READ LEAN ONLY WHERE AN AGGRESSOR EXISTS.** Lean measures the ROUTING
CHANNEL, not conviction: price-improvement auctions fill customers INSIDE the
spread by construction, so a lean near zero there means "auction", not
"patient" ([[aggressor-lean-is-an-attribute]]). That is what the `a`/`c` code
exclusion below is for, and it is why 32% of large call candidates are
unsignable forever.

## PASS / FAIL — scored ONCE, when >= 8 DOWN fires exist

  1. precision beats that sample's own DOWN10 base rate, date-clustered 95% CI
     on the difference excluding 0
  2. >= 8 fires. Fewer is untestable at any precision ([[dilution-arithmetic]])
  3. the REFERENCE arm is reported but is NOT the pass line.

The primary is the simplest version with the most data. For reference, written
calls WITHOUT the opening and thinness clauses measured 0.90x on DOWN10 and 15%
DOWN among fired big movers against a 31.7% base - but on SIX observations,
which was an absence of power that was reported twice on 2026-11-13 as if it
were a finding. It is neither support nor refutation.

Do not adjust the side, the lean threshold (-0.9), the opening requirement, the
thinness band, or the code exclusions.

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

## AMENDMENT 2 — 2026-11-13. THE OUTCOME THRESHOLD GOES TO -5%.

**The user: "We have DN some."** Right - the thin slice holds 8 DN_SOME cases
against 1 usable DOWN10, and the whole sample was being thrown away by a
threshold chosen for trading reasons.

**The precedent is already in the record:** ">=10% was a TRADING constraint on
a DETECTION problem" - relaxing it took one arm from 31 to 189 cases
([[five-percent-threshold]]). The same applies here, and the numbers are
bigger on the down side:

      threshold      thin cases   share   vs DOWN10   forward to 8 fires
      gap <= -10%           184    5.6%        1.0x      1.3 years
      gap <=  -7%           294    9.0%        1.6x      0.8 years
      gap <=  -5%           442   13.5%        2.4x      0.5 years
      gap <=  -3%           697   21.4%        3.8x      0.3 years

**-5% IS THE PRIMARY.** It is the project's established detection threshold,
2.4x the sample, and it halves the forward wait. -3% would be faster still but
is close to ordinary noise for an earnings reaction.

### THE TENSION, which the spec must NOT paper over

A -5% move pays a long put or a written call far less than -20%. The strike
work puts the optimum at ~8% OTM, which is half the expected move
([[otm-strike-choice]]) - so a -5% outcome may be DETECTABLE and not
TRADEABLE. These are different questions:

    PRIMARY     gap <= -5%    -> does the signature DETECT a down move?
    REPORTED    gap <= -10%   -> the TRADEABLE subset, with its own precision
                                 and its own payoff, never pooled with -5%

A pass at -5% is a detection result. It becomes a trading result only if the
-10% subset carries enough precision to clear the break-even
([[ramp-payoff-and-breakeven]] puts that at 12.2% for an 8.2x winner). Report
both; claim neither for the other.
