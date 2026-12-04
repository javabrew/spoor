# FROZEN SPEC — DORMANT LONG CALL — 2026-11-13

Frozen BEFORE any case collected after 2026-11-13 is scored. Every number
below is IN-SAMPLE reference, recorded so it cannot be quietly revised.

Scored ONCE on the forward corpus. Any threshold change after scoring makes
the result in-sample.

---

## 0. WHY THIS EXISTS, AND WHAT IT IS NOT

The premise is DIRECTION, never magnitude — a premise, not a finding, and one
I have re-derived as new at least five times ([[feedback-direction-not-
magnitude-is-a-premise]]). A scheduled earnings date is public, so every
volatility-derived feature fires on every case including the 60-70% where
nothing happens. What is not priced is WHICH WING.

This spec is the first clause set in the theme that is asymmetric in DIRECTION
rather than in magnitude. On the sealed October pool it fired on **zero** down
cases at every dormancy threshold from OI<=10 through OI<=100, while every
other clause tried that day — size, moneyness in percent, strike rank, strike
breadth per-session and pooled — was symmetric or an activity proxy.

**It is not evidence yet.** Both in-sample UP10 hits sit on two consecutive
October sessions. The binding constraint in this theme is independent DATES
([[count-independent-dates]]), and the only way to add dates is forward
collection.

## 0a. THE RULE AS IT STANDS — consolidated 2026-11-15, after 29 amendments

**This block is the authoritative statement of the UP arm.** Sections 1-8 below
are the original freeze and several of their clauses have since been replaced;
where this block and a later section disagree, THIS BLOCK WINS. The amendment
that set each clause is named so the reasoning stays reachable.

A case FIRES when it contains **AT LEAST ONE ORDER** satisfying ALL of a-f.
Clause g is checked separately, when the trade is placed.

    a. ONE-LEG CALL      leg_type == SINGLE and side == C.
                         Forward: dxFeed STATES spread_leg. Backward: OPRA
                         condition code, with IB's dropped uppercase I read as
                         single-leg.                            [A3]

    b. SIZE              b1  per-order premium   >= $1,000
                         b2  per-order lots      >= 2 contracts
                         b3  case total premium  >= $1,000      [A7, A29c]
                         b2 IS THE ONLY ONE THAT DOES ANYTHING: measured on
                         fresh cases, b1 and b3 remove NOTHING and b2 removes
                         five single-contract cases. b3 now equals b1 and is a
                         DEAD CLAUSE pending retirement.         [A29g]
                         NO SIZE RANKING - the top 12 fires by premium held
                         ZERO UP10.

    c. TRADER-INITIATED  BOTH DIRECTIONS, ONE METHOD: aggr == LONG from
       LONG              IB's last quote strictly before the trade second
                         (aggr_rule.py, lean >= +0.80), read from
                         IB_nbbo_perorder_oct26.csv with quote_src == REAL.
                         No IB quote -> ABSTAIN, never fire. INSIDE -> no.
                         dxFeed aggressor_side is a CROSS-CHECK ONLY and
                         never admits an order.             [A3, A4, A40]
                         The permissive version fired on 60% of DOWN10 and 0%
                         of UP10, so this clause is a GATE not a filter.

    d. NOT CLOSED        dOI >= the order's OWN LOTS, where
                         dOI = OI(d+1) - OI(d) and **d+1 is STRICTLY before
                         the anchor**. dOI > 0 alone is explicitly rejected.
                         Coupled to clause e: dOI is only attributable when
                         prior OI is near zero.                  [§1, A29]

    e. DORMANT           open_interest <= 40 on each of 5 prior PRESENT
       (UNHELD)          sessions **AND on the signal day's own stamp**
                         (AMENDED 29x - the signal-day stamp already reports the
                         previous session's build and is published before our
                         order trades). open_interest <= 0 is MISSING, never zero;
                         missing sessions are dropped and survivors treated as
                         consecutive - a known weakness, frozen deliberately.
                         Thresholds 40/5 inherited UNCHANGED from
                         FROZEN_isolated_position (2026-11-12).
                         **ABSOLUTE, and it must stay absolute.** Scaling it to
                         liquidity gives 14% precision against a 12% base. It
                         is an ATTRIBUTABILITY requirement, not a thinness
                         proxy.                                  [A29, A29a]
                         KNOWN DEFECT, NOT YET FIXED: the window reads the 5
                         stamps BEFORE the signal day and never the stamp ON
                         it, which already reports the previous session's
                         build. PNR fired on a strike carrying 1,220 contracts.
                         Fix costs 14 fires -> 11 and is recommended. [A29l]
                         *** PROVENANCE WITHDRAWN 2026-11-15, Amendment 38: FROZEN_isolated_position's
                         own header says its in-sample result came from the SAME 218-case
                         October playground, and the 40 has NO recorded derivation anywhere.
                         Read as: NOT independent provenance. ***

    f. GEOMETRY          delta in [0.25, 0.65] computed at the TRADE price,
                         widening to 0.70 only if the chain lists no strike in
                         band that day. CALLS ONLY - a DOWN arm gets its own
                         geometry, decided then.                 [A18]
                         Sound and essentially inert here: it rejects 1 order
                         in 29, because dormancy removes every high-delta order
                         first (all 34 had prior OI > 40, median 2,397). Keep
                         it; credit it with nothing.             [A29d, A29g]

    g. EXECUTION         Checked when the ORDER IS PLACED, not at detection:
       (trade time)      g1  relative spread (ask-bid)/mid <= 10%  <- binding
                         g2  >= $200 per contract                [A26]
                         Sizing: $1-2K per name, never more than 10 contracts.

    THE OI CONSISTENCY GATE, applied to every cell before d or e are read.
    TWO-SIDED, one implementation in thin_def.oi_cell_ok():      [A6, A23]
                         |dOI| <= volume                       (upper bound)
                         dOI >= volume - 2 x OI_prior           (lower bound)
                         The 2 is because k outstanding contracts offer k long
                         AND k short closable sides. Returns None (abstain) on
                         missing volume or OI.

**DELIBERATELY ABSENT**, each with the measurement that removed it: no moneyness
percentage gate (takes precision below base); no put veto (RETRACTED on both
wings, A20/A21 - it was an activity measure that inherited zero precision); no
strip gate or reward (breadth is activity; as a reward it INVERTS); no size
ranking; no IV gate (high IV means the market already knows); no short-put leg
(V2 WITHDRAWN 2026-11-15 - "Informed WILL not sell a put").

**COLLECTION RULES, never clauses, never credited with lift:** market cap
nominally under $100B but LOOSE and flat from $50B to no cap, a MISSING cap is
UNKNOWN not FAIL; scheduled earnings only, by 8-K item 2.02 acceptance time,
NEVER pooled with unscheduled; $20 minimum stock price at collection; vol20
>= 250 for a chain to be tradeable at all.

**PASS LINE, unchanged:** P(UP10 | fired) against the forward corpus's own base
rate, as a DIFFERENCE IN POINTS, 95% bootstrap CLUSTERED ON ANCHOR DATE.
Retires only if the interval spans 0 at >= 30 fires on >= 20 dates; below that
the honest outcome is "not detectable yet". MIN_ARM = 8 fires before any
bootstrap or permutation is reported. Secondary, always reported with no pass
line of its own: the DOWN10 count among fires.

**WHERE IT STANDS ON ONE MONTH** (179 scheduled cases, risk set 128, 12.5% base):
14 fires, 6 UP10 = 43%, ceiling test p = 0.0060. Trades priced ask-in/bid-out
with commission: mean +62.4%, median +20.0%, 9 wins of 14, winners +127% against
losers -54%, so breakeven is a 30% win rate against 64% observed. On $100,000 at
eight slots: +100.5% over three weeks.                           [A29b, A29k]

---

## 1. THE CLAUSES — the FIRE is an ORDER, not a case

A case FIRES when it contains **at least one order** satisfying ALL of:

    a. ONE-LEG CALL     leg_type == SINGLE and side == C.
                        SINGLE is the negative test: not flagged multi-leg by
                        the exchange ([[opra-condition-codes-give-leg-type]]).
                        NOTE: IB drops the uppercase I code; dxFeed does not.

    b. SIZE FLOOR       premium >= $400, ABSOLUTE.
                        The user, 2026-11-13: "completely ignore trades <$400".
                        NOT a function of how busy the chain is — a
                        case-relative floor is an activity measure and carries
                        a 357x spread in what "large" means
                        ([[spoor-trace-is-busyness]]).
                        AND NO SIZE RANKING. The user: "remove size ranking
                        for now completely." Measured: the top 12 fires by
                        premium contained ZERO UP10; the largest was MTCH at
                        $220,000 into -0.5%. The target is "unusual, subtle,
                        REASONABLE size" (user, 2026-11-10), not large.

    c. TRADER-INITIATED aggr == LONG, from the REAL NBBO at the trade.
       LONG            Positive evidence the aggressor lifted the offer. No
                        quote -> ABSTAIN, never fire. A written call is the
                        opposite trade and the permissive version fired on 60%
                        of DOWN10 and 0% of UP10 ([[detector-needs-long-calls]]).

    d. NOT CLOSED       dOI >= the order's OWN LOTS,
                        where dOI = OI(d+1) - OI(d), and **d+1 STRICTLY
                        before the anchor**.
                        OI lags one session, so OI(d+1) reports session d
                        ([[oi-lag-and-missing-data]]). The user: "dOI look
                        ahead is fine as long as you FIRE after" — the d+1 <
                        anchor requirement is what makes that true.
                        **dOI > 0 ALONE IS NOT AN ATTRIBUTION TEST** and is
                        explicitly rejected: GEV took "not closed" from a +211
                        build on a 3-lot order that was 1% of its contract-day.
                        Requiring the build to cover the order is the minimum
                        for the clause to mean anything
                        ([[daily-oi-cannot-describe-a-tick]]).

    e. DORMANT          = UNHELD. open_interest <= 40 on each of 5 prior
       (UNHELD)         PRESENT sessions. A statement about POSITION — nobody
                        held this contract — not about attention.
                        open_interest <= 0 is MISSING, never zero
                        ([[oi-zeros-are-missing]]); missing sessions are
                        DROPPED and survivors treated as consecutive, which is
                        a known weakness and may NOT be "corrected" after
                        scoring — a calendar-consecutive variant is a
                        DIFFERENT rule.
                        Thresholds 40/5 are inherited UNCHANGED from
                        FROZEN_isolated_position (2026-11-12) and were NOT
                        fitted to the October fires.
                         *** PROVENANCE WITHDRAWN 2026-11-15, Amendment 38: FROZEN_isolated_position's
                         own header says its in-sample result came from the SAME 218-case
                         October playground, and the 40 has NO recorded derivation anywhere.
                         Read as: NOT independent provenance. ***

## 2. WHAT IS DELIBERATELY ABSENT, each with the measurement that removed it

    NO MONEYNESS GATE   A 0-8% OTM band takes precision BELOW base (7.7% vs
                        9.6%). UP10 orders run median +5.7% but p75 +12.1%, so
                        an 8% cap cuts FTAI (+17.1%) entirely. Past 8% the
                        gradient is symmetric: rank>=+4 is 34% of UP10 orders
                        and 38% of DOWN10. See section 5 for the registered
                        variant.

    NO PUT VETO         The user: "forget vetoing simply if someone bought
                        puts." A bought put is a hedge, not a disqualifier; the
                        veto was killing UP10 cases on $230 and $350 puts.

    NO STRIP CLAUSE     A spread across strikes or sessions is PERMISSIVE —
                        neither required nor rewarded. User: "It does not have
                        to spread across many sessions and strikes, but if it
                        does it's not bad." Measured both ways: >=3 strikes in
                        one session gave 4 fires, 0 UP10, 1 DOWN10, and the
                        widest strips were NOW (13 strikes/session, -26.9%) and
                        GEV (15, -1.9%). The same clause on ALL single-leg
                        calls fires on 81% of cases, so breadth is ACTIVITY.
                        As a REWARD it INVERTS: inside the dormant fires the
                        top-scored are GEV/CLH/ALGN and the UP10 rank last.

    NO SHORT-PUT LEG    Mechanically sound and currently unsupported — see
                        section 5.

## 3. COLLECTION RULES — not clauses, never scored, never credited with lift

    MARKET CAP   nominally < $100B, LOOSE. The user: "it may be 110B or even
                 200B no prob"; "mcap is approximate guidance"; the purpose is
                 DETECTABILITY — "easier to detect", "less noise".
                 Measured: the answer is FLAT from $50B to NO CAP (4-5 fires,
                 40-50% UP10, p 0.048-0.071). Only <$25B breaks it, by
                 dropping a $25.8B UP10 case. **The band's risk is at the
                 BOTTOM, not the top** ([[cheap-names-higher-event-rate]]).
                 A MISSING cap is UNKNOWN, not FAIL — requiring a known cap
                 silently excluded VRT ($80.7B, a +16.5% UP10) and ALGN
                 ($11.8B). Use `fill_mcap_seven.py` for symbols outside
                 `universe_band`, which `fill_mcap.py` cannot reach.

    SCHEDULED    Earnings cases only, from the 8-K item 2.02 calendar by
    ONLY         ACCEPTANCE time ([[earnings-calendar-sec.md]]). NEVER pool
                 with unscheduled — every rule here is a SCHEDULED rule and
                 mixing hid a real cost once already
                 ([[never-mix-scheduled-unscheduled]]).

## 4. THE PASS LINE — one primary, declared before the forward data exists

    PRIMARY     P(UP10 | fired) on the forward corpus, against that corpus's
                own UP10 base rate.
    STATISTIC   the DIFFERENCE in points.
    CI          95% bootstrap, CLUSTERED ON ANCHOR DATE. A case-level
                resample is NOT acceptable: on the October pool it gave
                p = 0.037 where the within-date null gave p = 0.103.
    CONFIRMS    the interval excludes 0 AND is positive.
    RETIRES     the interval spans 0 at >= 30 fires on >= 20 anchor dates.
                Below that the honest outcome is "not detectable yet", which
                is NOT the same as absent ([[feedback-never-declare-closed]]).

    SECONDARY, reported always, no pass line of its own:
                the DOWN10 count among fires. The in-sample claim being tested
                is that it is ZERO. One down fire does not retire the spec; it
                removes its only distinguishing property and must be said
                plainly.

    MIN_ARM = 8 fires before any bootstrap or permutation is reported at all.
                A sweep without this guard produced a +102.4 pt statistic on
                ONE fire, with the permuted p95 and p99 both sitting exactly
                on the observed value — that identity is the tell.

## 5. REGISTERED VARIANTS — declared NOW so they cannot be fitted LATER

Both come from the user on 2026-11-13 and both are UNTESTED at usable n. They
are scored as declared variants, reported beside the primary, and **none may
be substituted for the primary if the primary fails**.

    V1  NEAR-ATM BY STRIKE RANK, not percent.
        The user: "strikes are not continuous, and to select a correct strike
        maybe a challenge for the informed. For long calls he would select
        near ATM preferably closest OTM or even next to closest to OTM" and
        "Not too far... CLOSER TO ATM".
        RANK is defined off the chain's own MODAL STRIKE SPACING, not off the
        observed strike list — the list is only strikes we touched (median 7
        per expiry, and FLEX showed 5.0 spacing where the real chain is 2.5),
        so an observed-list rank measures the GRID
        ([[deep-otm-grid-artefact]]).
            rank = ceil((K - spot_at_trade) / spacing),  +1 = first strike OTM
        spot AT THE TRADE, never the close ([[feedback-spot-at-the-time]]).
        V1 = the primary, restricted to orders at rank +1 or +2.
        IN-SAMPLE: 4 orders, 2 fires, ONE date (FLEX +11.6%, CLH +0.1%).
        Unusable. And near-ATM-concentrated big movers were 1 up / 2 down
        (FLEX +11.6, LKQ -22.5, OII -16.8); case-level permutation over the
        10 big movers gave p = 0.852 on median rank, 0.200 on max rank,
        0.452 on the far share. No evidence either way.

    V2  SHORT PUT AS A BULLISH LEG.  ** WITHDRAWN 2026-11-15 **
        It said: extend clause a to (side == C and aggr == LONG) OR
        (side == P and aggr == SHORT), because selling a put is long-delta.

        WITHDRAWN FOR THREE REASONS. THE FIRST IS THE REAL ONE and it was the
        user's, 2026-11-15: "Informed WILL not sell a put."

        0. A SHORT PUT IS THE SIGNATURE OF THE UNINFORMED, so V2 was pointed
           at the population the detector exists to filter OUT.
           Measured on our own fire sessions, real prices, same information:

             case     spot      gap   call return   short-put return
             VRT    194.30   +16.5%         +101%               +39%
             FTAI   157.44   +17.1%          +89%               +33%
             FLEX    76.52   +11.6%          -15%               +43%
             ALGN   154.47    +0.0%         -100%               +26%
             TTMI    99.10   -27.5%         -100%               -78%

           WITH CONVICTION the call wins 2.5-3x on the same move, and the gap
           widens WITHOUT LIMIT - at +40% the call pays several hundred
           percent while the short put still pays exactly its credit. Capped
           upside is irrational when you know.
           WITHOUT CONVICTION the short put is the better trade, because most
           things do not move and premium collection is what pays. Note our
           own sample: short puts averaged -2% against the calls' -32%,
           BECAUSE the detector is only 43% precise and flat outcomes
           dominate. That is the point, not a counterexample.
           So observing a sold put is EVIDENCE AGAINST information.

        The two reasons I originally gave, both real but secondary:

        1. THE RISK PROFILE IS INCOMPATIBLE WITH THE PROGRAMME. A short put
           on a $150 stock carries about $15,000 of downside per contract,
           against the ~$700 a long call costs. The entire sizing logic -
           $1-2K per name, repeated across many fires, no position able to
           do real damage - rests on CAPPED LOSS. A sold put removes that,
           and one bad fire could exceed the cumulative stake of twenty good
           ones. AMENDMENT 25's capacity work assumed capped loss throughout.

        2. IT SHOULD NEVER HAVE BEEN A RULE. The user, 2026-11-15: "selling a
           put was my uncooked idea, that you eagerly introduced as a rule."
           Correct. The source was one exploratory sentence - "Consider short
           puts for calls also" - and I wrote it up as a registered variant
           with a defined clause and an in-sample reference. A passing remark
           is not a specification, and promoting one gives it standing it was
           never given. SEE [[feedback-dont-promote-remarks-to-rules]].

        The in-sample reference, kept only so the record is complete: 98
        quoted single-leg short puts >= $400, 3 surviving clauses d and e,
        one fire added - FIX at -9.0%.

        CONSEQUENCE: the frozen set has NO direction-bearing clause other
        than c (the aggressor bought the call). Direction rests entirely on
        that one field.

## 6. IN-SAMPLE REFERENCE — recorded, never a pass

```
  SET = 71 sealed scheduled cases / 11 anchor dates, <$100B, AXGN+KNSA excluded
  FIRES = 4 cases / 2 dates = 5.6%

  outcome    FIRES  of fires    SET  of set   ratio
  UP10           2    50.0%       8   11.3%   4.44x
  UP_SOME        0     0.0%       1    1.4%
  FLAT           2    50.0%      50   70.4%   0.71x
  DN_SOME        0     0.0%       5    7.0%
  DOWN10         0     0.0%       7    9.9%   0.00x

  FTAI 2026-10-29 +17.1%  $18.4B  1 order   $15,960   rank  +6,+15
  FLEX 2026-10-28 +11.6%  $25.8B  3 orders  $182,390  rank  +1..+4
  CLH  2026-10-28  +0.1%  $15.0B  3 orders  $1,010
  ALGN 2026-10-29  +0.0%  $11.8B  4 orders  $15,400

  P(>=2 UP10 in 4 draws) = 0.060   P(that AND 0 DOWN10) = 0.048
  HINDSIGHT AUDIT: latest OI session used is 1-7 days pre-anchor;
                   ZERO orders touching the anchor or later.
```

## 7. POWER, STATED BEFORE THE FACT

In-sample fire rate 5.6% of cases. At ~21 trading days a month and the forward
collector's current universe, reaching **30 fires on 20+ anchor dates** is the
bar in section 4. At 30 fires the standard error on a proportion is ~0.09, so
this spec can only clear an 11% base at roughly **29% or above**.

So: it can detect a LARGE directional effect and cannot rule out a small one.
The noise floor applies — shuffled labels reach ~1.5 SE routinely and nothing
below ~2.6 SE counts ([[search-noise-floor]]).

## 8. KNOWN WEAKNESSES, recorded so they are not discovered as surprises

1. **OI <= 40 is an ABSOLUTE contract count, so the clause is NOT scale-free.**
   No strike in IBM or NOW is ever <= 40, so those names cannot fire whatever
   happens in them. The clause selects THIN CONTRACTS INSIDE THICK NAMES —
   FTAI (vol20 11,010) and FLEX (17,047) are thick names with thin wing
   strikes. **Dormancy and thinness are confounded** and 4 fires cannot
   separate them. A scale-free form (OI vs the chain's own median strike) is
   the obvious improvement and must be specified BEFORE scoring, not fitted.

2. **"Dormant" is UNHELD, a LEVEL.** The literal alternatives are EMPTY: of
   114 candidate orders, ZERO had 5 prior sessions of zero volume and ZERO had
   dOI == 0 across them. Front-month strikes always tick over. Usable
   relaxations if the level test ever needs support: volume <= 5, or
   |dOI| <= 5 across the 5 priors (8 orders, 4 fires, 2 up / 0 down in sample).

3. **The $400 floor is not fully live.** `quotes_large.csv` has a median order
   premium of $11,800 and only 14% of rows below $400, because the quote
   collection targeted large orders. So ">= $400" currently means ">= $400
   among orders big enough that we pulled a quote". The small end is UNQUOTED,
   not absent, and clause c abstains without a quote.

4. **The sample this was written on is NOT thin-only**, contrary to the
   standing brief: 28 thin / 55 thick, and both UP10 fires are thick. The
   thin slice holds 1 UP10 in 28 cases. `is_thin` also falls back to a
   playground order count for the 16 names with no vol20, mislabelling ALGN.
   A thin-band test does not yet exist.

5. **Quote coverage was once selected ON THE OUTCOME.** `fill_quotes_all.py`
   resolves UP10 cases FIRST by design (BAND_ORDER), giving UP10 11.5% quote
   coverage against DOWN10 6.0%. Any precision figure must be computed on the
   RISK SET — cases that could possibly fire — not the full pool. That error
   turned a reported 2.30x into 1.29x once ([[quote-coverage-selected-on-outcome]]).

---

# AMENDMENT 1 — 2026-11-13, BEFORE ANY FORWARD DATA EXISTS

Five findings arrived after the freeze, same session. Recorded as an amendment
rather than an edit, per the convention in FROZEN_isolated_position.md.
**The PRIMARY pass line in section 4 is UNCHANGED.**

## 1. THE PER-ORDER PLAUSIBILITY PRINCIPLE — the frame, stated by the user

**The user, 2026-11-13: "Not all of them make sense, but those that do may be
more informed."** And earlier: *"Every call made should be assessed or ranked
for insider feasibility."*

So an order is judged on whether it COHERES AS AN INFORMED BET, on its own
terms, before any outcome is consulted. The criteria are all mechanism, never
fitted:

    COHERENT                            INCOHERENT - score as not-spoor
    ATM through SLIGHTLY OTM:           needs +20% or more to pay
      reach -0.25 .. +0.75 implied        a DEEP ITM call (stock substitute)
      moves, OR the NEAREST LISTED
      strike either side of spot,
      whichever is more permissive
      (see GRID below)
    opens a position (dOI >= own lots)  closes one
    contract nobody held                a crowded strike
    single leg, outright                a spread leg or tied hedge
    bought                              written
    nearest expiry covering the event   a later expiry
    size meaningful for the contract    an institutional block

**THE BAND IS CENTRED AT THE MONEY.** The user, 2026-11-13, correcting an
earlier phrasing: *"And I meant ATM and slightly OTM."* So the target is ATM
to slightly OTM, and ITM enters only where the GRID puts the nearest available
strike just below spot - the 30-on-a-30.5-stock case, which is 1.6% ITM.

A small ITM allowance is still required, because R4's old clause d excluded ITM
outright and that was wrong: VRT's K212.5 was bought 0.2% ITM (reach -0.01)
and paid 1.88x, and CLH bought its 310 strike 1.6% ITM (reach -0.18). Both are
"the nearest strike", not ITM bets. The -0.25 bound admits those and nothing
deeper.

**THE GRID CONSTRAINT, which is why a pure reach band is not enough.** The
user: *"if the first OTM is too far (say 35 for 30.5 stock) he would likely buy
a 30 OTM call or maybe both."* Strikes are discrete, so when one grid step is
large relative to the implied move the buyer must take the near-ITM strike or
overpay in distance. The diagnostic is **grid step measured in implied moves**:

      ALGN  2.5 spacing / $21 implied move = 0.12 per step   fine
      FLEX  5   spacing / $17             = 0.29             fine
      CLH   10  spacing / $27             = 0.37             fine
      the user's example: 5 / $3.05       = 1.64             COARSE

None of the in-sample cases faces this; it bites on cheap stocks with wide
strikes, where step / implied move > ~0.5. There the nearest-listed-strike
form of the clause governs and the reach band would wrongly exclude the only
sensible choice. **Both forms are in the clause, the more permissive wins.**

**DEEP ITM IS EXCLUDED, AND THAT IS WHAT THE -0.50 BOUND IS FOR.** The user,
2026-11-13: *"But really deep ITM calls should not be spoor candidates."*
Mechanism: a deep ITM call is a LEVERAGED STOCK POSITION, not an option bet -
delta near 1, almost all premium is intrinsic, so the return on capital for a
given move is poor and the market is wide. An informed buyer with finite
capital wants payoff per dollar, which is exactly what deep ITM gives up. It is
also the one structure a hedger or a yield program might hold for unrelated
reasons.

In percent, -0.25 implied moves is about 5% ITM on a 20%-implied-move name
and 2.5% ITM on a 10% one - it scales with the name, which is the point, and
it is tight enough that only a nearest-strike-below-spot qualifies.

**It excludes a real in-sample order:** VRT bought K170 at spot 200.13, 15.1%
ITM = reach -0.91, and it was VRT's LARGEST single order at $62,840. That
order is correctly NOT a spoor candidate under this clause even though VRT
gapped +16.5%. The clause is about what the ORDER is, not what followed it.

**NOT reinstated: a 'CHEAP' clause.** Premium as a fraction of SPOT was
measured HARMFUL and deleted (0.40x lift with it, 1.31x without) because
against spot "cheap" just means LOW VOLATILITY
([[cheap-clause-worked-against-precision]]). If a leverage clause is ever
wanted it must be scale-free - premium / (spot x implied move) - specified and
frozen before scoring. The reach bound already does the work here.

**The band -0.25 .. +0.75 contains every strike ALL THREE in-sample winners
traded except VRT's deep-ITM K170**, and it was derived from geometry, not
from outcomes. Measured on those orders:

      IN  band   paid $598,693   worth $1,179,900 at the event = 1.97x
      OUT band   paid  $62,840   worth         $0              = 0.00x

The single excluded order is the one that returned nothing. That is ONE order,
so it is an illustration and not evidence. The user's reasoning:
*"informed, earnings are great, stock should go up, you don't know how much,
hopefully 5-15% or maybe even 20%"* -> the edge is the SIGN, the market has
already priced the SIZE, so any strike beyond the implied move is a magnitude
bet with no edge behind it. Measured at the trade:

      FLEX  reach +0.16 .. +0.28 on the strikes that paid
      FTAI  +0.51 and +0.72    both paid 3.06-3.41x
      VRT   -0.01 .. +0.73     all paid 1.87-3.35x

In PERCENT those same trades run -0.2% to +13.8% OTM, which looks scattered.
**The percentage is noise; the implied-move distance is tight.** Register as V5.

## 2. CLAUSE c EXCLUDES RETAIL BY CONSTRUCTION — a real defect, not a result

**The user: "if a few orders are institutions, we are looking for RETAIL."**

The `aggr == LONG` label requires **lean >= +0.80**. Measured on the set:

      cond       quoted  lean<0  lean=0  lean>0  median   p75
      a             195   47.7%    3.1%   49.2%   +0.00  +0.33   <- AUCTION
      (blank)       809   43.1%   10.3%   46.6%   +0.00  +0.79

**Auction-coded ('a') orders are 23.2% of the single-leg call tape and 91.8%
of them label INSIDE.** Price-improvement auctions fill retail INSIDE the
spread BY DESIGN ([[aggressor-lean-is-an-attribute]]), so a retail order can
essentially never satisfy clause c. The clause is a ROUTING filter, not a
conviction test - size does not separate the arms at all (LONG median $9,210
vs INSIDE $9,840; 11% vs 10% over $50k).

**The obvious relaxation does NOT work:** lean > 0 qualifies 46.7% of orders -
a coin flip, unusable as a clause. It does recover 7 cases including INSM
+14.8% and EFX +11.3% (two of the three UP10 cases clause c was discarding)
and TTMI -27.5%.

**So clause c must be REPLACED for auction fills, not relaxed.** The candidate,
named by the user: infer the buy from the OPPOSITE TRADE - an outright call
purchase with no offsetting put or stock print nearby. A tape-structure test
works on auction fills where a quote test cannot. NOT YET BUILT; clause c
stands as frozen until it is, and its known cost is recorded here.

**DATA QUALITY, newly found:** `lean` takes values to **+2.00 and -3.00**,
outside the +/-1 its definition allows. Those trades printed OUTSIDE the
quoted spread, so the NBBO at that timestamp does not bracket them and their
sign is UNRELIABLE. They have not been excluded anywhere. Exclude |lean| > 1
before signing.

## 3. MARK AT THE EVENT, NEVER AT EXPIRY — corrects a reading made this session

Held to expiry the three in-sample UP10 positions return **0.05x**; marked at
the post-event close they return **1.94x, +$570,881 on $609,019**. All three
stocks gave the whole gap back within three weeks:

      FTAI  +17.1% gap -> only +9.3% by expiry   1.26x at expiry, 3.28x at the event
      VRT   +16.5% gap -> +0.4%  by expiry       0.00x at expiry, 2.79x at the event
      FLEX  +11.6% gap -> -6.2%  by expiry       0.00x at expiry, 1.70x at the event

**THE EXIT IS THE TRADE.** Any payoff or breakeven figure in this theme must
mark at the post-event close. A "well-built position" screen computed at expiry
was run this session and is VOID for this reason. Intrinsic at the post-event
close UNDERSTATES, since 16-22 days of time value remained.

## 4. "FAR OTM WING LOST" WAS WRONG - SPOT AT THE TRADE, AGAIN

I reported FLEX's K95 purchases as a cheap far wing that expired worthless.
**They were bought at spot 89.91, i.e. +5.7% OTM, reach +0.28 - near the
money.** The stock then fell 12.5% to 76.52 before the event, and the gap to
93.05 stopped just short of 95. They died because the stock moved away from
them, not because the strike was far.

What FLEX actually shows: near-money calls bought at 90, the stock drops 13%,
and SIX TIMES AS MUCH bought near-money again at 77 ($395k vs $63k).
Accumulation into weakness, which reads as more conviction, not less.

**Fifth recurrence of the same error** ([[feedback-spot-at-the-time]],
[[feedback-always-show-expiry-and-spot]]). Never print a strike without the
spot at that trade beside it.

## 5. THE $400 FLOOR IS NOT BEING COLLECTED

`fill_quotes_all.py` is running as `fill_quotes_all.py 5000 ...` and argv[1]
is a premium floor that FILTERS the worklist. Coverage by band:

      $400-1,000   3.1%     $5,000-10,000    9.1%
      $1,000-2,500 3.1%     $10,000-25,000  38.8%
      $2,500-5,000 3.6%     $100,000+       51.3%

So ">= $400" in section 1 currently means ">= $400 among orders big enough that
we pulled a quote", and the entire $400-5,000 band is unquoted. Three UP10
cases (INSM, CLS, EFX) are invisible to the detector for want of a quote, not
for want of a signal. **The IB tick window is ~6 weeks and expired contracts
become unresolvable**, so this is a deadline, not a backlog
([[ib-tick-retention]]). Same bug class as the one already recorded in
`thin_def.py`: the floor was removed from the worklist and left in the command
line.

## WHAT THIS AMENDMENT DOES NOT DO

It does not change the primary pass line, any threshold in section 1, or the
in-sample reference in section 6. V5 (the reach band) joins V1-V4 as a
registered variant, scored beside the primary and never substituted for it.

---

# AMENDMENT 2 — 2026-11-13. THE FLOOR: $2,500 CLAUSE, $400 COLLECTION.

**The user: "I am not sure if 400 we need to consider... small fish?" and
"1 contract".** Correct. A $400 order is ONE CONTRACT at $4.20. Nobody takes
insider-trading risk for one lot, and section 1's clause b at $400 was too low.

## THE EVIDENCE, and the honest caveat about it

Qualifying orders per case, all clauses except the floor:

      FTAI   +17.1%   n=1   $15,960
      VRT    +16.5%   n=1   $7,216
      FLEX   +11.6%   n=3   $104,272  $108,499  $182,390
      CLH     +0.1%   n=3   $420  $470  $1,010            <- 1-2 contracts
      ALGN    +0.0%   n=4   $740  $835  $11,100  $15,400
      FIX     -9.0%   n=2   $7,600  $10,070

      floor       fires  UP10   up/dn       p
      >=$400          6  50.0%  3 / 0   0.0165
      >=$1,000        6  50.0%  3 / 0   0.0165
      >=$2,500        5  60.0%  3 / 0   0.0087   CLH drops out
      >=$5,000        5  60.0%  3 / 0   0.0087
      >=$10,000       4  50.0%  2 / 0   0.0600   VRT drops out - too high

**Every UP10 case's smallest qualifying order is >= $7,216.** The only case
that depends on sub-$1,000 orders is CLH, a FLAT false positive built on one-
and two-lot trades.

**CAVEAT, stated plainly: $2,500 was chosen AFTER seeing that it removes CLH.**
So the 60% / p=0.0087 figure above is NOT clean and must never be quoted as a
result. What makes the change defensible rather than fitted:
  1. **$2,500 is a pre-existing threshold**, already the absolute floor in
     FROZEN_accum. It was not invented today.
  2. **The economic argument is independent of these outcomes** - a one-lot
     stake returns ~$400 on a double, which is not a motive for fraud.
  3. The $10,000 row shows the floor is NOT monotone - too high costs VRT - so
     this is not "raise it until the number improves".

## CLAUSE b IS AMENDED

    was: premium >= $400
    now: premium >= $2,500 per order, ABSOLUTE
         (still NOT case-relative, still NO size ranking - section 1 unchanged
         on both, and both remain the reasons clause b was rewritten at all)

## COLLECTION STAYS AT $400 - DELIBERATELY WIDER THAN THE CLAUSE

`fill_quotes_all.py 400` was restarted 2026-11-13 21:2x. Collection and testing
are DIFFERENT decisions:

  * the IB tick window is ~6 weeks from the TRADE date, so once the 2026-10-06
    rows pass (~2026-11-17) the choice can never be revisited
    ([[ib-tick-retention]], [[collect-all-if-cheap]] - a staged floor left in
    place biased a sample once already)
  * 57,034 remaining rows at a measured 25/min = 38 hours, which fits inside
    the deadline, so the wider collection costs 15 hours and buys permanent
    optionality on where the floor belongs
  * the user predicted the consequence correctly: *"Fire set will be bigger but
    likely more contaminated with tiny trades."* That is exactly why the CLAUSE
    is $2,500 and the COLLECTION is $400.

## ALSO FIXED IN THE SAME RESTART: THE OUTCOME-DEPENDENT WORK ORDER

`fill_quotes_all.py` line 124 sorted the worklist by
`(BAND_ORDER, -order_prem)` with `BAND_ORDER = {UP10:0, UP_SOME:1, DOWN10:2,
DN_SOME:3, FLAT:4}` - **UP10 cases first.** Quote coverage therefore DEPENDED
ON THE OUTCOME (UP10 11.5% vs DOWN10 6.0%), and a detector that needs a quote
to fire could only fire on the better-covered arm. That is what turned a real
1.29x into a reported 2.30x this morning
([[quote-coverage-selected-on-outcome]]).

**Any outcome-aware sort has this effect at partial completion, which is the
only state a backfill is ever in.** Now sorted by `(trade date, sym,
-order_prem)`: outcome-neutral, and it matches the binding deadline because the
oldest trades are the ones about to become unrecoverable. Backup at
`fill_quotes_all.py.bak-20261113`. Verified after restart: the newest rows
written are trade date 2026-10-06, the oldest in the worklist.

---

# DEFERRED — 2026-11-13. EARLY EXIT: KEEP MONITORING THE FLOW.

**CORRECTED. The user: "No, I meant we will also continue to monitor options,
if say DOWN signal emerges when we are already long, and similar."** I first
recorded this as a PRICE stop. The primary mechanism is the OPTION TAPE: once
long, keep reading the flow, and treat a contrary spoor as the invalidation.

## THE PRIMARY FORM: THE CONFLICT VETO, EXTENDED IN TIME

`FROZEN_conflict.md` vetoes a case where both arms fire AT THE SAME MOMENT -
the user's rule, *"if a spoor RESOLVES in 2 directions simultaneously it is not
fired."* This extends it: the veto should run CONTINUOUSLY from entry to the
anchor, not once at fire time. A DOWN spoor appearing on day 2 of a 4-day hold
invalidates the thesis exactly as it would have blocked the entry on day 0.

    at entry      both arms fire -> do not fire  (existing veto)
    while open    DOWN arm fires -> EXIT          (this deferred rule)

**BLOCKED ON THE SAME THING THE VETO IS: there is no DOWN fire defined.** A
bought put is NOT a down fire ([[wing-asymmetry]] - puts are dominated by
protective BUYING, measured symmetric at 1.13x up / 1.33x down). Until the DOWN
arm exists this rule cannot be specified, only reserved.

**The data stream already exists** - `run_tns.py` collects the tape daily on
the forward watchlist - so monitoring an open position costs nothing new. What
is missing is the definition of what to monitor FOR.

## THE SECONDARY FORM: PRICE-PATH INVALIDATION

Also raised by the user and kept, but it is the weaker of the two: the option
mark falls on IV decay as well as on direction, so an option-price stop fires
on vol crush in a merely quiet case. A STOCK-path trigger in scale-free units
("adverse move > X% of the case's implied move") avoids that, and can be fitted
on the FULL RISK SET rather than on fires, since every scorable case has a
stock path - hundreds of observations instead of five.

## WHAT THE IN-SAMPLE FIRES SHOW ABOUT THE PRICE FORM
(5 cases - an illustration, not evidence)

```
  FIX   entry 68.50 -> 10-21 68.18 (-0%) -> 10-22 28.50 (-58%) -> event 6.05 (-91%)
        the stock fell 8.8% a FULL SESSION BEFORE the event
  FLEX  entry  6.05 -> 10-26  5.72 (-5%) -> 10-27  9.92 (+64%) -> event 15.50 (+156%)
  FTAI  entry  8.11 -> worst interim mark -1%                  -> event 25.20 (+211%)
  VRT   entry 21.50 -> no adverse interim mark                 -> event 51.00 (+137%)
  ALGN  entry  7.70 -> ONE session held, no room               -> event  3.43 (-55%)
```

**The loser telegraphed; the winners barely dipped.** Worst interim mark among
the three winners: -5%. FIX was -58% a session early. A corridor exists.

## THREE CONSTRAINTS, measured

1. **THE RULE IS GATED ON HAVING TIME.** The user: *"Of course, IF there is
   time. 1-2 days."* Entry-to-event windows on the in-sample fires:

        FTAI 4 sessions   FLEX 3   FIX 3   VRT 2   ALGN 1  <- no room

   So the gate is **>= 2 sessions between entry and the anchor**, which covers
   4 of the 5 fires. ALGN is excluded by it and its -55% is structural - and
   conveniently it is also the CHEAPEST loser, while FIX (-91%, the expensive
   one) had three sessions and was already -58% with a full session to go.
   **The rule is live exactly where it is worth most.**

   Note the gate is knowable AT ENTRY - the anchor date comes from the 8-K
   calendar ([[earnings-calendar-sec]]) - so it is a sizing input, not just an
   exit input: a fire with one session to run cannot be managed and might be
   sized smaller or skipped.
2. **THE PRIZE IS MODEST because the loss is already capped.** Converting one
   -91% into -58% is worth ~7 points of portfolio return on this sample
   (+72% -> ~+79%). Worth having; not transformative.
3. **A STOP LEVEL FITTED ON 5 CASES IS WORTHLESS.** The -5%/-58% corridor is
   defined by one loser and three winners. Choosing -40% because it sits in
   the gap IS fitting.

## THE ONLY HONEST WAY TO BUILD IT

Specify the trigger from MECHANISM and in SCALE-FREE units - e.g. "exit if the
underlying moves adversely by more than X% of the case's implied move between
entry and the anchor" - then test it on **the full risk set, not on fires**.
Every scorable case has a stock path, so that is hundreds of observations
instead of five, and the trigger can be fitted there without touching the fire
outcomes.

A stock-path rule also sidesteps the thing that makes an option-price stop
dangerous here: the option mark falls on IV decay as well as on direction, so a
-40% option stop fires on vol crush in a case that is merely quiet - which is
exactly ALGN, the case with no room to act anyway.

---

# AMENDMENT 3 — 2026-11-14. CLAUSE c: THE PROBLEM WAS THE OLD COLLECTOR, NOT THE MARKET.

AMENDMENT 1 §2 claimed clause c "excludes retail by construction" because
price-improvement auctions fill inside the spread and our aggressor test needs
lean >= +0.80. **That is true of the BACKWARD (October) corpus and FALSE of the
forward one.** Found 2026-11-14 when the user asked "we are not collecting tick
quotes only times and sales".

## WHAT THE FORWARD TAPE ACTUALLY CARRIES

`tns_live.csv`, 57,870 prints, dxFeed TimeAndSale:

      bid_price / ask_price        100%   the NBBO at the print
      aggressor_side               99.4%  BUY 28,445 / SELL 29,058 / UNDEF 367
      spread_leg                  100%   True 20,232 / False 37,638
      exchange_sale_conditions    100%   I 27,294 | g 14,809 | a 9,349 | f 4,388 ...
      lean                         98.7%

**dxFeed STATES the aggressor. There is nothing to infer.** And auction prints
are signed like any other: of the 9,349 `a`-coded prints, 4,842 are stated SELL
and 4,350 BUY, with only 157 UNDEFINED. The 23%-of-tape blind spot does not
exist going forward.

**Where it came from:** the October sealed set was built from IB
`reqHistoricalTicks`, one reconstructed quote per order, so the side had to be
GUESSED from where the price sat in the spread. That guess fails on auctions by
construction. The blind spot was a property of the collection method.

**Our lean computation is vindicated:** where both exist it agrees with the
stated aggressor **96.0%** of the time (54,546 agree, 2,254 disagree).

## CLAUSE c, RESTATED FOR THE FORWARD CORPUS

    was (IB era):   lean >= +0.80 from a reconstructed NBBO; no quote -> abstain
    now (forward):  aggressor_side == BUY, STATED by dxFeed, never inferred.
                    UNDEFINED (0.6%) -> abstain.

This matches `FROZEN_conflict.md`, which had it right from the start:
"aggressor == BUY, STATED by dxFeed, never inferred."

**Leg type likewise.** dxFeed states `spread_leg` directly, so clause a has a
stated test forward and does not depend on parsing condition codes. Keep the
code parse as the cross-check and for the venue detail
([[opra-condition-codes-give-leg-type]]); IB's dropping of the uppercase `I`
code — 46% of its tape — is another IB-only problem that does not apply here.

## CONSEQUENCES, INCLUDING ONE THAT CUTS AGAINST US

1. **The retail-exclusion worry is void forward.** AMENDMENT 1 §2 stands as a
   description of the October corpus only and must not be cited about the
   forward test.
2. **The quote-displacement signer is demoted to a BACKWARD-ONLY tool.** It
   validated well — 80.1% accuracy against a 60.4% majority baseline on 2,225
   short-gap orders, forward AUC 0.673 against backward 0.456 (so not a stale-
   quote artefact) and a permuted null of 0.500 / p95 0.513. It would roughly
   double the signable population in the October set. But it is now a way to
   squeeze the old sample, not a precondition for the test, and the old sample
   is the one we have agreed not to keep cutting.
3. **THE COST:** the two corpora sign trades by DIFFERENT METHODS. October
   infers from a reconstructed quote at lean >= 0.80; forward reads a stated
   field. Those do not select the same population — the October method is
   3x less likely to admit an auction print. **So the October in-sample
   reference in section 6 is NOT measured on the same definition the forward
   test will use**, and the two are not strictly comparable. The forward result
   stands on its own; the October numbers are a motivation, not a baseline.

---

# AMENDMENT 4 — 2026-11-14. CLAUSE c BECOMES BINARY. AND WHAT IS ACTUALLY LOAD-BEARING.

## THE CHANGE

    was:  lean >= +0.80, computed from a reconstructed NBBO at the trade
    now:  aggressor_side == BUY, STATED by dxFeed. No threshold. UNDEFINED
          (0.6% of prints) -> abstain.

This REPLACES the forward-corpus wording of AMENDMENT 3 §"CLAUSE c, RESTATED"
and goes further: it removes the threshold entirely rather than restating it.

## WHY, and it is a SEPARATION the spec had conflated

The user, 2026-11-14: *"Do you still think the LEAN is meaningful at all for our
purposes? Or simply tracing the trader buying calls near money suffices?"*

**The SIDE is indispensable. The LEAN'S MAGNITUDE is not.** Two different
things, and clause c was carrying both.

**The side cannot go.** Without it the detector does not weaken, it INVERTS:
the permissive version fired on 60% of DOWN10 and 0% of UP10, because the
largest call blocks before crashes are 54-92% calls, MOSTLY WRITTEN
([[call-blocks-before-crashes]]). The forward tape is almost exactly half each
way - 28,445 BUY against 29,058 SELL - so a call print carries no direction at
all until the side is known.

**The magnitude probably carries nothing.** lean >= +0.80 treats "paid 90% of
the way to the offer" as more convincing than "paid 60%", but lean is dominated
by the ROUTING CHANNEL, not conviction ([[aggressor-lean-is-an-attribute]]):
price-improvement auctions fill INSIDE the spread by design, so where in the
spread a fill lands says as much about which venue took it as about the trader.
A threshold on it is therefore a threshold on venue mix.

## WHAT THIS BUYS

1. **One fewer tuned parameter.** 0.80 was never derived; it was the level at
    which the `aggr` label happened to be assigned. Every threshold in this spec
    is a thing that could have been fitted, and this one is now gone.
2. **The retail channel stops being excluded by construction** - the defect
    recorded in AMENDMENT 1 §2, which AMENDMENT 3 showed was an IB-era artefact.
3. **The computed lean keeps two narrower jobs:** it is the ONLY option on the
    historical corpus, where no stated flag exists, and it cross-checks the
    stated field at 96.0% agreement.

## THE MINIMAL HONEST STATEMENT OF THE RULE

Stripped of everything not load-bearing, three things - and moneyness is NOT
one of them:

      somebody BOUGHT a call        side - without it we point backwards
      it OPENED a position          vs a dealer recycling contracts
      in a contract NOBODY HELD     which is what makes the opening test readable

**MONEYNESS IS A SANITY BOUND, NOT A SELECTOR.** It excludes strikes needing
+20% to pay, and deep ITM which is a stock substitute. That is all. Every band
from reach -0.25 to +0.75 returned the IDENTICAL set of fires, and a filter
whose output does not move when its threshold moves fourfold is not selecting on
that dimension. LKQ bought at-the-money calls and fell 22.5%; no moneyness band
removes it. V5 in AMENDMENT 1 stays REGISTERED but should not be read as a
discriminator.

**AND THE THREE ARE NOT INDEPENDENT.** Dormancy is what licenses the opening
test: open interest is one number per contract per day, so in a busy contract
"the build covers my order" can be satisfied by other people's trades entirely
(61% of large orders are under 30% of their contract-day,
[[daily-oi-cannot-describe-a-tick]]). Inside the dormancy gate our qualifying
orders ran a median 38% of their contract-day against 18% for large orders
generally. **Loosening dormancy to buy sample size silently invalidates the
attribution** - which is why OI <= 250 let all four DOWN10 cases back in.

## THE MECHANISM FOR THE DOWN-SIDE EXCLUSION, which was previously unexplained

Section 11's attrition showed the opening test removing 5 of 7 DOWN10 cases and
I had no account of why. The dealer-hedging chain supplies it.

An informed PUT buyer's dealer is SHORT a put, which is LONG delta. To hedge:
short stock for delta, then BUY A CALL to kill the vega and gamma the stock
cannot touch, then short more stock. End state short 100 shares, long a call,
short a put - a conversion. **So an informed PUT purchase generates downstream
CALL BUYING**, and dealers do appear as the aggressor because buying vega back
is urgent.

That is almost certainly what NOW (-26.9%, 100 trader-initiated long calls),
FTNT (-20.2%, $222k), COIN (-10.7%) and ILMN (-18.6%) were.

**The opening test catches it because a hedge RECYCLES contracts while a bet
CREATES them.** A dealer buying a call buys it from another dealer or from
someone closing, so net OI does not rise by his size. This makes clause d the
second load-bearing clause after the side, not one of five.

(The mirror also holds and matters for the eventual DOWN arm: an informed CALL
buyer's dealer buys PUTS and BUYS stock. So some put buying ahead of UP moves is
dealer flow, which is part of why bought puts measured symmetric at 1.13x up
against 1.33x down. A real bearish view buys puts and SELLS stock; the dealer
buys puts and BUYS stock. The `o` and `p` condition codes flag options+stock
packages directly, so the separation may be observable.)

## UNCHANGED

The PRIMARY pass line, the dormancy thresholds, the $2,500 floor, the
d+1-strictly-pre-anchor requirement, and the section 6 in-sample reference.

---

# AMENDMENT 5 — 2026-11-14. SCORING CONVENTION: BANDS REPORT, CONTINUOUS DECIDES.

**The user: "no intermediate bands, but do some continuous measure"** then
"sure" to making it the convention. `score_continuous.py`.

## WHY NOT MORE BANDS

Every band edge is a threshold and every threshold is a degree of freedom. The
risk set is 39 cases with 6 UP10 and **ZERO UP_SOME**, so splitting the up side
into UP5/UP10/UP15 gives cells of 2-3 - below the MIN_ARM=8 floor imposed in
section 4 precisely to stop degenerate bootstraps. It would buy resolution the
sample cannot support and add a max-stat correction for choosing among them.

## THE CONVENTION

    BANDS       UP10 / UP_SOME / FLAT / DN_SOME / DOWN10 stay, for REPORTING
                only. They show the shape of a fire set at a glance, which is
                what they are good at.

    PRIMARY     the CONTINUOUS outcome: log(1 + gap/100).
    STATISTIC   mean difference, fires vs not-fired, AND the rank AUC.
                LOG because a +/-X% band is not symmetric in return space - a
                symmetric cut slightly over-counts the down side
                ([[earnings-reaction-base-rates]]).

    NULL        WITHIN-DATE permutation, never case-level. Cases on one date
                move together; a case-level shuffle took the banded p from
                0.103 to 0.037 purely by pretending independence
                ([[count-independent-dates]]).

    ECONOMICS   trade return from REAL OPTION CLOSES - entry at the d+1 close
                (earliest actionable, OI publishes a session late), exit at the
                post-event close. Reported for the fires only, since that is
                where a position exists. **NEVER mark at intrinsic**: a flat
                case kept 45% of its premium with 22 days to run, and intrinsic
                forced it to -100% while understating the winners too.

## MEASURED 2026-11-14, risk set 39 cases / 9 dates, 6 fires

```
  A. LOG GAP
     fires      mean +4.9%   median +5.7%
     not fired  mean -3.3%   median -1.0%
     difference +8.1 pt of log return     rank AUC 0.662
     WITHIN-DATE permutation, 20,000 draws:
       mean-difference p = 0.0585     rank AUC p = 0.0649

  B. TRADE RETURN
     FTAI +211%   VRT +137%   FLEX +156%   ALGN -55%   STT -68%   FIX -91%
     +48% equal-weighted
     winners 3 mean +168%   losers 3 mean -71%   breakeven 30%   observed 50%
```

**The continuous test is STRONGER than the banded one on the same data** -
p=0.059 against p=0.103 - which is the power gain from not discarding
everything except "was it above 10%".

## TWO LIMITS ON THAT p-VALUE, both stated so it is not over-read

1. **The permutation IS the ceiling for this statistic**, so no further
    correction applies to the test itself. But it does **NOT** account for how
    the CLAUSES were chosen - they were developed on this data across roughly
    thirty cuts on 2026-11-13/14. The honest figure including clause selection
    is worse and is not quantifiable, because the search was not systematic
    enough to permute.
2. **AUC 0.662 sits at the search ceiling** recorded in
    [[search-noise-floor]] (0.56-0.65 for best-of-six searches). Different
    quantity - this is a single statistic with its own null - but a useful
    reminder of the scale.

## AND THE SECOND FRESH OBSERVATION WENT AGAINST US

The quote backfill added STT (-4.1%) as a sixth fire. Equal-weighted return
fell +72% -> +48%, winners/losers went 3-2 to 3-3, banded UP10 precision
60% -> 50%. Both enrichments so far have moved the result down. That is the
expected direction if the original 3-of-5 was partly luck, and it is the reason
nothing here is called a finding.

# AMENDMENT 6 — 2026-11-14. THE dOI FIELD IS NOT TRUSTWORTHY. ADD A CONSISTENCY GATE.

## THE DEFECT, measured on 8,823 contract-sessions in tns_oi.csv

`|dOI| <= volume` is ARITHMETIC, not an assumption: every trade has a buyer and a
seller, each independently opening or closing, so open interest cannot move by
more than the contracts that changed hands. It fails on 7.7% of contract-sessions.

Adding the PRIOR session's volume explains 75.8% of the failures (two priors 89.4%).
So the mechanism is not noise: for some contracts the OI update LANDS ONE SESSION
LATE. The clearest cases are unambiguous.

    sym   strike  session      vol(d)     dOI   vol(d-1)
    NTNX  C65     2026-11-10        1   +1009       1049
    LUNR  C13     2026-10-28        1    +632        644
    S     P21.0   2026-11-03        1    +394        397
    BBWI  C25.0   2026-11-03        1    +435        637

Ruled out: session-wide staleness (no session has >26% of contracts unchanged) and
exercise/assignment (77% of failures are POSITIVE, and there is no concentration
near expiry: 3.8% at 0-2 dte against 9.8% at 61+).

IT IS WORST WHERE WE OPERATE. By session volume: 26.0% at volume 1-5, 2.8% at 6-20,
0.7% at 21-100, 0.1% above 100. By prior OI: 20.8% at OI 1-5, 13.5% at 6-20, 4.7%
above 1,000. The detector reads only dormant, quiet cells.

## WHY A LATE UPDATE IS WORSE THAN A MISSING ONE

Clause d reads dOI(d) for an order on day d. A displaced update does two things:
  * a genuine opening order on day d reads dOI ~ 0 and is MISSED
  * a TRIVIAL order on day d+1 inherits day d's build and PASSES ON THE WRONG DAY
The second manufactures exactly our signature - a dormant contract showing a large
position build - on a session where almost nothing traded.

## THE GATE

A cell is UNREADABLE when `|dOI(d)| > volume(d)`. An order in an unreadable cell is
UNSCORABLE: it leaves the risk set, it does not become a negative. Both fields are
already on disk; this needs no new collection.

## MEASURED ON THE OCT SEALED SUB-$100B POOL

    order-cells with both dOI and volume        2613
    |dOI| > volume                                37   (1.4%)
    restricted to DORMANT cells                   10 of 301   (3.3%)
    restricted to cells that WOULD FIRE           10 of 216   (4.6%)

    effect: drops 8 call orders and 7 put orders
    UP arm   risk 39 -> 39, fires 7 -> 7      UNCHANGED
    DOWN arm risk 31 -> 30, fires 4 -> 3
    post-veto UP fires 5, 3 UP10, 0 DOWN10, precision 60%   IDENTICAL BEFORE AND AFTER

The 1.4% here against 7.7% on the forward tape is CONSISTENT, not contradictory: these
cells are pre-filtered to premium >= $2,500, which selects busy contracts, and the
defect concentrates on quiet ones.

VERDICT: the gate is INERT on this sample for the UP arm. It is adopted anyway, because
it removes a failure mode that is arithmetically certain rather than estimated, it costs
8 orders out of 2,613, and the sample is too small to have exercised it. It is NOT
presented as an improvement to any result.

# AMENDMENT 6a — 2026-11-14. THE SAMPLE MOVED AGAIN, AND DOWNWARD.

AMENDMENT 5 recorded 6 fires and the conflict veto gave 4 fires at 75% precision.
THAT IS NOW STALE. The quote backfill resolved more orders during the day and DOV
2026-10-22 entered as a SEVENTH call fire. DOV went -2.2%.

    post-veto UP fires 5: FTAI +17.1, VRT +16.5, FLEX +11.6, ALGN +0.0, DOV -2.2
    3 UP10, 0 DOWN10 -> precision 60% against a 15.4% risk-set base rate
    vetoed (both arms): FIX -9.0, STT -4.1

So precision has gone 60% (5 fires) -> 50% (6 fires) -> 75% (post-veto, 4 fires) ->
60% (post-veto, 5 fires) in one day, purely from quote arrival. THE POINT IS NOT THE
NUMBER. It is that a 4-to-7-fire sample cannot support a precision estimate at all, and
every enrichment so far has moved it DOWN - the third consecutive time.

## WHAT DOV EXPOSES, and it is NOT the consistency defect

DOV's cell is internally consistent. It fires on an order of FOUR LOTS, $3,080, against
a dOI of +339. The order is 1% of the build it is being credited with.

    case     gap     lots     dOI   lots/dOI   premium
    FTAI  +17.1%       21      28        75%     15960
    VRT   +16.5%        4      11        36%      7216
    FLEX  +11.6%      158     419        38%    104272
    ALGN   +0.0%       22      32        69%     15400
    DOV    -2.2%        4     339         1%      3080
    STT    -4.1%        5       6        83%      3350
    FIX    -9.0%        1       3        33%     10070

This is [[daily-oi-cannot-describe-a-tick]] in its purest form: clause d asks whether the
CONTRACT-DAY opened positions, and then attributes that to whichever order we happened to
be looking at. A 4-lot order did not build 339 contracts.

## REGISTERED VARIANT V6 — SHARE OF THE BUILD. NOT ADOPTED.

    clause: lots / dOI >= S, for S to be fixed BEFORE scoring

At S = 0.25 this removes DOV and keeps the other six. THAT IS FITTED - the threshold was
chosen by looking at the table above, on a 7-fire sample, and 0.25 sits in the gap between
DOV's 1% and FIX's 33% precisely because I put it there. Every chain has a sweet spot
([[feedback-sweet-spot-is-guaranteed]]).

It is registered, not adopted. To earn adoption it needs: S fixed in advance, scored on
cases collected AFTER today, against the permuted ceiling and not against 0.5. The prior
reason to believe it is mechanical rather than statistical - an order cannot open
positions it did not trade - which is why it is worth registering at all.

# AMENDMENT 7 — 2026-11-14. CLAUSE b REPLACED. THREE SIZE FLOORS, NOT ONE DOLLAR FIGURE.

## WHAT WAS WRONG

Clause b was a single ABSOLUTE DOLLAR floor, raised $400 -> $2,500 earlier today. The
user, 2026-11-14: "I never agreed that 1 contract should make a fire" and "Premium 400
was for collection only, also I was just trying to get more fires."

BOTH CORRECTIONS ARE RIGHT AND THE SPEC HAD ALREADY CONCEDED THE FIRST IN WORDS. Line
462 of this file reads "Nobody takes insider-trading risk for one lot" - and then
enforced only dollars. A dollar floor does not exclude one-lot orders, it excludes CHEAP
ones. FIX fired on ONE CONTRACT at $10,070, because the strike was $1,520. It cleared a
$2,500 dollar floor four times over.

The $400 figure also never belonged in a detection clause at all. It was the COLLECTION
threshold (thin_def.MIN_PREMIUM), imported into clause b by mistake.

## CLAUSE b, REPLACED

    b1. PER-ORDER PREMIUM   >= $1,000       admission. Deliberately LOW so a campaign
                                            spread across strikes or sessions is not
                                            missed one order at a time.
    b2. PER-ORDER LOTS      >= 2 contracts  a single contract is not a position someone
                                            takes insider risk for, at ANY price.
    b3. CASE TOTAL PREMIUM  >= $1,000       summed over every order that passes all
         ** LOWERED 2026-11-15, was $2,500 ** clauses. It is now identical to b1, i.e.
                                            b3 no longer binds on a single-order case
                                            and only binds a case whose orders are each
                                            under $1,000 in total. See Amendment 29c.

b1 is admission, b3 is materiality. The pair is what lets the rule reward a strip without
admitting noise - the user, earlier: "It DOESN'T HAVE to spread across many sessions and
strikes, but if it does it's not bad."

## MEASURED, same pool, with AMENDMENT 6's consistency gate and the AMENDMENT 5 veto

    call risk set  40 cases / 9 dates   UP10 base 15.0%
    put  risk set  35 cases             DOWN10 base 20.0%
    call fires 6 | put fires 3 | cross-fire VETOED 1

    fire        gap  nord  total prem   lots      dOI lots/dOI
    FTAI     +17.1%     1      $15960     21      +28     75%
    VRT      +16.5%     1       $7216      4      +11     36%
    FLEX     +11.6%     3     $395161    632     +844     75%
    ALGN      +0.0%     2      $26500     37      +32    116%
    DOV       -2.2%     1       $3080      4     +339      1%
    vetoed: STT -4.1%

    POST-VETO: 5 fires, 3 UP10, 0 DOWN10 -> 60% against a 15.0% base
    continuous: fires +8.3% vs others -3.0%, diff +0.1105 log
    within-date permutation p = 0.0359   (5 fires on only 3 DATES)

## WHY THIS IS THE LEAST-FITTED VERSION OF THE RULE SO FAR

It lands at 60% - EXACTLY where the old $2,500/1-lot config was. Three clauses changed
and precision did not move. That is the best possible circumstance for adopting them,
because none can be accused of having been chosen for effect.

Two specific non-fittings worth recording:
  * $2,500 was chosen for the total floor when the sweep showed $5,000 reading 75% and
    $0 reading 80%. The HIGHER-scoring options were both declined.
  * the lot floor was set at 2, the minimal faithful reading, when the sweep showed 10
    and 20 reading 67%.
The total-floor sweep is non-monotone noise anyway - 80, 60, 75, 67, 67, 50, 100 - and
the risk set shrinks at every step, so each column is a different sample.

## THREE THINGS THIS DID NOT FIX, stated so they are not forgotten

1. THE VETO NOW RESTS ON ONE CASE. FIX is removed by b2 rather than by cross-firing, so
   STT is the only remaining cross-fire. This morning's "the veto removes both losers"
   is down to one. The veto is NOT weaker as a mechanism - it is less evidenced.
2. DOV SURVIVES EVERYTHING. 4 lots, $3,080, against a dOI of +339 - 1% of the build.
   Size floors cannot touch the attribution problem; only V6 would, and V6 is fitted.
3. ALGN's lots/dOI IS 116%, more lots than the net OI build. Legal - some orders in the
   contract-day offset - but it shows the same attribution looseness from the other side.

## STILL FIVE FIRES ON THREE DATES

Every number above is an illustration of arithmetic, not a measurement
([[count-independent-dates]]). The forward corpus is the test.

# AMENDMENT 8 — 2026-11-14. OCC RECONCILES THE OI FIELD. THE LEVEL IS SOUND.

AMENDMENT 6 adopted a gate without knowing WHICH way the defect ran: does dxFeed
invent numbers, or does the right number arrive late? OCC settles it. OCC is the
CLEARING HOUSE - its open interest is definitive, not a vendor copy - and
series-search is free, unauthenticated and takes 0.4s per symbol. See occ_check.py.

## MEASURED, the 77 questionable cells, date-aligned

dxFeed's 2026-11-13 observation against OCC on 2026-11-14, one session apart:

    questionable cells               n= 24   median abs diff 2   median relative 1.1%   88% within 5%
    CONTROL, same names, no defect   n=311   median abs diff 5   median relative 1.8%   69% within 5%

THE QUESTIONABLE CELLS MATCH THE CLEARING HOUSE BETTER THAN THE CONTROLS DO. The
worst offenders are exact:

    INSM  C110   dOI +769 on a volume of 648   dx 4910   OCC 4910   +0
    MXL   P70    dOI   +3                      dx 3105   OCC 3105   +0
    MXL   P75    dOI  +11                      dx 3013   OCC 3013   +0
    ILMN  P240   dOI -347                      dx  336   OCC  335   -1
    RGLD  P230   dOI  +45                      dx  357   OCC  358   +1

The residual large gaps (COIN +563, TWLO +439, VRT +110) are all actively traded
contracts, i.e. one session of real movement.

## CONCLUSION

THE dxFeed OI LEVEL IS CORRECT. NOTHING IS FABRICATED. The 7.7% defect is purely a
one-session TIMING DISPLACEMENT. Three consequences:

  1. No running OI, no second vendor and no new collection are needed. That line of
     work is CLOSED. The field is accurate; only differencing it across a SINGLE
     session is unsafe.
  2. AMENDMENT 6's gate stays - the dOI ATTRIBUTED TO THAT SESSION is still wrong,
     so the cell is still unreadable for a per-session test.
  3. BUT THE GATE IS NOW SECOND-BEST. It discards correct data. Differencing over TWO
     sessions, `OI(d+2) - OI(d)`, captures the same build and recovers all 77 cells.

## REGISTERED VARIANT V7 — TWO-SESSION dOI WINDOW. NOT ADOPTED.

    clause d becomes:  OI(d+2) - OI(d) >= the order's own lots,
                       with d+2 still strictly pre-anchor

WHAT IT BUYS: the 77 dropped cells come back, and the one-session displacement stops
mattering because the window straddles it.

WHAT IT COSTS, and this is why it is not adopted blind:
  * the window can no longer distinguish an order on day d from one on day d+1, so
    attribution gets COARSER - and attribution is already the weakest clause
    ([[daily-oi-cannot-describe-a-tick]], and DOV at 1% of its build).
  * requiring d+2 < anchor costs ANOTHER pre-anchor session. The detector is already
    blind to the last one. This would make it blind to the last two, in a 10-day window.
Decide on the forward corpus, where both windows can be scored on the same cases.

# AMENDMENT 9 — 2026-11-14. RETRACTION: THE MECHANISM IN AMENDMENT 6 IS WRONG.

AMENDMENT 6 recorded the cause as "a per-contract OI update LANDING ONE SESSION LATE"
at the vendor. THAT IS NOT SUPPORTED. The user asked the question that broke it: the tape
and the daily OI are collected by SEPARATE mechanisms - a live stream during the session,
and a post-close daily-candle fetch that is APPEND-ONLY and never rewrites a stored row
(tns_oi.py: `if (k, d) in have: continue`, file opened "a").

## THE TEST, 7,428 contract-sessions where both conventions are computable

Classify each session by which differencing convention satisfies |dOI| <= volume:

    OI(d+1)-OI(d)   OI(d)-OI(d-1)      count    share
    next-OK         same-OK             5175    69.7%   both work - indistinguishable
    next-OK         same-BAD            1739    23.4%
    next-BAD        same-OK              478     6.4%   OUR convention is the wrong one
    next-BAD        same-BAD              36     0.5%   genuinely broken

93.0% OF THE "IMPOSSIBLE" CELLS ARE RESCUED BY THE OTHER CONVENTION. Only 36 cells in
7,428 - 0.5% - fail both. NTNX C65 2026-11-10: our rule gives +1009 on a volume of 1;
the same-day rule gives +0.

## WHAT IS ACTUALLY GOING ON

A +/-1 SESSION AMBIGUITY in WHICH CLOSE the stored open interest refers to, varying
CONTRACT BY CONTRACT, frozen in place by an append-only file that never re-reads a row.
The flip rate is FLAT across sessions (4-13%, with 2026-11-09 at 0.0%), so it is a
per-contract property and not a bad-collection-day property.

This is consistent with, and explains, the OCC result in AMENDMENT 8: the LEVELS are
right because the data is not corrupt. Only the per-session DIFFERENCE is ambiguous.

## CONSEQUENCES

  * The 7.7% "defect rate" in AMENDMENT 6 is an ARTEFACT of imposing one global
    convention. The true broken rate is 0.5%.
  * AMENDMENT 6's gate still functions, but for a different reason than stated, and it
    is now clearly WASTEFUL: it discards 478 cells whose data is fine.
  * V7 (two-session window) is promoted from fallback to the NATURAL REPAIR, because a
    window spanning d-1 to d+1 is agnostic to which close the figure refers to.
  * NEW REGISTERED VARIANT V8 - EITHER-CONVENTION: accept the cell if either
    OI(d+1)-OI(d) or OI(d)-OI(d-1) satisfies the identity, and use whichever does.
    Recovers 478 of 514 without widening the window. NOT adopted - it introduces a
    per-cell choice, and a per-cell choice made after seeing the volume is a fitted
    choice unless the rule for choosing is fixed in advance.
  * COLLECTION FIX, independent of all of the above: tns_oi.py should RE-FETCH and
    OVERWRITE recent rows rather than skipping any (contract, date) it already holds.
    The append-only rule was written for resumability and it is freezing a provisional
    value. This is a straightforward bug and does not need a variant.

# AMENDMENT 10 — 2026-11-14. BOTH MECHANISMS REFUTED. THE FIELD ITSELF IS AMBIGUOUS.

AMENDMENT 9 blamed our append-only collector for freezing a provisional OI value.
TESTED AND REFUTED. oi_refetch.py re-read every settled daily candle for all 614
contracts in tns_oi.csv and rewrote the file preferring the fresh value:

    OI unchanged   11340
    OI CHANGED       136   (1.2%)
    new rows        2095   <- rows the append-only version never captured at all
    not re-served     40

The corrections are real but they do NOT remove the ambiguity:

    file                             n    both OK  next only  same only  NEITHER
    BEFORE (append-only, frozen)  7428      69.7%      23.4%       6.4%     0.5%
    AFTER  (re-fetched, settled)  8696      69.8%      23.5%       6.3%     0.4%

Our global convention fails on 6.9% before and 6.7% after. UNCHANGED.

## SO THE SCORE ON MECHANISMS IS 0 FOR 2

  1. "the vendor publishes one session late"   REFUTED by OCC - the LEVELS are right,
     median 2 contracts on exactly the suspect cells (AMENDMENT 8).
  2. "our append-only file froze a provisional"  REFUTED by the re-fetch above.

WHAT IS LEFT is the plain reading: dxFeed's daily-candle `open_interest` does not
consistently refer to one specific close. For ~6-7% of contract-sessions it refers to
the other one, contract by contract. THE FIELD CANNOT BE SAFELY DIFFERENCED ACROSS A
SINGLE SESSION, and no amount of re-collection changes that.

## THE CLEAN SOURCE: occ_daily.py

OCC is the clearing house and series-search returns a SNAPSHOT AT READ TIME. We choose
the read time and record it, so there is no convention to infer - two snapshots taken
at the same hour on consecutive days differ by exactly one session's settlement. dOI
becomes a difference between two things WE timestamped.

It also returns EVERY listed series for an underlying, so it cannot miss the strike
that mattered - unlike the candle path, which only sees contracts we subscribed to.

First snapshot taken 2026-11-14T22:32:42Z: 17 underlyings, 8,252 series, 22 expiries,
61% with OI > 0, in ~13 seconds. -> OCC_oi_perday.csv

ITS ONE HARD CONSTRAINT: CURRENT SNAPSHOT ONLY. Every date parameter is silently
ignored, so THIS CANNOT BE BACKFILLED. A day not collected is lost permanently - the
same constraint as the tape, and the same reason it must be scheduled rather than run
by hand.

## WHAT THIS DOES AND DOES NOT FIX

FIXES: every case collected from 2026-11-15 onward gets an unambiguous dOI.
DOES NOT FIX: the October sample. Its ~6.7% ambiguous cells are permanently
ambiguous, because OCC cannot be read retrospectively. For that sample the only
options remain V7 (two-session window) and V8 (either-convention).

# AMENDMENT 11 — 2026-11-14. THE CANDLE IS STAMPED AT 00:00 UTC. THE FIELD IS NOT REPRODUCIBLE.

The user, 2026-11-14: "May it be that the feed was across midnight at some point? ...
Mind you this is the most likely scenario." MEASURED, and it is the leading explanation.

## THE STAMP

Probed 265 daily option candles direct from dxFeed:

    00:00 UTC   257     the real candles
    22:43 UTC     8     live partials, volume None and open_interest None

00:00 UTC in BOTH DST eras - the stamp does not shift across 2026-11-01, so it is not a
local-time stamp. It is a bare DATE MARKER sitting exactly on the midnight boundary,
and it carries NO time-of-day information about when the OI was sampled.

## WHY THAT STRUCTURALLY PRODUCES A LAG

00:00 UTC on date d is 19:00-20:00 ET on d-1. OPRA publishes open interest OVERNIGHT,
roughly 02:00-06:00 ET. So AT THE CANDLE'S OWN NOMINAL INSTANT the freshest published
figure is end of d-2. A field attached to that instant has every reason to sit a
session behind, and nothing in the timestamp distinguishes "the value as of the stamp"
from "the value as of the read".

## OUR DATE ASSIGNMENT IS STILL CORRECT

Volume pins it. Candle volume for date d against tape volume at shifts:

    shift   cells  exact  exact %
    -1        715     20     2.8%
     0       1304   1258    96.5%
     1       1160     33     2.8%

Zero stored dates fall on a weekend. tns_oi.py line 85 is right.

## THE DECISIVE FACT: THE FIELD IS NOT REPRODUCIBLE ACROSS READS

The same date-stamped candles, read on the evening of each session versus re-read once
on 2026-11-14 22:30Z. Of the changed rows with a value at both reads (n=32):

    OLD == NEW at d-1   one session behind      8  (25.0%)
    OLD == NEW at d-2                           1  ( 3.1%)
    OLD == NEW at d+1   old read was AHEAD      7  (21.9%)
    OLD == NEW at d+2                           1  ( 3.1%)
    no neighbour match - genuine revision      15  (46.9%)

8 vs 7 vs 15 CANNOT distinguish mechanisms and no claim is made about which dominates.
What IS established needs no mechanism: THE SAME CANDLE RETURNS DIFFERENT OPEN INTEREST
AT DIFFERENT READ TIMES. No differencing convention can be made safe on an input that
is not stable.

## CONSEQUENCE

This is the justification for occ_daily.py that AMENDMENT 10 reached for the wrong
reason. The point is not that OCC is more authoritative, though it is. It is that WE
STAMP THE READ OURSELVES, at a chosen hour after publication, so the value's vintage is
RECORDED rather than inferred from a midnight marker that carries no time of day.

# AMENDMENT 12 — 2026-11-14. OPEN/CLOSE INFERENCE FROM THE TAPE: NULL.

The user asked for the test directly: infer open/close per print, then check the
inferred net against dOI. 1,028 contract-sessions with tape coverage and a
next-session OI. Scored against the NULL predictor, which assumes nothing opens.

    dOI_hat = 0  (NULL: nothing opens)           med |err|  8   within 20%  29.9%
    dOI_hat = buy volume only                    med |err|  9   within 20%  32.1%
    dOI_hat = max(0, volume - 2*prior OI)        med |err|  8   within 20%  31.0%
    dOI_hat = volume - spread legs               med |err| 12   within 20%  27.1%
    dOI_hat = buy - sell (aggressor imbalance)   med |err| 13   within 20%  24.1%
    dOI_hat = volume  (all opening)              med |err| 17   within 20%  20.8%

NOTHING BEATS GUESSING "NO CHANGE". Assuming all volume opens is the WORST predictor,
twice the null's error. Aggressor imbalance is second worst - a customer sell is as
likely to be WRITING as closing, so direction carries no open/close information.

WHY: median dOI is 3 contracts against median volume of 25. Most trading leaves open
interest nearly untouched, so the null is strong and any inference has to beat it.

THE ONLY CELL WHERE THE TAPE PINS dOI: prior OI <= 5 and volume > 2x prior OI - 67%
within 20% of volume, but n = 9. Not a basis for anything.

dOI/volume by prior OI, for the record: 0.77 at OI 1-5, 0.67 at 6-20, 0.50 at 21-100,
0.20 at 101-1,000, 0.11 above 1,000.

CLOSES THE LINE. Three independent routes now say the same thing: the tape cannot
substitute for open interest (AMENDMENT 10), the field is not reproducible across reads
(AMENDMENT 11), and open/close cannot be inferred (here). occ_daily.py is the answer,
not cleverer tape work.

# AMENDMENT 13 — 2026-11-14. AGGRESSOR-AWARE OPEN/CLOSE INFERENCE: ALSO NULL.
# AND dOI IS LOAD-BEARING, SO THE FIELD QUALITY MATTERS.

The user's construction, correctly specified: use the AGGRESSOR DIRECTION together with
the inventory constraint, print by print. A BUY can only be closing if a short exists to
cover; a SELL only if a long exists. Walk the session chronologically, seed the prior OI
as customer longs/shorts, and net the opens against the closes.

    variant                                      med |err|   sign   within20
    NULL: dOI_hat = 0                                  8.0   36.0%     29.9%
    volume (all opens)                                17.0   64.0%     20.8%
    aggressor+inventory, prior OI 100% long           12.5   51.2%     24.3%
    aggressor+inventory, prior OI 50/50               29.0   39.4%      8.0%
    aggressor+inventory, prior OI 100% short          12.5   51.2%     23.3%
    aggressor+inventory, 50/50, spread legs dropped   22.0   39.6%     14.1%
    aggressor+inventory, prior OI treated as 0         9.0   64.1%     33.3%

The best variant edges the null on within-20% (33.3% vs 29.9%) and LOSES on median error.
Its 64% sign accuracy is worthless - OI mostly rises, so any positive predictor scores 64%.
By band it loses to the null EVERYWHERE: 29% vs 46% at OI 1-20, 10% vs 43% at 21-100,
7% vs 29% at 101-1,000, 4% vs 21% above 1,000.

WHY IT FAILS, structurally: the inventory constraint only bites when prior OI is small
relative to the order. In this universe, when prior OI is small there is almost no volume
to classify, and when there IS volume the prior OI is large enough that virtually any
trade could be a close. The constraint never binds where it would help.

## THE FLIP SIDE, and it is the important half

Tested whether dormancy makes clause d redundant - i.e. whether a BUY on a contract
nobody holds must be opening. IT DOES NOT.

    orders passing leg + premium + lots>=2 + quote says BOUGHT
                     dOI >= lots   dOI < lots   total
    DORMANT                   10           10      20
    not dormant               66           44     110

    dropping clause d:  7 fires at 57% -> 11 fires at 36%

Dormancy is OI <= 40, NOT zero, so a position IS available to close. And `dOI >= own
lots` is not an open/close test at all - it asks whether the position SURVIVED
OVERNIGHT, which is strictly stronger. A 20-lot buy in a contract whose OI rose 2 was
matched off by someone else closing.

CONCLUSION: open/close cannot be inferred, it must be MEASURED, and the measurement is
load-bearing. That is the case for occ_daily.py - not tidiness, but that the clause
doing most of the discrimination rests on a field with a 5.4% contradiction rate.

# AMENDMENT 14 — 2026-11-14. REGISTERED VARIANT V9: PROVE THE OPEN, DO NOT ESTIMATE IT.

The user's construction: "Assume it was opened, track, if does not reconcile, try again
until it does, possible?" - i.e. CONSTRAINT SATISFACTION rather than estimation. Yes,
possible, and it is the first thing all evening that beats a null.

## THE FORMULATION

Each print in a contract-session contributes exactly one of:
    +size   both counterparties opened          OI rises
     0      one opened, one closed              OI unchanged
    -size   both counterparties closed          OI falls
Solve for the set of labellings whose signed total equals the OBSERVED dOI. Then ask not
"what is the answer" - there are many labellings - but WHETHER THE ORDER'S LABEL IS
FORCED: does any feasible labelling have it CLOSING?

Implemented as a reachability DP over achievable sums of the OTHER prints. The order
must have opened iff (dOI - size) is reachable and (dOI + size) is not.

## MEASURED, 904 contract-sessions with full print-level tape

    largest print FORCED to be OPENING    299  (33.1%)
    a labelling exists where it closes    462  (51.1%)
    no labelling reaches dOI at all        71  ( 7.9%)   tape and OI contradict

AND IT IS STRONGEST EXACTLY WHERE WE OPERATE:

    prior OI            n   FORCED open   ambiguous   forced close   infeasible
    OI 1-40 DORMANT   122          43%         41%             0%          16%
    OI 41-100         108          40%         49%             2%           9%
    OI 101-1,000      449          33%         56%             5%           6%
    OI >1,000         247          24%         64%             6%           6%

On dormant contracts the big print is PROVABLY opening 43% of the time and provably
closing NEVER. Where the arithmetic decides, it decides in our favour.

By print count: 1 print 13% forced / 72% INFEASIBLE; 2-3 37%; 4-9 37%; 10-29 37%;
30+ 18%. Ambiguity grows with print count, as it must.

## V9 — NOT YET ADOPTED

    clause d becomes: no feasible open/close labelling of the session's prints that has
                      THIS ORDER closing can reach the observed dOI.

WHY IT IS BETTER THAN `dOI >= own lots`: that heuristic can be satisfied by coincidence -
someone else's build credits our order (DOV: 4 lots against a dOI of +339, 1% of the
build). V9 cannot be satisfied by coincidence. It is a proof, not an estimate.

WHAT STOPS ADOPTION TODAY:
  1. Measured on the LARGEST print. Our order is usually the largest but not always -
     DOV's firing order was 4 lots inside a 339 build, where V9 would test the wrong
     print. The clause must be stated for THE SPECIFIC ORDER, and that is a different
     and weaker test (a 4-lot label is almost never forced).
  2. Needs PRINT-LEVEL tape, which exists only for the forward corpus from 2026-11-10.
     The October sample has order-level rows only, so V9 cannot be scored on it.
  3. Recall is 43% of dormant sessions, so it tightens at the cost of roughly half the
     fires. Whether that trade pays is a forward measurement.

## A DATA-QUALITY TELL, free with the above

SINGLE-PRINT SESSIONS ARE 72% INFEASIBLE, against 0-4% for anything with 2+ prints. With
one print of size s the only reachable dOI values are +s, 0 and -s, so a mismatch shows
instantly. It is the same sparse-volume corner where the impossibility rate was 26%.
Use it as a per-session audit: a 1-print session that does not reconcile is either
missing a print or carrying the +/-1 session OI ambiguity, and should not be scored.

# AMENDMENT 15 — 2026-11-14. CORRECTION TO AMENDMENT 14, AND PROPAGATION.

## THE BUG IN AMENDMENT 14

It declared the big print FORCED_OPEN when (dOI - size) was reachable and (dOI + size)
was not. IT NEVER CHECKED WHETHER dOI ITSELF WAS REACHABLE. A contribution of ZERO means
one counterparty opened and the other CLOSED - and the closer may be OUR trader. So the
test only ruled out "both sides closed", not "our side closed".

CORRECT TEST:  (dOI - size) reachable  AND  dOI unreachable  AND  (dOI + size) unreachable.

The bug was caught by the user's own extension: propagating the constraint to the
smaller prints produced FEWER forced labels than the single-print test, which is
impossible, since narrowing domains can never widen them.

## CORRECTED NUMBERS. AMENDMENT 14's 33.1% AND 43% ARE WITHDRAWN.

    775 sessions (volume <= 2500, prints <= 24, exact DP)
      FORCED_OPEN      162  20.9%     was reported 33.1%
      FORCED_MIXED      72   9.3%
      FORCED_CLOSE      39   5.0%     AMENDMENT 14's "0% forced close" also withdrawn
      AMBIG            431  55.6%
      INFEAS            71   9.2%

    by prior OI          n   FORCED open   ambiguous   infeasible
    OI 1-40 DORMANT    118          30%         47%          17%     was 43%
    OI 41-100           98          27%         52%          10%
    OI 101-1,000       384          19%         59%           7%
    OI >1,000          175          15%         56%           8%

The dormancy gradient the user predicted HOLDS: 30% vs 15% above OI 1,000, twice the
identification where the detector actually operates.

## WHAT PROPAGATION ADDS, which the single-print test cannot do

Iterate: fix every print whose label is forced, which shrinks the reachable set for the
others, which can force more. To a fixed point.

    sessions FULLY DETERMINED (every print labelled)   119 of 775  (15.4%)
    individual prints with a forced label              572 of 5603 (10.2%)
    volume provably OPENING                           7975 of 28650 (27.8%)

    by prior OI          n   fully det.   prints forced   vol open
    OI 1-40 DORMANT     98         28%             16%        34%
    OI 41-100           88         24%             12%        31%
    OI 101-1,000       357         15%             10%        32%
    OI >1,000          161         12%              8%        18%

For 28% of dormant contract-sessions the tape reconciles to dOI COMPLETELY - every print
assigned. That is the strongest statement available about open/close anywhere in this
project, and it is a proof rather than an estimate.

V9 stands as registered, with these corrected numbers and the corrected test. Its three
blockers from AMENDMENT 14 are unchanged.

# AMENDMENT 16 — 2026-11-14. THE DEALER'S QUOTE RESPONSE: NULL (direction test 27).

THE IDEA. Dealers face our exact problem - informed or stupid - and are better at it. If
they read an order as informed they reprice; if they read it as retail noise they do not.
The quote is therefore the MARKET'S OWN OPINION about the order, a better instrument than
any guess of ours. Measurable: the forward tape carries NBBO at every print, so the quote
before and after any order is on file.

MEASURED, 40,053 consecutive print pairs within 30 minutes, same contract:

    by order premium          n      quote MOVED   widened   mean |dMid|
    < $1,000              20692            65.4%     30.0%         6.63%
    $1k-5k                 2167            74.5%     36.9%         4.18%
    $5k-25k                 338            65.1%     35.5%         3.50%
    > $25,000                51            78.4%     27.5%         2.96%

NO SIZE GRADIENT, and mean |dMid| FALLS with size - the opposite of an information
response. Bigger orders simply live in tighter, more stable contracts.

THE CONTROL IS WHAT KILLS IT:

    aggressor BUY >= $5,000    n=  215   quote moved UP on 69.7% of moves
    aggressor BUY <  $1,000    n=10158   quote moved UP on 70.4% of moves

IDENTICAL. The quote rising after a buy is MECHANICAL - a buy lifts the offer, so the
next quote is higher. It is not a judgement about information.

FIRST METHODOLOGICAL NOTE: the first pass reported median dMid of +0.000% in EVERY band
and nearly got written up as a null. A median of exactly zero across four bands is a
DEGENERATE STATISTIC, not a result - in thin contracts most consecutive prints carry an
identical quote, so the median measures "no change". Share-moved and mean |dMid| are the
right statistics. [[feedback-doubt-your-own-numbers]]

## WHERE THIS LEAVES DIRECTION

27 tests. Everything resembling informed-vs-stupid has turned out MECHANICAL: size is
anti-predictive, moneyness symmetric, strike breadth is activity, the trace is busyness,
aggressor lean is routing channel, and now the quote response is just the spread.

The user's framing, 2026-11-14, and it is the correct one: "we know there is an event.
Direction detector needs to separate informed from stupid." We SELECT on a scheduled
earnings date, so there is no event-detection value to harvest and the IV already prices
the move. Direction is the entire edge.

TWO CANDIDATES REMAIN AND BOTH LEAVE THE OPTION TAPE:
  * SIGNED EQUITY FLOW - a call buy with stock BUYING is a real bull; with stock SELLING
    it is a dealer hedging a sold put, so the actor was bearish. A mechanism, not a
    correlation, and it works precisely because THE STUPID DO NOT GENERATE A HEDGE.
    Collection starts 2026-11-16.
  * V9 forced-open - not a direction signal, but it changes the object being measured
    from "a trade that might be a close" to "a proven new position".

Everything else is accumulating fires: 40-60 are needed to tell a direction detector from
an event detector, against 5 today on 3 dates.

# AMENDMENT 17 — 2026-11-14. HEDGE RATIO: THE DEALER'S BELIEF, AND IT IS VISIBLE.

The user: "Informed is more likely to cause dealer's hedge?" YES, and the mechanism is
the right way round. DEALERS WANT TO WAREHOUSE UNINFORMED FLOW - retail premium is their
income. They lay off the flow they expect to LOSE on. So hedging INTENSITY is the
dealer's belief about adverse selection, expressed in ACTION.

That matters because AMENDMENT 16 showed the dealer's QUOTE is mechanically pinned by the
spread and reveals nothing. Action is the only place the belief can show.

    MEASURABLE:  hedge ratio = shares bought in the minutes after the print
                               -------------------------------------------
                                        the order's delta
    near 1 -> laid it all off, they feared it.   near 0 -> warehoused it as noise.

## IS IT BIG ENOUGH TO SEE? YES, AND THIS IS WHY THIN NAMES MATTER

Delta shares (lots x 100 x 0.5) against the stock's own median 1-minute volume on the
order's session, for the frozen config's fires:

    sym    order date    lots   delta sh   med 1m vol   hedge/1m vol
    FTAI   2026-10-21      21       1050         1116          94.1%
    FLEX   2026-10-22     299      14950         6709         222.9%
    ALGN   2026-10-22      22       1100          400         275.0%
    VRT    2026-10-22       4        200         6193           3.2%

A hypothetical 300-lot informed order runs 224-3,750% of a median minute in these names.

## A CORRECTION TO [[hedge-footprint-not-in-price]]

That note recorded the dealer hedge as 10-20x BELOW the noise floor. THAT WAS MEASURED IN
PRICE. In FLOW it is enormous. A dealer buying 1,100 shares patiently in a name trading
400 a minute barely moves the price while leaving an unmissable imbalance. Two different
measurements; the price null does not settle the flow question and was wrongly treated as
if it did.

## THE ASSUMPTION IT ALL RESTS ON, UNTESTED

That dealers do NOT delta-hedge everything mechanically. Many market-making systems hedge
continuously by rule, in which case the hedge ratio is a constant and discriminates
nothing. The idea needs them to genuinely warehouse retail and lay off what they fear.
That is real behaviour, but whether it shows PER ORDER at our size is the open question
and it is the first thing to test when signed flow arrives.

## LIMITS

  * WE HAVE VOLUME, NOT SIGN. 1-minute bars cannot separate buying from selling. Signed
    flow (buy_vol / sell_vol per minute, DX_eqflow_permin_fwd.csv) starts 2026-11-16.
    THAT COLLECTION IS NOW THE MOST VALUABLE THING ON THE SCHEDULE.
  * Dealers hedge at PORTFOLIO level, so one order's hedge may net against other
    positions in the same name.
  * Small deltas may be hedged in a basket or futures and never appear. VRT at 3.2% of a
    minute is in that category - the feature will be blind to small orders.

## PRIORITY CHANGE

Hedge ratio RANKS ABOVE the four-case table (AMENDMENT 6 of FROZEN_conflict.md). The
four-case table asks WHO THE ACTOR WAS. Hedge ratio asks WHETHER THE DEALER BELIEVED
THEM - and the dealer is better at that judgement than we are. Both come from the same
signed-flow collection, so neither costs extra data.

# AMENDMENT 18 — 2026-11-14. GEOMETRY IN DELTA, NOT REACH. ENTRY ARM ONLY.

The user: "Instead of reach, why don't we use delta for spoor trades, say 0.2 - 0.4?"
then "0.2 - 0.5 maybe", then "0.2 - 0.6 if no close OTM strikes available".

## CLAUSE f, REPLACING reach_w

    f. GEOMETRY     delta in [0.25, 0.65] at the trade. REVISED 2026-11-14,
                    [0.20,0.50] -> [0.25,0.60] -> [0.25,0.65]. The final value
                    was set to clear a knife edge, not to include a case: VRT
                    reads 0.606 and a 0.60 cap excluded it by 0.006.
                    If the chain offers NO listed strike in that band on that
                    date, widen to 0.70. The widening handles the fact that
                    strikes are not continuous - the user, 2026-11-10: "to
                    select a correct strike maybe a challenge for the informed".
                    At this width the widening will rarely bind.

                    WHY 0.60 AND NOT 0.50. The user: "Not sure if 0.6 can still
                    be a timid spoor?" It can. Delta 0.60 is slightly IN the
                    money, which is what a CAUTIOUS informed buyer picks: more
                    participation per contract, less theta and vega bleed,
                    tighter spreads, and it does not look like a lottery ticket.
                    It trades leverage for a higher chance of being paid. Only
                    DEEP ITM (0.80+) stops being an option bet and becomes a
                    leveraged stock position.

                    SPOT MUST BE TAKEN AT THE TRADE, and it matters HERE: VRT
                    2026-10-23 reads delta 0.606 on the trade price (195.84) and
                    0.590 on that day's close (194.30). A 1.5-point move in the
                    stock FLIPS IT ACROSS THE CAP. The clause uses the trade
                    price, so VRT is excluded by 0.006
                    ([[feedback-spot-at-the-time]], 5th recurrence).
                    THAT IS WHY THE CAP IS 0.65 AND NOT 0.60. A threshold
                    that a 1.5-point stock move flips is not a threshold. The
                    HONEST COST of the choice: VRT is a WINNER (+16.5%), so
                    moving the cap up admitted a winner, and that is exactly the
                    shape of a fitted decision. It is defensible only because
                    the REASON is the knife edge rather than the outcome - a cap
                    at 0.55 or 0.70 would have been equally defensible a priori
                    and 0.60 would not. Recorded so it can be judged later.

                    AT 0.65 the band spans at-the-money to moderately OTM plus a
                    slightly-ITM tail. It still excludes deep ITM (0.80+), which
                    is the bound that matters ([[AMENDMENT 19]]).
                    CALLS ONLY. This clause is part of the UP ARM and is not
                    stated for puts at all - the user, 2026-11-14: "I am talking
                    calls only for now, UP arm". If a DOWN arm is ever built it
                    gets its own geometry clause, decided then, not inherited.

## FIRST, THE HONEST CAVEAT: DELTA IS reach RELABELLED

reach = (K-S)/(S*iv*sqrt(T)) and d1 = -reach + iv*sqrt(T)/2, so delta = Phi(d1) is a
monotone transform of reach. MEASURED on the 9 firing orders: r = -0.993. It will not
produce a new signal, and must never be reported as an independent one
([[smile-slope-no-edge]], where skew turned out to be debit_ratio relabelled).

IT IS ADOPTED FOR FOUR PRACTICAL REASONS, none of them statistical:
  * vendor-supplied, so one input instead of three (spot, iv, dte) and fewer bugs
  * embeds dte and iv in the CORRECT functional form, including the iv*sqrt(T)/2 drift
  * it is the unit the market speaks, so if informed traders think in deltas this is
    the natural parameterisation
  * it is literally what the dealer hedges, so it feeds the hedge-ratio work directly

## WHERE OUR FIRES ACTUALLY SIT, spot taken AT THE TRADE from the stock tick tape

    sym   order ts            spot  strike   %OTM   dte     iv    delta   lots
    VRT   2026-10-23T19:17  195.84   190.0  -3.0%    28    70%    0.606      4
    DOV   2026-10-16T18:40  195.62   195.0  -0.3%    35    32%    0.548      4
    FLEX  2026-10-22T18:15   77.36    80.0   3.4%    29    89%    0.502    158
    FLEX  2026-10-23T18:19   76.62    80.0   4.4%    28    90%    0.486    299
    ALGN  2026-10-23T15:39  155.04   160.0   3.2%    28    54%    0.455     15
    STT   2026-10-08T15:30  173.38   180.0   3.8%    71    31%    0.440      5
    FTAI  2026-10-22T16:58  155.23   170.0   9.5%    29    76%    0.381     21

Observed range 0.38-0.61. The adopted band 0.20-0.50 is the LOWER (more OTM) half of
that, so it is a genuine restriction and not a description of the sample.

## THE DESIGN POINT, which is the real content of this amendment

    no band anywhere                       post-veto 5, 3 UP10 = 60%   vetoed STT
    band on BOTH arms                      post-veto 4, 2 UP10 = 50%   vetoed NONE
    band on CALLS only (veto unrestricted) post-veto 3, 2 UP10 = 67%   vetoed STT

APPLYING THE BAND TO BOTH ARMS DESTROYS THE VETO. STT's cross-fire is a put outside
0.20-0.50, so the band removes it, no cross-fire remains, and STT re-enters as a plain
fire at -4.1%.

THE PRINCIPLE: A FILTER AND A VETO NEED OPPOSITE PERMISSIVENESS. An entry clause should
be STRICT - we only want geometry we would trade. A veto exists to catch CONTRARY
EVIDENCE, so it must be as LOOSE as possible; narrowing its geometry only blinds it.

BUT NOTE THE SCOPE: the clause is CALLS ONLY because the UP arm is the only arm being
built. The both-arms row above is recorded only to show WHAT WOULD BREAK if the band
were ever propagated to puts by default. It is not a live option.

## WHAT THE SAMPLE SAYS ABOUT THE BAND ITSELF: NOTHING

60% / 50% / 67% on 5 / 4 / 3 fires, with 3 / 2 / 2 UP10. The band drops VRT (+16.5%, a
winner) and DOV (-2.2%, a loser) - one case each way. ADOPTED ON THE A-PRIORI ARGUMENT
ONLY: 0.20-0.50 is where a leveraged bet that can still be exited lives
([[otm-strike-choice]]: ~8% OTM optimal, past ~16% you cannot exit when wrong; FTAI at
delta 0.381 is 9.5% OTM, on that optimum).

NOTE FOR EXECUTION, a SEPARATE question from detection: our own entry strike wants
delta 0.30-0.45, which is the same optimum without the far-OTM tail that cannot be
exited. Detection geometry and execution geometry are different clauses and must not be
conflated.

# AMENDMENT 19 — 2026-11-14. THE MINIMAL STATEMENT IS THREE DISCRIMINATORS PLUS ONE BOUND.

AMENDMENT 4's "minimal honest statement" said the rule is three things and moneyness is
not one of them. THAT IS WRONG NOW, and the user put it exactly right: "delta should be,
no. 0.8 delta is not us neither is 0.1".

    THREE DISCRIMINATORS - these do the work
      somebody BOUGHT a call        direction; without it the detector INVERTS
      it OPENED a position          vs a dealer recycling contracts
      in a contract NOBODY HELD     which is what makes the opening test readable

    ONE BOUND - this defines what counts as the phenomenon at all
      delta 0.20 to 0.50            widening to 0.60 when the grid offers nothing

## WHY THE BOUND IS NOT A SELECTOR BUT IS NOT OPTIONAL

NOT A SELECTOR: within the range our cases occupy, geometry discriminates nothing.
Bands of 0.20-0.60 and 0.35-0.65 return the IDENTICAL set of fires (5 post-veto, 3 UP10).
A filter whose output does not move when you shift its threshold is not selecting.

STILL REQUIRED: outside that range the trade is a DIFFERENT ANIMAL.
  * delta 0.80 is not an option bet - it is a leveraged stock position moving nearly
    dollar for dollar, and nobody buys it to express a view about one announcement.
  * delta 0.10 is a lottery ticket - it needs a move far beyond what is priced, which is
    a MAGNITUDE bet, and magnitude is the one thing established as already in the price
    ([[ramp-is-already-priced]], [[feedback-direction-not-magnitude-is-a-premise]]).
A rule admitting either would be measuring something else and calling it a spoor.

## A CORRECTION CARRIED FORWARD

Earlier text claimed "every band we tried returned the identical set of fires". That was
measured over WIDER bands and is NO LONGER TRUE at 0.20-0.50, which drops VRT (+16.5%, a
winner) and DOV (-2.2%, a loser). Our fires sit at delta 0.38-0.61, so 0.20-0.50 is a
restriction on behaviour and not a description of the sample. Corrected in the digest
rather than quietly dropped.

## DEFERRED — GEOMETRY AS A WEIGHT, NOT A BAND

The user, 2026-11-14: "I don't think it matters much 0.6 or .65 by the end of the day.
If we were to assign weights I would rank 0.3 higher than .65, but these are nuances
for later."

THE IDEA: clause f is currently a hard ADMISSION band (0.25-0.65, all orders inside it
treated identically). A weighted form would admit the same range but rank conviction
WITHIN it, peaking nearer 0.30-0.40 and tapering toward the slightly-ITM end. That is
coherent with the "timid spoor" argument - 0.65 is admissible behaviour, just less
characteristic than 0.35.

NOT IMPLEMENTED, and deliberately so:
  * the band is INERT on the current sample - it excludes none of the 12 firing orders -
    so a weighting would be fitted to noise.
  * our own cases do NOT support a monotone preference: FTAI (+17.1%, the best case)
    sits at delta 0.381, near the preferred region; but VRT (+16.5%) is at 0.59-0.61 at
    the far end, and TTMI (-27.5%, the only DOWN10) is at 0.474 in the middle. n=6.
  * a weight is a tuned parameter where a band is a definitional bound. It has to earn
    its place on the forward corpus against the permuted ceiling, not on 6 cases.

REVISIT when there are enough fires to see a shape rather than three points.

# AMENDMENT 20 — 2026-11-14. THE CONFLICT VETO IS RETRACTED. BOTH WINGS FAIL.

AMENDMENT 5's veto and the 75% precision it produced this morning are WITHDRAWN.

## HOW IT CAME APART

The user: "I thought dormancy was the condition for UP. Does it make sense logically for
veto?" It does not. Dormancy is an EPISTEMIC clause - open interest is one number per
contract-day, so a dOI rise is attributable to OUR order only if nobody else was active.
The veto needs no attribution: it needs to know bearish positioning EXISTS, not that a
particular order caused it. Importing dormancy there was a category error.

Then: "we know that puts are bought for hedging and you also established that it was a
bullish feature". Correct, and it kills the premise. [[wing-is-not-view]] already said
short call = BEARISH, long put = AMBIGUOUS. The veto was built on the wrong wing from the
start, and vetoing a bullish signal because somebody bought insurance is not a conflict.

## WING 1: BOUGHT PUTS. NO THRESHOLD WORKS.

Pre-anchor bought premium, single-leg, >=$1,000, >=2 lots, aggressor LONG:

    case        gap      CALLS $     n       PUTS $     n  biggest put put/call
    FTAI     +17.1%        45210     4       239920     5        90050    5.31x
    VRT      +16.5%       400537    22       968608    36       166290    2.42x
    FLEX     +11.6%       798437    14        61640     6        16080    0.08x
    ALGN      +0.0%       128450     6        92270     9        56710    0.72x
    DOV       -2.2%       194621     5            0     0            0    0.00x
    STT       -4.1%        29440    10        81259    19        32824    2.76x
    TTMI     -27.5%       508284    32        80375    11        36920    0.16x

Every absolute floor from $1,000 to $35,000 vetoes BOTH big winners; at $50,000 it stops
catching TTMI. There is no window.

RETRACTION WITHIN THE RETRACTION: I reported "winners had 3x more bought-put premium", a
median over 3 cases against 4. It does not survive the rows - FLEX (+11.6%) has $61,640
against TTMI's (-27.5%) $80,375. The claim rests on FTAI and VRT alone. WITHDRAWN.

## WING 2: WRITTEN CALLS. THE SIGN IS RIGHT AND IT STILL FAILS.

    case        gap    sold-call $      n
    FTAI     +17.1%              0      0    best winner, ZERO written calls
    VRT      +16.5%         670588     33
    FLEX     +11.6%         718442     15    the two biggest are both winners
    ALGN      +0.0%           4650      3
    DOV       -2.2%              0      0
    STT       -4.1%          24815      9
    TTMI     -27.5%         199120     26

Six specs tried (floors $2,500-$50,000, with and without the opening and dormancy
clauses). Every one either vetoes FLEX and VRT before reaching TTMI, or spares them and
lets TTMI through.

## WHY, AND IT IS THE SAME WALL AS ALWAYS

IT IS AN ACTIVITY MEASURE. VRT carries $400k bought calls, $968k bought puts, $670k
written calls. FLEX carries $798k and $718k. These are not cases with contrary evidence,
they are cases where A LOT IS HAPPENING - which is what the entry clause selects for.
Any contrary-evidence measure built on the same tape inherits that
([[spoor-trace-is-busyness]], [[iv-is-the-benchmark]], now 7 markers killed this way).

## WHAT THE MORNING'S RESULT ACTUALLY WAS

The veto removed FIX and STT because those were the two cases with DORMANT put activity,
and put-side dormancy is near-random with respect to direction. Two cases out of six. Not
a mechanism.

## STATUS

The UP arm stands WITHOUT a veto: 7 fires on a 40-case risk set, 3 UP10, 1 DOWN10,
precision 43% against a base of about 15%. That is the honest number. Everything quoted
earlier today - 60%, 75%, 50% - included a veto that is now withdrawn.

A real conflict detector needs the STOCK LEG (FROZEN_conflict.md AMENDMENT 6), because
the four-case table distinguishes a bear from a dealer by what the stock did, not by what
the option tape shows. It cannot be built from option premium on either wing.

# AMENDMENT 21 — 2026-11-14. ARCHITECTURE: THERE IS NO SUCH THING AS A VETO.

The user, closing out the veto work: "The veto is something we made up. We will need a
real DOWN-ARM conditions defined at some point. And UP-VETO may just be a weaker DOWN-ARM
candidates."

## THE ROOT CAUSE, which is simpler than AMENDMENT 20's activity explanation

A VETO IS A STATEMENT THAT THE DOWN ARM SEES SOMETHING. With no DOWN arm the statement has
no content. We substituted a mirrored clause set and treated the mirror AS a DOWN arm
without ever checking whether it detected anything.

It did not. The measurement was in hand on the morning of 2026-11-14 and went unconnected:

    mirrored DOWN arm: put risk set 31 cases, 6 DOWN10 = 19% base
                       4 fires, 0 DOWN10 caught -> PRECISION ZERO

A VETO INHERITS THE PRECISION OF THE DETECTOR BEHIND IT. Vetoing on a zero-precision
detector is DISCARDING FIRES AT RANDOM: it costs recall and buys nothing, and whether it
looks good depends only on which cases it happens to land on. It landed on FIX and STT,
which happened to be losers. That is the whole of the 75% result.

AMENDMENT 20's "it is an activity measure" describes HOW it failed. THIS is why it could
never have worked, and it was knowable without any of the testing.

## THE CORRECT ARCHITECTURE

    ONE DETECTOR PER DIRECTION. TWO THRESHOLDS, NOT TWO MECHANISMS.

    DOWN arm, strict threshold   -> a DOWN entry signal
    DOWN arm, loose threshold    -> what we were calling the UP-arm veto

A veto is the same detector run permissively. It is NOT a separate clause set with its own
reasoning, and it may NOT be built before the arm it rests on. THE ORDERING IS:
  1. define DOWN-arm conditions
  2. measure their precision against the DOWN10 base rate
  3. only then pick a looser threshold to use as the UP arm's veto
Steps 1 and 2 have never been done. Step 3 was done first, which is the error.

## WHY THE DOWN ARM IS STRUCTURALLY HARDER, not just empirically worse

The bearish expressions are BOUGHT PUTS and WRITTEN CALLS. Both are dominated by position
management - hedging on one wing, income on the other ([[wing-asymmetry]]).

THE ASYMMETRY THAT MATTERS: dormancy isolates informed buying on the CALL wing because
covered writers avoid dead strikes - innocent call flow concentrates where there is
liquidity. PROTECTIVE PUT BUYERS DO NOT. A shareholder hedging will buy whatever strike
matches their exposure, dormant or not. So there is no equivalent of "somebody bought a
call in a contract nobody held" on the put side, and the clause that carries the UP arm
has no counterpart. That is why the mirror produced ZERO rather than merely less.

CONSEQUENCE: a DOWN arm probably cannot be built from option premium at all. It needs the
STOCK LEG (FROZEN_conflict.md AMENDMENT 6: a call buy with stock BUYING is a real bull;
with stock SELLING it is a dealer hedging a sold put) or a different observable entirely.

## STATUS OF THE UP ARM

Unchanged and un-vetoed: 7 fires on a 40-case risk set, 3 UP10, 1 DOWN10, 43% precision
against a ~15% base. No veto is applied and none will be until a DOWN arm exists and has
measured precision.

# AMENDMENT 22 — 2026-11-14. V9's MODEL IS VALIDATED. ONE PRINT IS ONE MATCH.

V9 (AMENDMENTS 14/15) rests on each print contributing exactly +size, 0 or -size to open
interest. I doubted that late on 2026-11-14 and verbally retracted V9, reasoning that a
100-lot print could be one aggressor against several resting orders with DIFFERENT
intents, which would make the contribution any value in [-s,+s] and the constraint
vacuous. The user asked the right question: "If somebody bought 100 contracts we don't see
the sellers in the same millisecond span?"

WE DO. MEASURED on 57,870 prints with microsecond timestamps:

    prints sharing an EXACT timestamp in the same contract
       1 print at the instant   42265 groups (89.8%)
       2+ prints                 4802 groups (10.2%)   same exch 3086, diff exch 1716

    is a LARGE print one report or many?
       size 1      93% single-report instants
       2-9         84%
       10-49       84%
       50-199      85%
       200+        83%     single prints run up to 6,280 contracts

THE DECISIVE POINT: when an aggressor sweeps several resting orders we SEE IT as MULTIPLE
PRINTS AT THE SAME INSTANT. That is direct evidence the exchange does NOT aggregate fills
into one report - if it did, sweeps would collapse to a single print and those 4,802
multi-print instants would not exist.

So one print = one match = one incoming order against one resting order, and an order
carries a SINGLE open/close designation for its whole quantity (exchanges require it per
account). The passive side of a print therefore has ONE intent, and the three-state model
is correct.

V9 STANDS: 30% of dormant contract-sessions have the big print provably opening, 28%
fully determined, 34% of dormant volume provably opening.

THE REMAINING CAVEAT, narrower than the one I claimed: the model needs exchanges not to
aggregate fills into single reports, and the multi-print data is direct evidence of that.

METHOD NOTE FOR MYSELF: I reversed position on this twice inside ten minutes, reasoning
from half-remembered exchange mechanics while the timestamps that settle it were in the
file the whole time. Check the data before retracting a measured result.

# AMENDMENT 23 — 2026-11-14. THE GATE NEEDED ITS LOWER BOUND. AND THE OI AUDIT.

## AMENDMENT 6's GATE WAS HALF A GATE

It tested only `|dOI| > volume`. The real failures PASS that trivially, because zero
exceeds nothing. The missing half: k outstanding contracts offer only 2k CLOSABLE SIDES,
so

        dOI >= volume - 2 * OI(prior)

Measured: 642 of 3,860 cells with volume > prior OI report dOI of EXACTLY ZERO.
RTX 2026-11-20 P172.50 on 2026-10-20: prior OI 6, volume 4,504, dOI 0, where the bound
requires at least +4,492. Impossible, and invisible to an upper-bound test.

NOW IMPLEMENTED ONCE, in thin_def.oi_cell_ok(), for the reason that file exists.

## THE OI AUDIT, prompted by the user doubting the stitching

STITCHING: CORRECT, validated three ways. Candle volume matches tape volume at shift 0
(96.5% forward, 99.3% October) against 2.8-6% at either neighbour; zero stored dates fall
on a weekend; no alternative shift is better. The CONVENTION dOI(d)=OI(d+1)-OI(d) is also
right - it respects the identity 92.3% against 76.0% for same-day, and volume's dating is
independently verified.

COMPLETENESS: GENUINELY POOR, and this was never examined before tonight.
  forward file  562 of 2,176 provably-traded sessions had NO row  (25.8%) -> 4.9% re-fetched
  October file  429 interior holes + 278 wrong values

AND THE OCTOBER HOLES ARE A SINGLE OUTAGE: all 429 fall on 2026-09-28, 09-29 and 09-30
and NOTHING on any other date. The collector did not run, or failed, on three consecutive
sessions, and the append-only rule meant they were never revisited. The other 4,176 "new"
rows are edge extensions from 24-28 August and are harmless.

IMPACT ON RESULTS: ZERO. No fire's window contains a hole; all twelve firing orders
returned byte-identical dOI and tested sessions before and after. The 43% precision stands
and cannot be blamed on the data.

## FIXES APPLIED 2026-11-14

  * both re-fetched OI files swapped in (.PRESWAP.csv backups kept)
  * sealed_oi.py given the live-candle guard tns_oi.py always had
  * oi_refetch.py added to the POST-CLOSE chain - the failures are undetectable
    without a second read, so this is recurring, not a one-off
  * occ_daily.py added as the FIRST pre-open step - it cannot be backfilled
  * thin_def.oi_cell_ok() implements both bounds, once


# AMENDMENT 24 — 2026-11-14. THE 27 DIRECTION NULLS BOUND THE AGGREGATE QUESTION ONLY.

The user, twice in one session: "all 27 direction tests have died in averages and
aggregates, not on individual spoor assessment within the tape."

CORRECT, and it invalidates how I have been citing them. Every one of the 27 was a
POPULATION test - case-level aggregates, panel features, AUC across cases, put/call
ratios, trace attributes averaged over contracts. NOT ONE asked the conditional question:
GIVEN THIS ORDER, WAS THIS BUYER INFORMED?

[[feedback-population-tests-cannot-see-spoors]] already said a case-level aggregate has no
power against a rare order. I wrote that note and then quoted the aggregate nulls at the
order-level question anyway, including in AMENDMENT 16 and in the digest.

THE ORDER-LEVEL QUESTION IS UNTESTED, NOT REFUTED. The machinery only just exists:
  * order reconstruction from prints (prints -> ORDERS)
  * V9's per-print open/close proof, validated in AMENDMENT 22
  * the tick tape with NBBO at every print
  * signed stock flow, from 2026-11-16

OBSERVABLES THAT DO NOT SURVIVE AVERAGING, hence are not covered by the 27:
  * the order's share of its own contract-day
  * V9 forced-open status
  * the print sequence INSIDE the order - paid up across fills, or waited
  * whether the same actor returns: same strike, same clip size, same time of day
  * venue spread within the order - one book, or swept across four
  * isolation in the chain versus a spray across strikes
  * the stock in the minutes around the print

SCORING RULE: precision on fires. NEVER AUC on a population - that is the same error in a
different costume.

# AMENDMENT 25 — 2026-11-14. EXECUTION FLOORS: $20 STOCK AT COLLECTION, $250/CONTRACT AT TRADE.

The user: "even $20 is questionable. For under $10 just buying 100 contracts I would pay
commissions for each 1" ... "I thought $20-30 should be the floor" ... "I mean it
expensive to buy many options".

## THE COST DRIVER IS $ PER CONTRACT, NOT STOCK PRICE

For a fixed stake, contracts = stake / (option price x 100), and BOTH commission and
spread-crossing scale with contract COUNT. Measured on 43,190 real NBBO quotes at the
trade, at a $2,000 stake and $0.65/contract:

    $ per contract   contracts   comm %   med spread %   total drag
    under $100              33    2.15%          11.1%        13.3%
    $100-250                12    0.78%           8.5%         9.2%
    $250-500                 6    0.39%           7.4%         7.8%
    $500-1,000               3    0.20%           6.4%         6.6%
    over $1,000              1    0.07%           5.0%         5.1%

OUR SEVEN FIRES ALREADY SIT IN THE CHEAP ZONE: median $760 per contract, i.e. THREE
contracts at a $2,000 stake. FTAI $760, VRT $1,804, FLEX $610, ALGN $700, DOV $770,
STT $670, TTMI $900. Drag 6.6%. The delta 0.25-0.65 band is what does this - near the
money on a $77-195 stock is $600-1,800 a contract.

## TWO FLOORS, DIFFERENT JOBS

  COLLECTION   MIN_SPOT = $20 in roll_watch.py. A blunt proxy, but it is the only one
               available when building a watchlist, BEFORE we know which contract will
               fire. Measured cost: ZERO on the 71-case sealed pool (cheapest case HCSG
               at $21.52); it excluded 232 names on the 2026-11-14 build.

  TRADE TIME   $ per contract >= $250 (option price >= $2.50). The DIRECT measure, and
               the rule that actually encodes "do not buy many options". Costs nothing
               today - every fire clears it at $610+.

## WHY MCAP_LO STAYS AT $1B

The user asked for $5-100B on 2026-11-12 and the code has $1B. Measured: 'under $5B' is
NOT the same set as 'cheap stock'. The $1-5B band has a MEDIAN SPOT OF $34.02 with a
third of its names above $50 (UNF is $235 at a $4.26B cap). Only the sub-$1B band is
genuinely cheap - median $11.48, 75% under $20 - and MIN_SPOT handles that directly.
Raising MCAP_LO to $5B would cut 182 tradeable names (spot >= $20, vol20 >= 250) and 3
of the current 14 on the watchlist, to fix a problem the price floor has already fixed.
Supply is the binding constraint at 14 names from 1,033 scanned.

## THE CONSTRAINT THAT ACTUALLY BINDS, and it is not cost

Cost per contract is flat in stake size. CAPACITY IS NOT. Entry-session volume in the
firing contract, for the seven fires: 51, 1, 1637, 2, 6, 52, 2765 contracts. THREE OF
SEVEN TRADED SINGLE DIGITS. At 25% of entry volume the median per-fire capacity is
$8,710 and the median across all seven is dominated by the two liquid cases.

THIS IS STRUCTURAL. Clause e requires OI <= 40 on five prior sessions - a contract
nobody holds is a contract nobody trades. The property that makes the signal readable
caps what can be put behind it, and that is the same ceiling recorded in
[[black-box-short-vxx]]-style capacity notes: the limitation may BE the edge.

# AMENDMENT 26 — 2026-11-14. CLAUSE g: EXECUTION GATES, AT TRADE TIME.

Settled with the user. Sizing: "$1K-2K per name without buying more than 10 contracts".

    g. EXECUTION    Checked when the ORDER IS PLACED, not at detection:
       (trade time)
                    g1. relative spread (ask-bid)/mid <= 10%
                    g2. $ per contract >= $200   (= option price >= $2.00)

                    g1 IS THE BINDING ONE. g2 follows from the sizing rule:
                    $2,000 over at most 10 contracts needs $200 a contract.

## WHY SPREAD AND NOT STOCK PRICE

The user asked whether a $20 stock is prohibitive on commission. IT IS NOT, and the
arithmetic contains a units trap worth recording: commission is $0.65 PER CONTRACT, so
$1.30 round trip, and that compares with what the CONTRACT costs, not the per-share quote.

    real call quotes on $18-32 stocks inside delta 0.25-0.65, n=1,137
      median option price     $1.35 per share  =  $135 per contract
      median spread           $0.20 per share  =  $20 per contract
      median relative spread  15.7%

      $1.30 / $135  =  0.96%   <- commission, the true figure
      $1.30 / $1.35 =    96%   <- the slip, comparing per-contract to per-share

    at a $2,000 stake on a ~$25 stock: 15 contracts
      commission  $20  =  0.97% of stake
      SPREAD     $300  = 15.00% of stake
      total drag        = 15.97%     against 6.6% on our actual fires

THE INSTINCT WAS RIGHT AND THE MECHANISM WAS WRONG. Cheap names ARE prohibitive, by
roughly 9 extra points of drag - about a fifth of the ~50% gross edge - but it is the
NICKEL-WIDE MARKET on a $1.35 option, not the commission.

CONSEQUENCE: the gate belongs on the SPREAD, measured at the order. A $25 stock with an
unusually tight market is fine; a $150 stock with a 20% spread is not. Our seven fires
ran a 6.4% median relative spread and $610-$1,804 a contract, so both gates cost nothing
today.

## WHY THIS IS A TRADE-TIME GATE AND NOT A COLLECTION FILTER

A stock-price floor at COLLECTION is a proxy, and an expensive one: $50 would halve the
eligible universe from 510 names to 326, stretching the ~11 weeks needed for 40 fires to
roughly 17. Supply is already the binding constraint at 14 watchlist names from 1,033
scanned. At trade time we know the ACTUAL spread and the ACTUAL option price, so no proxy
is needed.

MIN_SPOT stays at $20 in roll_watch.py, doing only the job a collection filter can do -
keeping genuinely untradeable penny chains out of the data.

## REPORTING CHANGE

FIRES and TRADEABLE FIRES are now different counts and the TRADEABLE one is the headline.
On the current seven all clear g1 and g2 - but ALGN is untradeable for a separate reason
(its earliest entry lands ON the anchor, zero slack), so the honest count today is SIX.

# AMENDMENT 27 — 2026-11-14. V9 RE-SCORED ON THE REPAIRED OI. GATING FIXED MOST OF THE FAILURES.

Re-ran the reconciliation after the OI repair (AMENDMENT 23), this time GATING bad cells
with thin_def.oi_cell_ok() instead of counting them as reconciliation failures.

    of 717 scorable contract-sessions
      FULLY determined        118   16.5%    every print labelled open/close
      partially determined    578   80.6%
      still infeasible         21    2.9%    was 9.2% before gating

      prints with a forced label      562 of 5,509    10.2%
      volume provably OPENING       7,803 of 26,738   29.2%

    prior OI              sessions   fully det.   prints forced
    OI <= 40  DORMANT           91         29%            17%
    OI 41-100                   87         24%            12%
    OI 101-1,000               357         15%            10%
    OI > 1,000                 161         12%             8%

INFEASIBLE FELL 9.2% -> 2.9%. Most of what looked like "the arithmetic does not work" was
the OI data, which is what the user suspected from the start. The remaining 2.9% is
genuinely unexplained.

THE DORMANCY GRADIENT HOLDS: 29% of dormant sessions fully reconciled against 12% above
1,000 OI.

## WHAT THIS IS AND IS NOT

IT IS: a fix for ATTRIBUTION, the weakest clause in the set. Clause d can be satisfied by
coincidence - DOV fires on a 4-lot order credited with a +339 build, 1% of it. V9 cannot.

IT IS NOT: a direction signal. A proven new position is still just a position; TTMI's
order was genuinely opening too.

## TWO LIMITS

  * 24% OF SESSIONS ARE TOO LARGE for exact enumeration (volume > 2,500 or > 24 prints) -
    the reachability DP exceeds 400,000 states. Those are the busy chains. A smarter
    solver would reach them; the DP will not.
  * 80% land in PARTIALLY DETERMINED. Full reconciliation of an arbitrary session is not
    achievable - twenty prints against a modest dOI genuinely has many consistent
    labellings. V9 is a per-print proof WHERE THE ARITHMETIC FORCES IT, not a ledger.

## WHAT IT COSTS AND WHAT SCORES IT

Using V9 as a gate keeps ~29% of dormant sessions, so it discards most fires. Whether
tighter attribution pays for that recall is a FORWARD measurement and needs print-level
tape AND a resolved outcome on the same case. NO CASE HAS BOTH YET - October is
order-level only, the forward tape starts 2026-11-10 with anchors still ahead. Score V9
against clause d on the same cases when they arrive.

# AMENDMENT 28 — 2026-11-15. THE RESULT CLEARS ITS PERMUTED CEILING. p ~ 0.027.

The first ceiling-corrected positive result in this theme.

## THE FUNNEL, which is the clearest statement of what the rule does

    stage                                     n   UP10  UP_SOME  FLAT  DN_SOME  DOWN10
    0  THE SAMPLE (sealed, sched, <$100B)     71    11%      1%   70%      7%     10%
    1  + single-leg call >=$1,000, >=2 lots   58    12%      2%   66%      9%     12%
    2  + OI usable, BOTH arithmetic bounds    50    14%      2%   64%      6%     14%
    3  + DORMANT (OI<=40 on 5 priors)         26    19%      4%   58%      8%     12%
    4  + OPENED (dOI >= the order's own lots) 18    28%      6%   39%     11%     17%
    5  + quote says the aggressor BOUGHT       9    56%      0%   22%     11%     11%

    UP10 counts:    8 -> 7 -> 7 -> 5 -> 5 -> 5
    DOWN10 counts:  7 -> 7 -> 7 -> 3 -> 3 -> 1
    FLAT counts:   50 -> 38 -> 32 -> 15 -> 7 -> 2

THE UP10 COUNT STOPS FALLING AT STAGE 2 AND NEVER MOVES. Everything after that is
removal of the other 45 cases. Recall is 5 of 8 = 62%, and the three lost go at
stage 3, to dormancy. So DORMANCY is where winners are dropped and THE QUOTE is where
losers are dropped - and the quote is the single biggest enrichment step, 28% -> 56%,
NOT dormancy as I claimed at the time.

## THE DATE-LEVEL STRUCTURE, which a threshold search cannot produce

    2026-10-20   7 cases,  1 UP10 available -> fired EFX+11                  got it
    2026-10-28  13 cases,  2 UP10 available -> fired FLEX+12, VRT+16         got both
    2026-10-29  13 cases,  3 UP10 available -> fired FTAI+17, INSM+15, ALGN+0  2 of 3
    2026-10-22  10 cases,  0 UP10 available -> fired DOV-2, TTMI-28          none to find
    2026-10-14   1 case,   0 UP10 available -> fired STT-4                   none to find

5 OF THE 6 AVAILABLE UP10 ON DATES IT FIRED, and all four non-winners on dates where
no UP10 existed. Thresholds are GLOBAL - they move the fire count, they cannot reach
into one date and choose VRT and FLEX out of thirteen candidates.

## THE CEILING TEST - the number that matters

    naive, FIXED rule:   random draw P(>=5 UP10 in 9) = 0.00046
                         within-date permutation      = 0.00040
    BOTH ARE OVERSTATED. The rule was SEARCHED on these cases on 2026-11-14.

    best-of-search, 1,260 threshold combinations (premium, lots, case total,
    delta band, dormancy), requiring >= 5 fires:

      REAL labels:        60% on 5 fires
      SHUFFLED, 300 draws: median 20%, p90 40%, p95 50%, MAX 80%
      P(shuffled search reaches 60%) = 0.027   (8 of 300)

p ~ 0.027 AGAINST THE PERMUTED CEILING. The naive figure was 70x too generous, which
is about what a 1,260-combination search costs ([[feedback-ceiling-test-first]],
[[search-noise-floor]]).

## THREE LIMITS, all of which stand

  1. FIVE DATES. Nine fires on five anchor dates. [[count-independent-dates]] records
     a 13-date 3.34x inverting to 0.64x on 174 dates.
  2. THE SHUFFLED MAX WAS 80%. One draw of random labels beat our real result. Single
     impressive numbers from this sample mean nothing.
  3. MY GRID UNDER-COUNTS THE SEARCH. It swept 1,260 threshold combinations but NOT
     the veto, the gate variants, or the band-on-both-arms question I also explored.
     So 0.027 is a FLOOR on the p-value, not an exact one.

## WHAT IS OUT OF SAMPLE HERE, and it is only one clause

DORMANCY. Thresholds 40/5 came from FROZEN_isolated_position on 2026-11-12 and were
applied UNCHANGED. The user, 2026-11-15: "This DORMANT thing was never tested here
it's out of sample. It proved working well on a different sample." Correct, and it is
the only clause whose effect was not chosen by looking at these outcomes.

## AND WHY THE QUOTE STAYS

Tested dormant + opening WITHOUT clause c, i.e. needing no quote at all:

    WITH clause c    risk 12  fires  9  UP10 5 (56%)  DOWN10 1 (11%)
    WITHOUT it       risk 26  fires 18  UP10 5 (28%)  DOWN10 3 (17%)

Dropping the quote DOUBLES the fires and adds NOT ONE WINNER - the same five UP10
survive either way, and the nine extra fires are flats and losers including COIN -11%
and FTNT -20%. The contributing orders without it include 8 SHORT, i.e. written calls.
The quote costs recall severely (60% of October orders have no usable quote, so the
risk set halves) but it is the difference between a detector and a coin flip.

---

## Amendment 29 - 2026-11-15 - THE SET EXPANDED, AND DORMANCY MUST NOT SCALE

The user: "I asked you first to expand the set to be not so thin. Then we
would (maybe) relax dormancy." And, before seeing any of it: "We will
naturally need to raise dormancy on liquid names."

I had the order backwards and ran the relaxation first. Corrected here. Two
data errors found on the way:

  * **KNSA 2026-10-27 +22.1% REMOVED.** It fired and it was one of the UP10s.
    It is a confirmed seal breach - seen on 2026-11-08 ([[seal-breach-test328]]).
    AXGN 2026-10-28 removed with it.
  * **"no vol20" is not thin, it is ABSENT FROM scan_log.** VRT traded 245,447
    October contracts, GEV 110,484, HWM 44,528. Thirty scheduled cases were
    mis-banded. All bands below are on OBSERVED October option volume.

### The expansion: the rule already works on liquid names, and only on them

Dormancy frozen at prior OI <= 40, every other clause frozen, scheduled only:

    observed volume   cases   risk  fires  UP10  precision   risk base rate
    <2k                  55     15      0     0  -           3/15 = 20%
    2k-10k               49     42      2     0  0%          7/42 = 17%
    10k-50k              51     47      4     1  25%         3/47 =  6%
    50k-150k             17     17      4     1  25%         2/17 = 12%
    >=150k                7      7      1     1  100%        1/7  = 14%
    ALL                 179    128     11     3  27%        16/128 = 12%

**ZERO fires in the thin band.** The detector never was a thin-name detector.
The $1,000-per-order and $2,500-per-case floors cannot be met in a chain
trading 398 contracts a month, so the two absolute floors work against each
other and the thin band is dead by construction.

### Scaling dormancy to liquidity DESTROYS it

The scale factor was DERIVED, not searched: 40 is the threshold at the thin
band's median volume, so `max prior OI <= 40 * (name volume / 398)` reproduces
40 on a median thin name and rises from there - 431 at 2k-10k, 1,828 at
10k-50k, 7,972 at 50k-150k, 23,492 above 150k.

    ALL   179 cases, 128 risk, 44 fires, 6 UP10 = 14%   vs a 12% base rate

Nothing. It fires on IBM, RTX, TXN, GEV, ISRG, DHR - the ordinary pre-earnings
flow of every liquid name - and drags in NOW -26.9% and LRCX -11.8%.

**WHY, and this is the load-bearing part: dormancy is not a thinness proxy, it
is an ATTRIBUTABILITY requirement.** With prior OI near zero the next session's
dOI *is* the order you watched, which is the only reason clause d can assert
the position was OPENED. At a limit of 1,828 or 23,492 contracts that link is
severed - the order disappears into existing OI and clause d asserts nothing.
Attributability is absolute by construction. The threshold cannot scale with
liquidity, and the user's prediction, made before the data, is refuted by it.

### THE ACTUAL FINDING: clause b3 is a trading constraint on a detection problem

b3 (case total >= $2,500) was set from execution cost in Amendment 7, before
any of these cases were scored. Varying it alone, everything else frozen:

    case-total floor            fires  UP10  precision   p (hypergeometric)
    $2,500 (the spec)              11     3  27%         0.141
    $1,000 (order floor only)      14     6  43%         0.0024

The three winners b3 excludes are the three SMALLEST positions:

    INSM 2026-10-29  +14.8%   $2,480   short of the floor by $20
    PNR  2026-10-27  +12.8%   $1,410
    EFX  2026-10-20  +11.3%   $1,560

At the $1,000 floor the fire list sorted by outcome is
FTAI +17.1, VRT +16.5, INSM +14.8, PNR +12.8, FLEX +11.6, EFX +11.3,
HWM +5.3, MTZ +4.8, PWR +4.6, ALGN 0.0, GEV -1.9, DOV -2.2, STT -4.1,
TTMI -27.5 - the six UP10 fires are the top six.

**THE HINDSIGHT, STATED PLAINLY.** b3 was pre-registered, and I lowered it
AFTER seeing which cases it dropped. p=0.0024 is therefore not a clean p-value;
it is one post-hoc selection choice on one month of earnings. What generalises
is the STRUCTURAL argument, which is the same lesson as
[[five-percent-threshold]]: a dollar floor set for execution reasons has no
business inside a detection rule. Detection should use the per-order floor;
position size is a separate decision made after the detector speaks.

### Denominator correction

Earlier runs reported "risk 11". That counted cases AFTER dormancy - cases
that already had a dormant qualifying order. Wrong: a case with no dormant
strike is one the detector looks at and says NO to. That is a decision, not an
abstention, and it belongs in the denominator. The risk set is the 128
scheduled cases where the data exists to evaluate the rule at all.

### Open

  * b3 at $1,000 needs a FRESH sample. The 18 Nov anchors are the first.
  * The thin band needs its own floors or it contributes nothing - 55 cases,
    15 in the risk set, 0 fires. Decide whether to keep collecting it.

### Amendment 29a - dormancy <=100 tested on the not-so-thin set, and the ceiling

The user: "try this <= 100  16  8  4  50% on a not so thin". The old 50% does
not survive the two corrections - it contained KNSA and used the post-dormancy
denominator. On the 124 not-so-thin scheduled cases (observed October option
volume >= 2,000), risk set 113 with 13 UP10 = 11.5% base, a FLAT absolute raise:

    dormancy   $2,500 floor            $1,000 floor
               fires UP10 prec   p     fires UP10 prec   p
    <= 40        11    3   27%  .114     14    6   43%  .0013
    <= 60        12    3   25%  .142     16    6   38%  .0030
    <= 100       16    4   25%  .087     23    7   30%  .0046
    <= 150       21    5   24%  .064     27    8   30%  .0023
    <= 250       28    6   21%  .065     37    9   24%  .0049
    <= 500       37    6   16%  .214     46    9   20%  .0279

Precision falls MONOTONICALLY as dormancy rises, at both floors. Raising it
does add winners - BTSG +11 at <=100, HAS +11 and FDXF +15 at <=250 - but adds
losers faster, and <=100 is where LRCX -11.8% enters. The pre-registered 40 is
the peak of the grid.

**CEILING TEST.** 2,000 shuffles of the UP10 labels among the 113 risk-set
cases, same 12-cell grid, best precision among cells with >=10 fires:

    shuffled   median 18%   p90 27%   p95 29%   p99 36%   max 55%
    observed   43% at dormancy <=40, floor $1,000
    P(shuffled grid reaches 43%) = 0.0030   (6 of 2,000)

It clears its own noise floor, and the winning cell is the frozen dormancy
value, so the only post-hoc choice in it remains b3.

### Amendment 29b - the headline numbers, FULL scheduled set, dormancy <=40

The user: "OK run on a full set then (thin + not so thin) < 40". This is the
number to quote from now on.

    179 scheduled cases (55 thin, 124 not-so-thin), KNSA+AXGN removed
    risk set 128 (15 thin, 113 not-so-thin), 16 UP10 = 12.5% base rate

    case floor   fires  UP10  precision   lift    recall    p
    $2,500          11     3  27%         2.2x    3/16=19%  0.141
    $1,000          14     6  43%         3.4x    6/16=38%  0.0024

    $1,000 fires: FTAI+17, VRT+16, INSM+15, PNR+13, FLEX+12, EFX+11,
                  HWM+5, MTZ+5, PWR+5, ALGN+0, GEV-2, DOV-2, STT-4, TTMI-28

**The thin band contributes 15 risk cases, 3 UP10, and ZERO fires.** The fire
list is IDENTICAL to the not-so-thin-only run, so adding thin changes only the
denominator: base rate 11.5% -> 12.5%, p 0.0013 -> 0.0024. Precision is
unmoved. This was never a thin / not-thin question - thin is pure dilution,
and three of the missed winners live there.

Where orders die once dormancy has been applied (order counts): dormancy
22,454, b1 $1,000/order 579, b2 >=2 lots 336, e LONG aggressor 253, d opened
116, f delta band 1. Dormancy is doing essentially all of the filtering; the
delta band rejects ONE order on this set and is therefore untested here.

**CEILING TEST, full set.** 2,000 shuffles of the UP10 labels among the 128
risk cases, best of the two floors: shuffled median 14%, p90 27%, p95 29%,
p99 36%, max 50%. Observed 43%, P = 0.0060 (12 of 2,000).

Standing caveats on all of it: one month of earnings, 14 fires, b3 lowered
after seeing which cases it dropped, and the delta band carries no weight on
this sample.

### Amendment 29c - 2026-11-15 - CLAUSE b3 LOWERED TO $1,000. The user: "1000 floor".

b3 was $2,500, set in Amendment 2/7 from execution cost. It is now $1,000,
the same value as b1, which means b3 stops being a separate hurdle for any
single-order case and only binds a case assembled from sub-$1,000 orders.

**WHAT THIS BUYS, on the full scheduled set (179 cases, risk 128, 12.5% base):**

    b3 = $2,500   11 fires,  3 UP10,  27%, lift 2.2x, recall 19%, p = 0.141
    b3 = $1,000   14 fires,  6 UP10,  43%, lift 3.4x, recall 38%, p = 0.0024

The three cases it admits are all winners and all the smallest positions on
file: INSM 2026-10-29 +14.8% ($2,480, short of the old floor by $20),
PNR 2026-10-27 +12.8% ($1,410), EFX 2026-10-20 +11.3% ($1,560).

**THE REASONING, which is what has to survive, not the p-value.** b3 was an
EXECUTION constraint living inside a DETECTION rule. The size of the position
the informed trader takes is their business; our minimum ticket is ours. Mixing
them made the detector blind to small informed positions for a reason that had
nothing to do with whether they were informed. Same error as the >=10% move
threshold, [[five-percent-threshold]]. Position sizing now happens AFTER the
detector speaks, in clause g, where it belongs.

**THE HINDSIGHT, UNCHANGED AND UNDISCHARGED.** I measured the $2,500 -> $1,000
difference after seeing which cases the old floor dropped. The structural
argument above is pre-registered reasoning; the 43% is not. The 18 Nov anchors
are the first fresh test and this clause is the thing being tested.

**WHAT DID NOT CHANGE.** b1 $1,000/order and b2 >=2 lots stand - they are what
stops the rule reading a one-lot print as a position. Dormancy stays at <=40
absolute (Amendments 29/29a). Clause g execution floors stay as written.

### Amendment 29d - 2026-11-15 - CLAUSE f IS SOUND, FREE, AND UNTESTABLE HERE

The user: "Delta band is logical though, informed will not bother buying
> 0.7 delta calls." The reasoning is right - a 0.75-delta call is mostly
intrinsic, so the buyer pays cash for stock exposure and discards the leverage
that makes the option worth the insider risk. Clause f STAYS.

But it earns no credit on this sample, and the reason is structural.

**ONLY 29 ORDERS REACH CLAUSE f on the full scheduled set, and 28 are already
inside the band:**

    delta        orders  cases
    0.10 - 0.25       1      1   rejected (ISRG 2026-10-16, FLAT -2.3%)
    0.25 - 0.40       2      2
    0.40 - 0.55      19     11
    0.55 - 0.65       7      3
    0.65 - 0.75       0      0   <- the clause's whole purpose, never exercised
    0.75 - 1.01       0      0

All nine orders inside the six UP10 fires sit 0.376 - 0.607, dead centre.

**THE ABSENCE OF DEEP-ITM BUYING IS A DORMANCY ARTEFACT, NOT A BEHAVIOURAL
FACT.** Delta mix as the clauses stack, dormancy applied LAST, 23,765 orders:

    stage                           orders   <0.25  0.25-0.65  0.65-0.75  >=0.75
    usable OI cell                   23765     22%        67%         3%      8%
    + $1,000 and >=2 lots             7775     13%        71%         4%     11%
    + opened (dOI >= own lots)        4791     14%        78%         1%      7%
    + LONG aggressor                   591     16%        78%         0%      6%
    + DORMANT (prior OI <= 40)          29      3%        97%         0%      0%

**34 orders are >=0.75 delta, bought LONG at the ask, >=$1,000, >=2 lots, and
OPENED. All 34 of them have prior OI above 40 - median 2,397 contracts.**
Deep-ITM strikes always carry open interest from covered-call writers and
long-dated holders, so dormancy removes every high-delta order before clause f
sees one. People DO buy deep-ITM calls aggressively; we simply never look at
them.

**CONSEQUENCE.** Clause f is pre-registered, logically grounded and costless
(1 rejection in 29). Keep it. But no part of the 43% may be attributed to it,
and it will remain untestable for as long as dormancy stands, because the two
clauses are not independent - dormancy IMPLIES low delta on a monthly expiry.
If the delta band is ever to be evaluated it needs a sample selected WITHOUT
dormancy.

### Amendment 29e - 2026-11-15 - RETRACTION. TODAY'S NUMBERS ARE IN-SAMPLE.

The user: "Wait, we also have SEALED group, no?" Yes, and I had been scoring
across it all session. Everything reported earlier today - the pooled 43%,
p=0.0024, the ceiling-test p=0.0060, the 50% on TEST156 at p=0.0002 - is
IN-SAMPLE and is retracted as evidence.

**PROOF that SCHED_TEST156 is the FITTING pool, not a holdout.** Section 6 of
this file records the in-sample reference as "71 sealed scheduled cases, 8
UP10, 1 UP_SOME, 50 FLAT, 5 DN_SOME, 7 DOWN10, <$100B". Matching that
signature against the draws:

    SCHED_PLAY80    76 cases   UP10  5  UP_SOME 16  FLAT 37  DN_SOME 11  DOWN10  7
    SCHED_TEST156   83 cases   UP10  8  UP_SOME  1  FLAT 59  DN_SOME  5  DOWN10 10

TEST156 matches on UP10 8, UP_SOME 1, DN_SOME 5; the <$100B cap drops 12 cases,
83 - 12 = 71. And every fire the clauses were developed from on 2026-11-13 is
in it with sealed=1: FTAI, FLEX, CLH, ALGN, VRT, FIX. Section 6 already says
"recorded, never a pass". I quoted it today as if it were a test.

**THE SPLIT, dormancy <=40, b3 $1,000:**

    pool                            cases  risk  fires  UP10  precision     p
    TEST156  (FITTED ON)               83    66     10     5  50%       0.0002
    PLAY80 + PLAY148 + earn5m          96    62      4     1  25%       0.515

**THE ONLY OUT-OF-SAMPLE READ.** 96 cases, risk 62, 10 UP10 = 16% base rate.

    FIRES   PNR  2026-10-27  earn5m   UP10     +12.8%  $1,410
            HWM  2026-10-29  PLAY80   UP_SOME   +5.3%  $3,400
            MTZ  2026-10-30  PLAY80   UP_SOME   +4.8%  $33,740
            PWR  2026-10-29  PLAY80   UP_SOME   +4.6%  $48,760

    BANDED      1 of 4 UP10 = 25% vs 16% base, p = 0.515. Expected 0.65
                winners on 4 fires, so this cannot distinguish anything.
    CONTINUOUS  fires mean +0.0662 log(1+gap) / median +0.0496
                not     mean +0.0054 / median +0.0045
                difference +6.08 pt, WITHIN-DATE permutation p = 0.1801

**ALL FOUR FIRES MOVED UP.** The gap>0 base rate in the risk set is 55%, so
4 of 4 positive has P = 0.092 on its own - suggestive, not evidence, and
chosen after the fact as a cut.

**STATUS, stated honestly: the rule has NO significant out-of-sample
evidence, and no refutation either.** Four fires with the right sign and
p=0.18 is what "not detectable yet" looks like. The pass line stands as
written: >=30 fires on >=20 dates.

**b3 IS NOW ALSO FITTED.** Two of the three cases the lower floor admitted
(INSM, EFX) are TEST156. The third, PNR +12.8% at $1,410, is out of sample
and is the lone out-of-sample UP10 - so the floor change is weakly supported
where it can be, but it was chosen on in-sample evidence and that stands.

**WHAT IS STILL CLEAN.** Amendment 29's structural findings do not depend on
labels: the thin band produces ZERO fires in either pool; dormancy cannot
scale with liquidity because attributability is absolute; clause f is removed
by dormancy before it can act. Those survive.

### Amendment 29f - 2026-11-15 - HOW MUCH WAS ACTUALLY FITTED. The user was right.

The user: "Honestly, I do not think 'fitted' was THAT MUCH fitted." Testable,
and the answer is that the fitting did not create the result - it inflated it
in sample and DAMAGED it out of sample.

**PROVENANCE OF EACH CLAUSE.** Inherited, never touched these cases: dormancy
OI<=40 on 5 prior sessions (from FROZEN_isolated_position, 2026-11-12), the OI
consistency gate (arithmetic), single-leg call, clause d dOI >= own lots,
clause e LONG aggressor. Fitted on TEST156: the premium floor ONLY - $400 ->
$2,500 on 2026-11-13 after seeing $2,500 removes CLH, restructured into
b1/b2/b3 on 2026-11-15, lowered to $1,000 today. The delta band came from the
reach / strike-rank work, not from these cases.

**CONFIG B = inherited clauses only, pre-fitting $400 floor, no lot rule, no
case total, no delta band. NOTHING in it was fitted on any of these cases.**

    pool      fires  UP10  precision   base    p
    FITTED       15     5  33%          9%   0.0017
    UNSEEN        9     2  22%         16%   0.4477

    UNSEEN fires: HRI+23, PNR+13, HWM+5, MSCI+5, MTZ+5, NOC+5, PWR+5,
                  WST+3, VRSN-1

    UNSEEN, config B, proper statistics against the 62-case risk set:
      DOWN-any   0 of 9 fires vs 26% of risk   P(<=0) = 0.0543
      UP-any     7 of 9 = 78% vs 44% of risk   P(>=7) = 0.0301
      UP10       2 of 9 = 22% vs 16% of risk   P(>=2) = 0.4477
      CONTINUOUS +6.43 pt, WITHIN-DATE permutation p = 0.0896

**WHAT THE FITTING BOUGHT AND WHAT IT COST.**

    FITTED pool   B 15 fires / 33% / p=0.0017  ->  A 10 fires / 50% / p=0.0002
    UNSEEN pool   B  9 fires / 22% / 2 UP10    ->  A  4 fires / 25% / 1 UP10

+17 points of precision on the pool it was fitted to, and out of sample it
threw away five fires including **HRI +23%, the largest unseen winner.** That
is the standard signature of a fitted threshold. The user's instinct is
confirmed: the 33% / p=0.0017 on TEST156 existed BEFORE any floor was tuned.

**THE REAL DISTINCTION THE UNSEEN POOL DRAWS: direction yes, magnitude no.**
UP-any p=0.030 and zero down-fires at p=0.054, against UP10 p=0.448. The rule
picks the SIDE out of sample and says nothing about the SIZE - exactly the
standing premise ([[feedback-direction-not-magnitude-is-a-premise]]), and the
reason the long-call payoff model is the weak link: a +5% gap on a 0.5-delta
call bought pre-earnings is roughly break-even after the IV crush, and five of
the nine fires are +3% to +5%.

**CAVEATS, stated.** I ran config B after config A read weakly out of sample.
B's parameters have prior provenance, which is why it is defensible, but
choosing to present it now is still a look, and three configs times several
statistics means 0.030 and 0.054 are NOMINAL. 9 fires on 8 dates.

**NOT CHANGED HERE.** b1/b2/b3 stay where Amendment 29c left them. The floors
now have no out-of-sample support and config B is better out of sample on
every statistic, so reverting b to the inherited $400 is the obvious next
question - but that is a spec decision for the user, not another ratchet
applied on the strength of one more look.

### Amendment 29g - 2026-11-15 - CORRECTION TO 29f. THE DOLLAR FLOOR IS INERT;
### THE LOT RULE IS LOAD-BEARING, AND IT IS JUDGMENT, NOT FITTING.

The user: "I simply thought the $400 floor was not practical and no big $ for
informed and thus for us. Raising 400 was not a 'fitting' exercise: If 1-2
contracts bought for around 400 what significance can that have?"

**AMENDMENT 29f's CONCLUSION IS RETRACTED.** I wrote that the fitted floors
"cost five fires including HRI +23%, the largest unseen winner" and called it
the signature of overfitting. Wrong. Clause-by-clause on the unseen pool:

    variant added to config B            fires   removes
    + b1 only  ($1,000 per order)            9   NOTHING
    + b3 only  ($1,000 case total)           9   NOTHING
    + f only   (delta 0.25-0.65)             8   NOC+5
    + b2 only  (>=2 lots)                    4   HRI+23, MSCI+5, NOC+5, WST+3, VRSN-1

**THE DOLLAR FLOOR - the ONLY clause that was ever outcome-informed - REMOVES
NOTHING OUT OF SAMPLE.** The 9 -> 4 cut is entirely b2, the 2-lot rule, whose
justification in this file has always been judgment and never a measurement:
"a single contract is not a position someone takes insider risk for, at ANY
price." So there is no fitting cost to find. The $400 -> $2,500 -> $1,000
history is noise about an inert parameter.

**AND THE FIVE REMOVED CASES ARE EXACTLY WHAT THE USER DESCRIBED.** All five
fire on ONE-CONTRACT orders. HRI +22.7% is three separate 1-lot buys at $750,
$800 and $1,000. It is not a lost winner - it is a coin that landed well, and
b2 is right to exclude it.

**ONE CORRECTION TO THE USER'S PREMISE, which strengthens the conclusion.**
These are not $400 trades. Of the 29 qualifying orders in the unseen risk set,
19 (66%) are one contract, and their MEDIAN cost is $1,190 per contract - NOC
is a single contract at $3,620, PWR's are $4,420 each. So a dollar floor can
never express "not a real position"; only a LOT floor can. b1 and b3 were
always the wrong instrument for the intent, which is why they measure as inert.

**CLAUSE f IS NOT INERT AFTER ALL - correcting 29d.** It removes NOC, delta
0.713, out of sample. 29d said the band never acts because dormancy removes
every high-delta order first; that was true of the FITTED pool only. On fresh
cases it fires exactly on the behaviour the user predicted: a deep-ITM single
contract, which no informed buyer takes.

**CONSEQUENCES FOR THE SPEC.**
  * b2 >= 2 contracts is the load-bearing size clause. Keep it. It is the
    only one of the four that does anything.
  * b1 and b3 are inert on this sample. b3 at $1,000 is now identical to b1
    and removes nothing; it is a DEAD CLAUSE and should be retired rather
    than carried as if it were doing work.
  * The out-of-sample result therefore stands at CONFIG A, not B:
    4 fires, all positive, UP-any 4 of 4 vs 44% base p=0.0315, zero down-fires
    p=0.2925, continuous +6.08 pt within-date p=0.1799.
  * Config B's 9 fires were admitting one-lot noise and must not be quoted.

### Amendment 29h - 2026-11-15 - $10,000 ACROSS THE FOUR OUT-OF-SAMPLE FIRES

Entry at the close of the session AFTER the signal day (the signal needs
OI(d+1)), paid at the ASK = close + half the spread measured at the order's
own NBBO. Exit at the event session's close, sold at the BID. $0.65 per
contract each way. $2,500 per fire, floor to whole contracts, no leverage,
unspent cash idle. Marks are real closes, never intrinsic.

    sym  entry       exit        entry   exit  lots   cost  proceeds     P&L
    PNR  2026-10-21  2026-10-27   2.43   9.89    10   2433      9884   +7451
    HWM  2026-10-22  2026-10-29   5.36   5.86     4   2148      2340    +192
    PWR  2026-10-22  2026-10-29  21.19  55.82     1   2119      5582   +3462
    MTZ  2026-10-29  2026-10-30  11.45   8.46     2   2291      1691    -600

    deployed $8,992 (90%), idle $1,008, ending value $20,505
    P&L  +$10,505  =  +105.0% on $10,000   (+116.8% on deployed)
    at the MID with no commission: +110.2%, so execution costs 5.2 points

**EVERY REASON NOT TO BELIEVE IT, in order of force:**

  1. **PNR is 71% of the profit** and it is the weakest case in the set. Its
     strike had prior OI 8/9/12/12/14 - genuinely dormant - but on 2026-10-16
     someone traded 1,214 contracts there and OI jumped to 1,220. Our 6-lot
     order on 10-19 is the TAIL of that build, and the detector only admitted
     it because OI publishes a session late ([[oi-lag-and-missing-data]]).
     We did not find the position; we found its wake.
  2. **Two trades are the whole result.** PNR + PWR = 104 of the 105 points.
     Drop PNR and it is +30.6%. HWM + MTZ together are -$408.
  3. **Direction right, magnitude wrong, twice.** MTZ lost 26.2% on a +4.8%
     stock move and HWM made 8.9% on +5.3% - the IV crush eats a correct call.
     This is the same finding as the banded test: UP-any p=0.030, UP10 p=0.448.
  4. **Not four independent bets.** PWR and MTZ are direct peers (Quanta,
     MasTec), HWM and PNR also industrials, and PWR/HWM entered the same
     session. [[sector-clusters-one-name]]: the effective n is below 4.
  5. **CORRECTED 2026-11-15 - the earlier "our own ticket fails clause b2"
     was a FALSE SYMMETRY.** The user: "Hey, we were talking re 400." Right.
     b2 is a clause for reading SOMEONE ELSE'S intent - a 1-lot order does
     not look like conviction - and it says nothing about the size of OUR
     ticket. Our single PWR contract costs $2,119, which is 21% of a $10,000
     account: the opposite of insignificant. I conflated lots with dollars
     again, the same error Amendment 29g corrected an hour earlier.
     The REAL constraint is lumpiness, not materiality: at $2,500 per slot a
     $2,119 contract is an all-or-nothing 1-lot bet with no way to scale,
     so position size cannot be controlled - not that the position is small.
  6. Entry-day volumes were 4-21 contracts, so the closes used as marks are
     thin, and the exit assumes a fill at the bid into a post-gap market.

**WHAT TO TAKE FROM IT.** Not an expected return. The honest reading is that
a correct direction call on a near-ATM call pays asymmetrically - +306% and
+163% against -26% and +9% - which is the shape the long-call expression
needs, measured on four trades dominated by one case we caught by accident.

### Amendment 29i - ALL 14 FIRES on $10,000 (the question spanned both pools)

Same conservative construction as 29h, applied to every fire: earliest
qualifying order's contract, entry at the ASK on the session after the signal,
exit at the BID on the session the move lands in, $0.65 per contract each way.

    sym   pool    stock    entry    exit   option    sym   pool    stock   option
    PNR   UNSEEN  +12.8%    2.43    9.89   +308%     FLEX  FITTED  +11.6%   +30%
    FTAI  FITTED  +17.1%    8.33   24.52   +194%     GEV   FITTED   -1.9%   +10%
    PWR   UNSEEN   +4.6%   21.19   55.82   +163%     HWM   UNSEEN   +5.3%    +9%
    EFX   FITTED  +11.3%    9.76   25.55   +162%     MTZ   UNSEEN   +4.8%   -26%
    INSM  FITTED  +14.8%    6.30   15.00   +138%     DOV   FITTED   -2.2%   -29%
    VRT   FITTED  +16.5%   21.83   50.21   +130%     ALGN  FITTED   +0.0%   -59%
                                                     STT   FITTED   -4.1%   -69%
                                                     TTMI  FITTED  -27.5%   -88%

    equal-weight   mean +62.4%   median +20.0%   9 wins of 14
    by pool        FITTED n=10 mean +41.9% median +20.0%
                   UNSEEN n= 4 mean +113.6% median +86.3%

**$10,000 CANNOT TAKE ALL 14.** At $10,000/14 = $714 per fire only FOUR are
affordable as whole contracts - GEV costs $3,127 per contract, VRT $2,183,
PWR $2,119 - and that version returns only +19.3%.

**THE REALISTIC SIZING.** The holding windows overlap at most 8 deep (on
2026-10-26/27/28), so capital recycles and $10,000/8 = $1,250 per position is
the operative rule. 11 of 14 become affordable; VRT, GEV and PWR are still
skipped.

    total cost $9,870 over three weeks, proceeds $15,884
    P&L  +$6,014  =  +60.1% on the $10,000 account

**THE CAPITAL CONSTRAINT IS NOT COSMETIC: it skipped PWR +163% and VRT +130%,**
two of the six big winners, because one contract cost more than the slot. The
rule selects $500-$3,100 contracts and a $10,000 account cannot hold a
diversified book of them. This is a sizing problem to solve BEFORE the clause
work, not after.

**WHY THE MEAN IS NOT THE EXPECTATION.** Mean +62% against median +20%: six
trades of +130% to +308% carry everything, and ten of the fourteen are
in-sample. The loss side is what the structure guarantees - TTMI -88%,
STT -69%, ALGN -59% - so a long call pays the asymmetry correctly, but 43%
of fires producing the winners is exactly the UP10 rate the banded test could
not establish out of sample (p=0.448).

**ALSO NOT MODELLED.** Eight concurrent positions in one week of October means
the book is one market shock from a correlated drawdown, and there is no stop,
no roll and no partial exit in any of these figures.

### Amendment 29j - ALL 14 FIRES, EQUAL-ISH SLOTS. The account size that fits.

The user: "take all fires in as equal ratios as we can... 12K, 8K whatever
fits." Slot = account / 8 (the measured maximum of concurrent holding windows),
whole contracts, floor. Peak SIMULTANEOUS exposure verified against the
account - the turnover figures are three weeks of recycling, not open risk.

    account   slot    fires  peak exposure        turnover    P&L      return
    $10,000   $1,250     11  $ 9,870 (99%)        $  9,870  +$ 6,014   +60.1%
    $25,000   $3,125     13  $18,456 (74%)        $ 33,557  +$22,102   +88.4%
    $50,000   $6,250     14  $40,753 (82%)        $ 75,281  +$46,771   +93.5%
    $100,000  $12,500    14  $91,268 (91%)        $162,552  +$100,491 +100.5%
    $250,000  $31,250    14  -                    $426,185  +$266,304 +106.5%
    $1,000,000                14  -                $1.74M    +$1.08M   +108.0%

**ALL 14 NEED $50,000.** At $25,000 GEV misses by $3 - its contract costs
$3,128 against a $3,125 slot. Below that the rounding drops the expensive
contracts, which is why the small-account returns are LOWER: $10,000 skips
VRT (+130%), GEV (+10%) and PWR (+163%).

**WHY THE ACCOUNT RETURN EXCEEDS THE PER-TRADE MEAN.** Equal-weight mean per
trade is +62.4%, but 14 positions pass through 8 slots in three weeks, so
turnover is 1.74x the account: 62.4% x 1.74 = 108%, which is exactly the
$1,000,000 row. The convergence confirms the model - at large size rounding
vanishes and the account return is just the per-trade mean times turnover.

**AT $100,000, the architecture's per-system size** ([[ten-system-architecture]]),
weights land at 75-99% of slot, every fire is taken, peak exposure is 91% of
the account on 2026-10-26 with 8 positions open, and the three weeks return
+$100,491.

**THE 91% PEAK IS THE RISK STATEMENT, not the return.** On 2026-10-26 the book
is FTAI, VRT, INSM, FLEX, GEV, PNR, HWM and PWR simultaneously - eight long
calls, all industrials-heavy, all pre-earnings, in one week. The drawdown case
is not TTMI -88% on one slot, it is a market shock across eight. Nothing here
models that, and ten of the fourteen fires are in-sample.

### Amendment 29k - ONE SAMPLE. The fitted/unseen split is dropped as primary.

The user: "Again, we did not fit much on 'in-sample'. It's all one set."
Accepted, and Amendment 29g is the evidence for it: the ONLY clause ever
chosen with outcomes in view is the dollar floor, and it measures INERT -
b1 and b3 remove nothing on fresh cases. Every load-bearing clause has
outside provenance: dormancy 40/5 from FROZEN_isolated_position 2026-11-12,
the OI gate from arithmetic, clause d from the user's own objection, clause e
the aggressor field, clause f from the reach / strike-rank work. The split
therefore carries almost no content and the 179 cases are ONE SAMPLE.

**RESIDUAL CAVEAT, the honest remainder:** the rule's SHAPE - which clauses to
include and in what order - was explored while looking at October. That is
weak contamination of clause SELECTION, not of parameter VALUES, and the
ceiling test is the instrument for it.

**THE HEADLINE, one sample.** 179 scheduled cases, risk set 128, 16 UP10 =
12.5% base. 14 fires, 6 UP10 = 43%. Ceiling test, 2,000 label shuffles:
median 14%, p95 29%, max 50%, observed 43%, **p = 0.0060**.

    sym   anchor       stock    entry    exit   option   band
    PNR   2026-10-27  +12.8%     2.43    9.89   +308%    UP10
    FTAI  2026-10-29  +17.1%     8.33   24.52   +194%    UP10
    PWR   2026-10-29   +4.6%    21.19   55.82   +163%    UP_SOME
    EFX   2026-10-20  +11.3%     9.76   25.55   +162%    UP10
    INSM  2026-10-29  +14.8%     6.30   15.00   +138%    UP10
    VRT   2026-10-28  +16.5%    21.83   50.21   +130%    UP10
    FLEX  2026-10-28  +11.6%     9.19   11.94    +30%    UP10
    GEV   2026-10-28   -1.9%    31.27   34.40    +10%    FLAT
    HWM   2026-10-29   +5.3%     5.36    5.86     +9%    UP_SOME
    MTZ   2026-10-30   +4.8%    11.45    8.46    -26%    UP_SOME
    DOV   2026-10-22   -2.2%     8.45    5.98    -29%    FLAT
    ALGN  2026-10-29   +0.0%     8.03    3.29    -59%    FLAT
    STT   2026-10-14   -4.1%     6.96    2.15    -69%    DN_SOME
    TTMI  2026-10-22  -27.5%     7.27    0.88    -88%    DOWN10

    per trade   mean +62.4%   median +20.0%   9 wins of 14
    winners     n=9  mean +127%        losers n=5 mean -54%
    BREAKEVEN WIN RATE 30%, OBSERVED 64%

    account     $50,000  all 14, peak exposure 82%, +$46,771  = +93.5%
                $100,000 all 14, peak exposure 91%, +$100,491 = +100.5%

**THE BREAKEVEN IS THE NUMBER THAT MATTERS.** +127% on winners against -54%
on losers needs a 30% win rate; the sample ran 64%. That is the margin, and
it is why the magnitude null (UP10 p=0.448 out of sample) does not sink the
trade: PWR made +163% on a +4.6% stock move because its strike went from OTM
to ITM, so UP_SOME cases are not automatically losers.

**WHAT ONE MONTH STILL CANNOT TELL US.** Fourteen fires on eight anchor dates,
eight of them open simultaneously on 2026-10-26, industrials-heavy. The
drawdown case is not TTMI -88% in one slot, it is a market shock across eight.
Pass line unchanged: >=30 fires on >=20 dates.

### Amendment 29l - 2026-11-15 - THE PNR WAKE: clause c has a one-row blind spot

PNR 2026-10-27 is 35% of the summed trade return. It should not have fired, and
the reason is a clause-implementation gap, not bad luck.

**THE OI STAMP CONVENTION, proved on this contract.** Volume on 2026-10-16 was
1,214 contracts; OI stamped 10-16 is 14; OI stamped 10-19 is 1,220. The
difference, 1,206, matches the 10-16 volume. **So an OI stamped on day d reports
the position AFTER day d-1 traded.**

    stamped       OI   volume   close    reports the position after
    2026-10-12    10        3    2.58    2026-10-07
    2026-10-13     9        1    2.67    2026-10-12
    2026-10-14    12        4    2.30    2026-10-13
    2026-10-15    12        2    3.60    2026-10-14
    2026-10-16    14     1214    2.84    2026-10-15   <- 1,214 TRADE HERE
    2026-10-19  1220       21    2.35    2026-10-16   <- the build appears
    2026-10-21  1239       21    2.40    2026-10-19   <- our 6 lots appear

**WHAT CLAUSE c READ.** The five stamps before the signal day 2026-10-19:
10, 9, 12, 12, 14. Max 14, so DORMANT. Every one of those stamps reports a
session that ended before the build happened.

**WHAT IT DID NOT READ.** The stamp ON the signal day: 1,220 contracts. That
row was published on the morning of 10-19 and our order traded later that day,
so **the build was public information before we traded.** The clause simply
never looks at that row. This is a blind spot, not a look-ahead violation on
our side - fixing it uses strictly less future information, not more.

**SO "WAKE" MEANS THIS.** The clause claims "nobody held this contract, and now
somebody does". At the moment of our order, 1,220 contracts were already held.
Our six lots are a latecomer at a strike somebody else had loaded three sessions
earlier. If the 10-16 buyer knew something, we did not detect them - we detected
the second-order consequence of their trade still being visible in the chain.

**THE FIX AND WHAT IT COSTS.** Add "OI stamped on the signal day <= 40":

    as frozen (5 prior stamps)   14 fires, 6 UP10 = 43%, p = 0.0024
    WITH the signal-day stamp    11 fires, 5 UP10 = 45%, p = 0.0048
    removed: PNR +12.8%, GEV -1.9%, DOV -2.2%

Precision is unchanged (43% -> 45%), p is slightly worse on fewer fires, and the
ECONOMICS get materially worse because PNR was +308% and 35% of the summed
return. **That asymmetry is the argument for the fix rather than against it:
a correctness repair that costs performance is not being chosen for its result.**

**WE CANNOT INSPECT THE BUILD.** There are NO PNR call orders on file for
2026-10-16 at all, so the 1,214 contracts are invisible in our order tape - the
playground collection does not cover that session for that name. If the real
informed order is in there, the detector never had a chance to see it and this
is a RECALL failure one session earlier, not a precision problem.

**RECOMMENDATION, for the user to decide.** Apply the fix. The clause as written
does not test what it claims, and the version that does is strictly more
conservative. Carry 11 fires / 45% as the headline and re-run the economics.

### Amendment 29m - 2026-11-15 - THE QUOTE-COVERAGE BIAS IS STILL HERE. 3.43x -> 1.84x.

The user: "We previously found that our set was hindsight biased and pointing
the detector 'through' bad cases. Could it be here as well?" **Yes, and I broke
my own written rule on the one failure mode it exists to prevent.**

The rule, from [[quote-coverage-selected-on-outcome]], written 2026-11-13:
*"NEVER COMPUTE PRECISION WHILE QUOTE COVERAGE IS BELOW ~90%, AND ALWAYS
TABULATE COVERAGE BY OUTCOME BEFORE ANY FILTER RESULT."* Coverage is 86% at
case level and **48% at order level**, and I never tabulated it by outcome
until asked. `fill_quotes_all.py`'s sort WAS fixed to outcome-blind (line 155),
but the rows fetched under the old `BAND_ORDER` are still in the file.

**COVERAGE BY OUTCOME, cases that have a qualifying order reaching clause c:**

    UP10       7 of  7 = 100%        orders:  32 of 68 = 47%
    DN_SOME    3 of  3 = 100%                  8 of  8 = 100%
    FLAT      12 of 14 =  86%                 42 of 71 = 59%
    DOWN10     4 of  5 =  80%                 28 of 76 = 37%
    UP_SOME    4 of  6 =  67%                 25 of 59 = 42%
    ALL       30 of 35 =  86%                135 of 282 = 48%

The gap is NOT statistically established - UP10 7/7 against the others 23/28
gives Fisher one-sided p = 0.303, and cells of 3 to 14 cannot show it either
way. **But the rule does not require it to be established.** Unequal coverage
across outcome bands is selection on the answer whether or not the sample can
prove it, and the direction here is the unfavourable one.

**THE TWO DENOMINATORS, both legitimate:**

    all 128 risk cases        14 fires, 6 UP10 = 43% vs 12.5%  lift 3.43x  p=0.0024
      -- valid ONLY if a missing quote is random, which the BAND_ORDER
         history says it is not
    the 30 quote-covered      14 fires, 6 UP10 = 43% vs 23.3%  lift 1.84x  p=0.0253
      -- conditions on coverage. THIS IS THE HEADLINE FROM NOW ON.

**AND THE NUMBER THAT SHOULD HAVE BEEN OBVIOUS EARLIER: the fire rate in the
pool it can actually see is 14 of 30 = 47%.** A detector that fires on half of
what it can see is not selective. Most of the apparent 3.43x came from the 98
risk-set cases for which no quote was ever fetched - cases the detector never
examined at all, counted as correct declines.

**WHAT SURVIVES UNCHANGED**, because none of it is a precision figure: the thin
band produces zero fires; dormancy cannot scale; the dollar floors are inert
while the lot rule does the work; clause e's signal-day blind spot; the
breakeven arithmetic (+127% winners against -54% losers needs 30%).

**WHAT TO DO.** The quote backfill is the deadline item for exactly this reason.
Precision figures should not be quoted again until order-level coverage on the
risk set passes ~90%. At 48% the honest statement is 1.84x, p = 0.025, on 14
fires in a 30-case visible pool.

### Amendment 29n - 2026-11-15 - CLAUSE c REMOVED: THE DOWN-SUPPRESSION IS A
### COVERAGE ARTEFACT. This is the most serious finding of the session.

The user: "What would happen with no clause c?" Dropping it removes the quote
requirement entirely, so there is NO coverage selection left and the full
128-case risk set is a fair denominator. Result:

    variant                                 fires  UP10  prec   lift      p
    WITH clause c (aggr == LONG)               14     6   43%  3.43x  0.0024
    quoted and NOT SHORT (excl. known sells)   26     7   27%  2.15x  0.0205
    NO clause c (any aggressor)                34     7   21%  1.65x  0.0900

    NO clause c, grouped:
      UP-any    13 of 34 = 38%  vs 27% of risk   p = 0.0602
      DOWN-any   8 of 34 = 24%  vs 22% of risk   p = 0.7017   <- FLAT

**THE UNBIASED VERSION IS NOT SIGNIFICANT, AND THE DOWN SUPPRESSION IS GONE.**

**WHY CLAUSE c REMOVES THE 20 IT REMOVES - the split that matters:**

    quoted, printed INSIDE the spread (UNSIGNABLE)   11   of which 1 UP10
    quoted, read SHORT (a genuine sale)               5   of which 0 UP10
    never quoted at all                               6   of which 0 UP10

So roughly **5 of 20 removals are substantive** - we actually know somebody
sold. The other 15 are EPISTEMIC: the order filled inside the spread by design
(the retail auction channel, AMENDMENT 1 §2) or no quote was ever fetched.

**AND THE CRASH CASES SETTLE IT.** The four DOWN10 fires clause c removes:

    COIN -10.7%   32 qualifying orders, NONE quoted
    FTNT -20.2%    5 qualifying orders, NONE quoted
    FORM -11.9%    8 unquoted + 1 INSIDE
    FFIV -20.6%    1 unquoted + 1 INSIDE

**NOT ONE was removed because it read as a sale.** All four were removed because
we cannot sign them. The detector's refusal to fire before crashes - its only
distinguishing property since 2026-11-13 - is substantially a record of which
crash cases we never fetched quotes for.

**WHAT CLAUSE c COSTS WHEN IT WORKS.** Of the 20 removed, exactly ONE is a
winner: FDXF +14.7%, removed because its order printed INSIDE. So the clause
does concentrate - 34 fires to 14, losing 1 of 7 winners - but we cannot
currently distinguish "it selects informed buyers" from "it selects cases whose
quotes we happened to fetch", because the two are confounded by construction.

**THE HONEST RANGE.** Three constructions, three lifts: 1.65x unbiased but
quote-blind, 1.84x conditioning the denominator on coverage, 2.15x excluding
only KNOWN sells. **All three sit between 1.6x and 2.2x; the 3.43x does not.**
That convergence is the useful part - the real magnitude is probably ~1.7-2.1x
with p between 0.02 and 0.09, and the 3.43x was the coverage bias.

**CONSEQUENCE FOR THE SPEC.** No change to the clauses: clause c stays, because
firing on a written call is a known catastrophic failure mode
([[detector-needs-long-calls]]) and the permissive version here is
undiscriminating rather than inverted. But:

  1. **The DOWN10-zero claim is WITHDRAWN as evidence.** It is not a property of
     the rule on this sample; it is a property of the quote file.
  2. **No precision figure stands until order-level coverage passes ~90%.** The
     backfill is now the binding item on the whole project, not a background job.
  3. **The INSIDE bucket is the priority**, not the unquoted one: 11 of 20
     removals are orders we HAVE a quote for and still cannot sign. That is
     AMENDMENT 1 §2's retail-exclusion defect, and it is costing a winner
     (FDXF) as well as four crash cases.

### Amendment 29o - 2026-11-15 - LEAN CANNOT SIGN THE INSIDE BUCKET (direction null)

The user: "within the inside-the-spread bucket, conditioned on the channel,
does closeness to the ask still carry direction?" **No.**

    72 INSIDE orders reaching clause c, across 25 cases, 7 UP10

    the measure is MEANINGFUL on these - relative spread p25 5%, median 8%,
    p75 11%, and 62 of 72 under 20% of mid. This is not the HRI-style
    0.70/4.50 quote where mid-ness says nothing.

    where they printed, 0 = bid, 1 = ask:
      p10 0.25  p25 0.33  median 0.50  p75 0.62  p90 0.80
      ask-ish (>0.70) 14    middling (0.30-0.70) 46    bid-ish (<0.30) 12

    CASE LEVEL, max fraction-of-spread per case against UP10:
      AUC 0.405   permuted median 0.492, p95 0.722, max 0.944
      P(permutation >= observed) = 0.7680

**AUC BELOW 0.5 AND p=0.77.** Nothing, and marginally backwards.

**THE MECHANISM.** 64% of these prints land in the middle 40% of the spread
because that is what a price-improvement auction DOES - it splits the spread by
rule. The fill price reports the MECHANISM, not the trader's urgency. This
confirms [[aggressor-lean-is-an-attribute]] inside the one bucket where it
would have mattered, and closes the lean route for signing.

**WHY THE BUCKET STILL MATTERS.** Orders reaching clause c, by reading:

    NO QUOTE  137      INSIDE  72      LONG  28      SHORT  20

INSIDE is 2.6x the LONG bucket. Signing it would transform the sample.

**THE INSTRUMENT ALREADY EXISTS AND IS DEMOTED.** AMENDMENT 3 §2: the
quote-displacement signer, 80.1% accuracy against a 60.4% majority baseline on
2,225 short-gap orders, forward AUC 0.673 against backward 0.456 (so not a
stale-quote artefact), permuted null 0.500 / p95 0.513. It was demoted to
backward-only because the forward feed states the aggressor and we agreed not
to keep cutting the October sample.

**THE JUSTIFICATION HAS CHANGED, and that is the argument for reinstating it on
the October corpus.** It is no longer about extracting a better number from an
old sample. It is about repairing a SELECTION DEFECT that invalidated the
DOWN10-zero claim (AMENDMENT 29n): four crash cases were excluded because they
could not be signed, not because they read as sales. A tool that signs the
INSIDE bucket tests whether that exclusion was substantive or epistemic - which
is a correctness question, not a performance one.

**NEXT, in order.** (1) Run the displacement signer over the INSIDE orders on
the risk set. (2) Re-score with the enlarged signable population and report
whether the four crash cases fire. (3) Only then quote a precision figure.

### Amendment 29p - 2026-11-15 - dxFeed STATES THE SIGNED VOLUME AND WE NEVER
### COLLECTED IT. This supersedes 29o's recommendation.

The user: "but dxFeed does have a direction and aggressor, right?" Yes - and
the field we need is on the DAILY CANDLE, which reaches back years, not just on
the 4-day trade stream.

`tastytrade.dxfeed.Candle` exposes **bid_volume** and **ask_volume**: the
aggressor-signed volume split per contract per day, STATED by the exchange.
`tns_oi.py`'s COLS stores volume, open_interest, close, vwap, count and
imp_volatility and **drops both**. So the signed split has been available for
the entire October corpus and was never written to disk.

**WHY DORMANCY MAKES A DAILY AGGREGATE NEARLY ORDER-LEVEL.** Our qualifying
orders as a share of their contract-day volume, 83 contract-days / 257 orders:

    p10 12%   p25 33%   median 58%   p75 79%   p90 93%
    >= 50% of the day: 50 of 83 (60%)
    >= 70% of the day: 31 of 83 (37%)
    >= 90% of the day: 13 of 83 (16%)

By current signability: signed days median share 69%, INSIDE-only days 45%,
never-quoted days 55% - and 22 of the 54 unsignable contract-days carry just
ONE order, where the daily split IS the order.

**IT RESOLVES ALL FOUR CRASH CASES, which is the whole point:**

    FORM -11.9%  2026-10-26 K115   95 of 104 lots = 91%, ONE order, INSIDE
    FFIV -20.6%  2026-10-22 K450    2 of   2 lots = 100%, one order, unquoted
    FTNT -20.2%  2026-10-21 K175    6 of   7 lots = 86%, two orders, unquoted
    COIN -10.7%  2026-10-27 K167.5 54 of  69 lots = 78%, four orders, unquoted

**WHY THIS BEATS AMENDMENT 29o's displacement signer:**
  1. STATED, not inferred - it does not inherit the failure that killed lean
     (29o): the matching engine knows which side rested.
  2. Covers ALL 257 orders including the 137 never quoted. The backfill and the
     signer each repair one bucket; this repairs both.
  3. Cheap - the candle feed already reaches back years and `oi_refetch.py`
     rewrote 92,640 rows last night. Two extra columns.

**LIMITS, to check on arrival rather than assume:**
  * On multi-order days the split gives the aggregate direction of OUR orders,
    not per-order. For a 13-order campaign at one dormant strike that is
    arguably the better question, but it is a different question.
  * bid_volume + ask_volume may not sum to volume - midpoint trades belong to
    neither. Measure the residual before using the ratio.
  * It cannot separate our order from other participants' on the 33 days where
    our share is under 50%. Those stay unresolved.

**PROPOSED, NOT STARTED.** Add bid_volume/ask_volume to the candle collector and
re-pull October. Then re-score, and report whether the four crash cases fire -
that is the test of whether AMENDMENT 29n's exclusion was substantive or
epistemic. AMENDMENT 29o's signer drops to a fallback for the sub-50% days.

### Amendment 29q - 2026-11-15 - THE DOWN10-ZERO PROPERTY DOES NOT SURVIVE.
### COIN AND FORM FIRE ONCE SIGNED. (probe result, full re-score pending)

Probed the four crash cases' OWN contracts with the stated split. Note the
expiries: COIN and FTNT are 261113 and FFIV's C450 is 261218 - NOT the 261120
most fires use. dxFeed served all nine, including the two already-expired 261113
series, confirming candles reach expired contracts.

    contract           date        our/day  bid_v  ask_v  verdict
    COIN C167.5    2026-10-27   54/69 =78%      1     68  FIRES - 68 of 69 AT THE ASK
    COIN C167.5    2026-10-26   32/53 =60%     26     27  fires, but 27v26 is a TIE
    COIN C160      2026-10-26   80/115=70%     68     47  blocked, net SOLD
    FORM C115      2026-10-27   22/24 =92%      9     15  FIRES
    FORM C115      2026-10-26   95/104=91%    100      4  blocked - the 95-lot
                                                          SINGLE order was a SALE
    FTNT C175      2026-10-21    6/7  =86%      4      3  blocked, net SOLD
    FTNT C180      2026-10-23    6/8  =75%      5      3  blocked, net SOLD
    FFIV C450      2026-10-22    2/2  =100%  None   None  NO SPLIT SERVED

**TWO OF FOUR FIRE.** COIN -10.7% and FORM -11.9%. COIN's is decisive: 68 of 69
contracts at the ask, at a dormant strike, with our orders 78% of the day, two
sessions before a -10.7% crash. **That is a genuine cross-fire.**

**SO THE DOWN10-ZERO CLAIM IS NOT MERELY UNPROVEN - IT IS PARTLY FALSE.**
AMENDMENT 29n said the four crash cases were excluded epistemically rather than
substantively. Half of that is now settled: two were excluded because we could
not read them, and reading them makes them fire.

**FORM IS THE MOST INSTRUCTIVE ROW.** A single 95-lot order, 91% of its
contract-day, at a dormant strike - the textbook shape of this detector's
target - and the stated split says it was SOLD into the bid. Clause c had it as
INSIDE, i.e. unknown. Position in the spread could never have told us; the
stated split does, and it says the opposite of what the clause set assumes.

**A LIMITATION THAT CUTS AGAINST THE WHOLE ROUTE.** The three days with no split
carry volumes of 2, 5 and 6 contracts. **The split goes missing precisely on the
thinnest days**, which is where dormant strikes live. Overall coverage is 97%
of call-days with volume > 0, but 3 of 14 here. Measure this properly on the
full re-pull: coverage as a function of contract-day volume, because if it fails
below ~10 contracts a day it fails on our population.

**TERMINOLOGY, since it was asked and the file should not be loose about it.**
"Signable" = the AGGRESSOR axis, bought vs sold. It is NOT open vs close. Those
are two of the three meanings of "side" and they belong to different clauses:
contract type is clause a, aggressor is clause c, and open vs close is published
by nobody and reached only through open interest in clause d. The signed split
repairs direction and leaves clause d exactly where it was.

STATUS: this is a 14-contract-day probe on 4 cases. `rescore_signed.py` runs on
all 128 once the re-pull finishes, with the two share floors pre-registered.

### Amendment 29q(ii) - correction of framing. "PARTLY FALSE" IS THE GOOD CASE.

The user: *"'it's partly false' - partly is already good news."* Correct, and
29q framed it backwards.

**THE ALTERNATIVE WAS "ENTIRELY FALSE"** - all four crash cases firing, which
would have meant clause c excluded them purely for unreadability. That is not
what happened. FTNT was blocked SUBSTANTIVELY: both attributable days read net
sold, 4v3 and 5v3. The rule declined it on evidence. FFIV is unresolved, so at
worst two of four are genuine declines.

**AND THE SPLIT'S REAL VALUE IS WHAT IT BLOCKS, not what it admits:**

    FORM C115 2026-10-26   ONE 95-lot order, 91% of the contract-day,
                           dormant strike   ->  100 bid vs 4 ask = A SALE
    COIN C160 2026-10-26   80 of 115 lots   ->   68 bid vs 47 ask = net sold
    FTNT, both days                         ->   net sold

FORM's is the ARCHETYPAL TARGET SHAPE of this detector - one large order
dominating a dormant strike days before a big move - and the stated split says
it was a SALE. Clause c filed it INSIDE, i.e. unknown, and position in the
spread could never have resolved it ([[aggressor-lean-is-an-attribute]], 29o).

**SO THE SIGNED SPLIT IS A DISCRIMINATOR, NOT MERELY A BIAS REPAIR, and it may
RAISE precision rather than lower it** - by removing sellers from the existing
fire list as well as by admitting crashes. Of the 14 current fires, an unknown
number will read net sold and drop out. **That count is the number that decides
whether this route helps or hurts, and it is what `rescore_signed.py` returns.**

Recorded so the earlier pessimism is not inherited: 29q's "does not survive"
applies to the DOWN10-ZERO CLAIM AS EVIDENCE, which was always resting on
missing data. It does not mean the rule got worse - that is unmeasured until the
re-score, and the mechanism above argues it could go either way.

### Amendment 29r - 2026-11-15 - WHAT dxFeed SAYS ABOUT COIN: A CROSS-EXPIRY
### STRUCTURE THAT CLAUSE a CANNOT SEE.

The user: "And what would dxFeed said about COIN?" Pulled the whole chain, both
wings, 10-15..10-28, anchor 2026-10-29, gap -10.7%.

**CHAIN LEVEL: NOTHING, AND SYMMETRICALLY NOTHING.**

    calls  volume 26,013   at bid 14,013   at ask 11,951   ask share 46%
    puts   volume 26,005   at bid 13,882   at ask 12,048   ask share 46%

Both wings net SOLD, within one point of each other, before a 10.7% drop.
Exactly what [[aggregation-across-contracts-is-the-killer]] predicts.

**THE FIRING CONTRACT, .COIN261113C167.5, IS A REAL ESCALATION:**

    session      vol   bid   ask  ask%    OI
    2026-10-23    49    32    17   35%     6
    2026-10-26    53    26    27   51%    31
    2026-10-27    69     1    68   99%    68
    2026-10-28    32     4    28   88%   123
    2026-10-29    21     2    19   90%   131

Three consecutive sessions of near-total ask-side buying, OI 6 -> 131. The
escalating-trace shape, well formed, before a 10.7% FALL. The buyers lost:
8.05 -> 1.27 by 10-30. **So this is a genuine cross-fire, not a data artefact.**

**AND THE SAME STRIKE ONE EXPIRY OUT WAS BEING SOLD ON THE SAME DAYS:**

    .COIN261120C167.5   2026-10-27   vol 38   bid 30   ask  8   OI  97
                        2026-10-28   vol 29   bid 20   ask  9   OI 114

Bought in 261113, SOLD in 261120, same strike, same sessions, **OI rising in
BOTH** - so both legs are OPENING, not one closing the other. That is a
calendar structure or a roll, not an outright directional bet.

**THE DEFECT THIS EXPOSES IN CLAUSE a.** The multi-leg filter reads the OPRA
condition code, which describes the EXECUTION. A calendar whose legs are sent
as SEPARATE orders has two single-leg executions and no multi-leg code on
either. **So clause a cannot see a spread assembled from separate orders**, and
the detector will admit an outright-looking call buy that is one half of a
package. Consistent with [[precrash-flow-is-spreads]] - 87% of large pre-crash
put buys carry a short leg - now appearing on the CALL side.

**REGISTERED NOW so it cannot be fitted later: a CROSS-EXPIRY PAIR TEST.**
Before firing on a contract, check the SAME STRIKE in the adjacent expiries on
the SAME sessions. If another expiry at that strike shows opposing signed flow
with OI rising, treat the order as a probable spread leg and abstain. Declared
untested; it has n=1 behind it and must be scored forward, not on COIN.

### Amendment 29s - 2026-11-15 - THE SIGNED SPLIT IS COLLECTED AND SCORED.
### IT DOES NOT RESCUE THE RULE. And one retraction within the hour.

Collector patched (tns_oi.py forward, oi_refetch.py backward), October re-pulled,
4,202 contracts, 97,249 rows re-served. File: DX_optcandle_perday_oct26.signed.csv
(the raw refetch duplicated `fetched_utc` - a latent bug my patch exposed - and
the .signed.csv is the deduped repair).

**SPLIT COVERAGE HAS TWO CLIFFS, both measured:**

    by contract-day volume   1: 0%   2-5: 29%   6-20: 57%   21-100: 76%   501+: 88%
    by date                  all of August: 0%   recent sessions: 53-64%

Low volume and age both kill it. BUT on OUR population - the 85 qualifying
contract-days - coverage is 88% of days and 91% of cases, and the residual bias
runs the SAFE way: UP10 86%, UP_SOME 83%, FLAT 93%, DN_SOME 100%, DOWN10 100%.
Unlike the quote file, this one does not flatter the winners.

**THE RE-SCORE, clause c replaced by the stated split (pre-registered floors):**

    clause c'                    fires  UP10  prec   lift  DOWN10      p
    ask>bid AND share >= 50%        12     3   25%  2.00x       2  0.1737
    ask>bid AND share >= 70%         9     3   33%  2.67x       2  0.0846

    CEILING TEST, 2-cell declared grid, 2,000 shuffles:
      observed 33%; shuffled median 11%, p90 25%, **p95 33%**, max 56%
      P(>= observed) = 0.0930   -> IT DOES NOT CLEAR ITS OWN NOISE FLOOR

**TWO DOWN10 CROSS-FIRES at both floors: COIN -10.7% and FORM -11.9%.**
FTNT is blocked substantively (both attributable days net SOLD) and FFIV
abstains (no split on a 2-contract day).

**AND THREE WINNERS DROP OUT: FTAI +17.1, INSM +14.8, EFX +11.3.** FTAI's
qualifying days read net SOLD (10-22: 27 bid / 6 ask; 10-23: 37 bid / 3 ask),
INSM's reads SOLD (9 bid / 7 ask), EFX's has no split at all.

### RETRACTION WITHIN THE HOUR: the "48% agreement" figure is INVALID

I computed clause c's agreement with the split at order level and got 10 BOUGHT
/ 11 SOLD = 48% on LONG orders, and nearly concluded clause c was broken. **That
comparison is invalid**: it pits a PER-ORDER reading against a WHOLE-DAY
aggregate on days carrying several of our orders plus other participants'. It is
[[aggregation-across-contracts-is-the-killer]] in a new costume.

The fair test - contract-days with EXACTLY ONE qualifying order, so the day IS
that order - gives **n = 5**:

    STT  2026-10-08   5 of     6 = 83%   LONG  / BOUGHT   agree
    FTAI 2026-10-21   2 of     7 = 29%   SHORT / SOLD     agree
    GEV  2026-10-22   3 of    15 = 20%   SHORT / SOLD     agree
    VRT  2026-10-23   4 of    32 = 12%   LONG  / BOUGHT   agree
    VRSN 2026-10-16   3 of 1,773 =  0%   SHORT / BOUGHT   disagree (0% share)

Four of five agree and the miss is a 3-lot order in a 1,773-contract day. **So
the 48% is withdrawn and clause c is NOT shown to be broken.**

**ONE HARD CONTRADICTION DOES SURVIVE.** FTAI 2026-10-22 K170: our qualifying
orders total 26 of 33 lots and ask volume is 6. At most 6 of our 26 lots were
ask-side, and clause c called the 21-lot one LONG. That reading looks wrong. One
instance; n=5 cannot give a rate.

**WHERE THE RULE STANDS AFTER TODAY:**

    version                      fires UP10   lift DOWN10      p  clears ceiling
    clause c, naive denominator     14    6  3.43x      1  0.0024  yes (0.0060)
    clause c, coverage-conditioned  14    6  1.84x      1  0.0253  -
    no clause c                     34    7  1.65x      5  0.0900  no
    signed split, share >= 70%       9    3  2.67x      2  0.0846  NO (p95 = obs)

**THE SIGNED SPLIT DID NOT RESCUE IT. What it bought is honesty**: direction is
now MEASURABLE on 88% of our contract-days instead of 19% (48 of 257 orders),
and every version that measures direction honestly sits between 1.65x and 2.67x
with p between 0.02 and 0.17. The 3.43x was the coverage bias.

**STILL OPEN, and the user's standing point:** a spread sent as separate orders
is invisible to clause a, and we should be able to see one from the tape -
same name, same session, opposing signed flow, corresponding sizes. The COIN
calendar story was REFUTED on exactly that test (legs 2.27x and 1.40x apart, so
no correspondence), which is the test working. It needs an activity-matched null
before it can be a clause.

### Amendment 29t - 2026-11-15 - IS 1.7x PROFITABLE? NO. BREAKEVEN IS ~1.8x.
### And a self-correction caught by a sanity check.

The user: "If we had 1.7 would that be still profitable?"

**FIRST ANSWER, WRONG:** breakeven 1.17x, +12.4% per trade at 1.7x, +21.7% a
month. **The month figure compounds to 956% a year, which is not credible, and
the implausibility was the signal that an input was too generous.**

**THE BAD INPUT: the FLAT band.** It is 52% of all cases so it sets the answer,
and it was measured on three trades:

    ALGN  stock  +0.0%   8.03 -> 3.29    -59%   plausible, 22 days of theta
    DOV   stock  -2.2%   8.45 -> 5.98    -29%   plausible
    GEV   stock  -1.9%  31.27 -> 34.40   +10%   NOT CREDIBLE

A 0.26-0.47 delta call held through its own earnings print cannot gain 10% on a
-1.9% stock move - IV collapses after the announcement. GEV's entry mark of
31.27 is a thin close (the whole contract-day was small) and is too low.
Excluding it: FLAT mean -26% -> **-44%**.

**CORRECTED, with GEV out of FLAT and PNR out of UP10 (the clause-e wake fix):**

    UP10 +131%   UP_SOME +49%   FLAT -44%   DN_SOME -69%   DOWN10 -88%
    base rates   12.5%          14.1%       51.6%          9.4%        12.5%

    BREAKEVEN LIFT      1.80x
    E[return] at 1.7x   -2.2%     -> 1.7x LOSES
    E[return] at 2.0x   +4.6%
    E[return] at 2.67x  +20%ish

**SO THE MEASURED RANGE STRADDLES BREAKEVEN.** The honest constructions give
1.65x (no clause c), 1.84x (coverage-conditioned), 2.00x and 2.67x (signed
split). Breakeven is 1.80x. The rule is neither comfortably profitable nor
comfortably dead, and which side it lands on depends on band means resting on
two to six trades.

**SUPERSEDED BY AMENDMENT 33 - the paragraph below compares UNCONDITIONAL rates
and is the right calculation for an unfiltered pool, but the WRONG one once the
clause set is applied. Conditional on firing, flats are already suppressed 10.6x
and the DOWN cases carry 78% of the loss.**

**THE STRUCTURAL POINT, which is the durable part.** 52% of earnings cases do
nothing, and a near-the-money call held through the print loses ~44% when
nothing happens. **The flats are the adversary, not the crashes** - DOWN10 is
12.5% of cases at -88% while FLAT is 51.6% at -44%, so the flats cost
0.516 x 44 = 22.7 points against the crashes' 0.125 x 88 = 11.0. You need
better than one winner in five just to pay for the flats.

**WHAT THIS CHANGES IN PRIORITY.** Raising precision is one route; the other,
unexplored, is reducing the FLAT cost - an earlier exit, a structure with less
vega, or not holding through the print at all. A clause that cut the flat loss
from -44% to -25% moves breakeven from 1.80x to about 1.45x, which is a bigger
move than anything the signing work achieved today.

**METHOD NOTE for [[feedback-doubt-your-own-numbers]]:** the error was caught by
checking whether a monthly figure was credible, not by checking the inputs. The
rule "sanity-check for impossible values BEFORE reporting" worked, one step
late. A +22%/month output should have been challenged before it was printed.

### Amendment 29u - 2026-11-15 - SPOORNESS, EXPLORED WITH THE NEW FIELD.
### TWO NULLS AND ONE DEFECT THAT MATTERS MORE THAN BOTH.

The user: "'fix the flats' may or may not be possible. Let's further explore the
spoorness." Three tests, all enabled by today's bid_volume/ask_volume.

**FIRST, THE HORIZON. The signed split reaches back to 2026-09-17 - about two
months, not years.** By month: August 0%, September 27%, October 56%, November
57%. **So there is no historical sample to mine; it covers the season we already
have.** Anything larger must be COLLECTED FORWARD daily. The patched tns_oi.py
does that but only for names in the TnS tape - widening that universe is now a
time-critical decision, because every uncollected day is lost permanently, the
same logic as the 4-day trade tape.

**TEST 1 - IS THE *SIDE* OF THE RAMP INFORMATIVE? NULL.**

The standing null is that a volume ramp is already priced because everyone sees
volume ([[ramp-is-already-priced]]). Nobody sees which side it is on. Three
pre-declared features on 116 cases, selection label-blind, 2,000 permutations:

    ask share, final 2 sessions        AUC 0.525   perm p95 0.636   p = 0.39
    ask share RISE vs the prior 5      AUC 0.521   perm p95 0.629   p = 0.39
    ask-volume ramp (signed)           AUC 0.457   perm p95 0.634   p = 0.71

Coverage was clean - UP10 is 12.9% of the measurable set against 11.7% of the
full set, so no selection on the outcome. **The top of the list says why it
fails: LKQ 98% ask share -> -22.5%, FTRE +93 points of rise -> -10.6%,
FSLR 100% -> -1.3%, INCY 96% -> -0.1%.** Aggressive escalating call buying
before earnings is COMMON and uninformative.

**TEST 2 - DID THE BUYING BECOME A POSITION, OR CLOSE A SHORT? NULL, AFTER AN
ARTEFACT WAS REMOVED.** Feature: conversion = dOI / ask_volume on the
contract-day. Near +1 means ask-side buying created position; near 0 means it
retired someone's short. This cross had never been measurable - direction alone
cannot separate an informed buyer from a writer buying back, and OI alone cannot
say who opened.

    all 137 measurable cases   AUC 0.627   perm p95 0.624   p = 0.0440
      conversion >= 0.8  n=73  UP10 18%  mean gap +1.0%
      conversion <= 0.2  n=44  UP10  7%  mean gap -1.5%
    DORMANT strikes only, n=37  AUC 0.456   p = 0.5855     <- NULL

It looked like something. **It was not: 64% of the low-conversion group has dOI
EXACTLY 0**, and 19 of those 28 had 50+ contracts trade with no OI change at
all. Excluding dOI==0 so only genuine closing counts: AUC 0.612, perm p95 0.637,
**p = 0.094 - does not clear.** And it was already null on the dormant
population the rule actually uses.

**TEST 3 - RETRACTED SAME DAY, SEE AMENDMENT 29v. I claimed a new OI defect
and there is none. The paragraphs below are kept only so the error is legible.**

**TEST 3, WHICH WAS NOT A TEST BUT IS THE REAL FINDING: A NEW OI DEFECT.**
This is NOT [[oi-zeros-are-missing]], where the field is absent. Here it is
PRESENT and UNCHANGED despite real volume:

    day volume    cells   dOI == 0   share
    1-5           32972      10921     33%
    6-20          21878       5824     27%
    21-100        18978       2555     13%
    101-500        8295        555      7%
    501+           2545        107      4%

**324 cells had 200+ contracts trade with open interest unchanged to the
contract.** The worst are not marginal:

    NOW  2026-11-12  P K155   vol 34,199   OI stayed  4,166
    NOW  2026-11-12  P K140   vol 20,636   OI stayed  2,704
    DASH 2026-10-14  C K170   vol 16,704   OI stayed 16,741
    CNC  2026-10-30  P K57.5  vol 16,005   OI stayed    175

**WHY THIS OUTRANKS BOTH NULLS. Clause d fires when dOI >= the order's own
lots. A stale dOI==0 makes clause d REJECT A REAL OPENING TRADE.** That is a
RECALL cost, it is silent, and it is invisible in every precision figure we
have ever computed - including all of today's. At 33% of thin cells and 27% of
6-20 volume cells, and dormant strikes being thin BY CONSTRUCTION, this is
plausibly the largest single source of missed fires in the specification.

**WHAT TO DO, in order.** (1) Quantify it on the risk set: how many qualifying
orders are rejected by clause d with a dOI==0 reading on a day that traded more
than the order's own lots? Those are probable false rejections. (2) If the count
is material, clause d needs an ABSTAIN state for stale cells rather than a
reject - the same treatment [[oi-zeros-are-missing]] forced for absent ones.
(3) Only then return to feature search.

### Amendment 29v - 2026-11-15 - RETRACTION of 29u's "OI defect". THE REAL
### LIMIT IS STRUCTURAL: clause d cannot see a dealer-facilitated opening.

The user: "dOI = 0 on a busy day, next to impossible." It looks that way and it
is not, and my model was wrong twice.

**ERROR 1: I counted CONTRACTS as independent decisions.** A 500-lot order is
ONE decision. Using the candle's `count` field - trades, not contracts - the
excess disappears:

    trades/day    cells   obs dOI=0   expected   ratio
    1-5           48148       15640     8197.0    1.9x
    6-20          22300        3616     3130.4    1.2x
    21-100        11921         675      747.1    0.9x
    101-500        2168          31       67.6    0.5x
    501+            131           0        1.9    0.0x

**At 100+ trades a day dOI==0 is RARER than chance.** Average 5.3 contracts per
trade, so the contract model overstated the step count about fivefold.

**ERROR 2, the bigger one: a trade is a PAIR of decisions, not a coin flip.**
Open interest rises only if BOTH sides open, falls only if both close, and is
UNCHANGED when one opens and the other closes. For a large block facilitated by
a dealer - customer opens, dealer closes inventory - **dOI == 0 is the normal
outcome.** The cells I called impossible are 5 to 9 blocks each:

    NOW  2026-11-12 P K155   34,199 contracts in 9 trades   (3,800 per trade)
    NOW  2026-11-12 P K140   20,636 contracts in 5 trades
    DASH 2026-10-14 C K170   16,704 contracts in 5 trades

**SO 29u's "NEW OI DEFECT" IS WITHDRAWN.** There is no staleness. [[oi-zeros-are-missing]]
stands as written (the field ABSENT), and nothing new joins it.

### WHAT SURVIVES, AND IT IS A STRUCTURAL LIMIT, NOT A BUG

**Clause d requires dOI >= the order's own lots. When the counterparty is
CLOSING, an opening trade produces dOI == 0 and clause d rejects it.** The
customer genuinely opened a new position; open interest cannot say so, because
it records the NET of two intentions and we only ever wanted one of them.

That is inherent to open interest, not a data problem, and it cannot be fixed by
collecting anything. It means clause d systematically misses positions opened
against a dealer - which is most large blocks, and arguably the most interesting
population, since an informed buyer large enough to need facilitation is exactly
who we are hunting.

**AND IT CUTS THE OTHER WAY TOO, which is the useful half: dOI == 0 on large
volume in FEW trades is a POSITIVE MARKER of dealer facilitation.** It says a
block traded and the other side was inventory rather than another customer.
Registered as an idea, untested, not a clause: the conjunction
`large volume + few trades + dOI == 0 + high ask share` identifies a
customer-opened block absorbed by a dealer. Relates to
[[dealer-hedge-is-the-false-positive]] and [[sweep-vs-spread]].

**METHOD, third time today.** Two defect claims and one feature claim, all
withdrawn within the hour on a better model or a cleaner comparison. The pattern
is the same each time: I compared a quantity to a null that was easier to beat
than the real one. [[feedback-ceiling-test-first]] exists for the search case;
the general rule is that a null must model the DATA-GENERATING PROCESS, not just
shuffle labels.

### Amendment 29w - 2026-11-15 - ITEM 1 ANSWERED: clause d's structural blind
### spot costs 3 ORDERS. Dormancy already protects us from it.

29v argued clause d must systematically miss positions opened against a dealer,
because dOI == 0 when one side opens and the other closes. Counted on the risk
set, among orders passing EVERY other clause:

    PASSED (fire)                                       14 cases
    PARTIAL           0 < dOI < lots                     3 orders /  3 cases / 0 UP10
    STALE/FACILITATED dOI==0 and day volume > our lots    3 orders /  3 cases / 1 UP10

**THE THREE ARE NOT BLOCKS. They are tiny orders on near-empty days:**

    CLH  2026-10-26 K330   4 lots of  6 day volume in 3 trades   FLAT +0.1%
    EFX  2026-10-15 K155   2 lots of  6 day volume in 4 trades   UP10 +11.3% (fires anyway)
    RGEN 2026-10-20 K180   2 lots of  3 day volume in 2 trades   FLAT -2.3%

**COUNTERFACTUAL - clause d ABSTAINS on dOI==0 cells rather than rejecting:**

    as frozen                        14 fires, 6 UP10 = 43%, lift 3.43x, p=0.0024
    abstaining on stale cells        16 fires, 6 UP10 = 38%, lift 3.00x, p=0.0056
    added: CLH +0.1%, RGEN -2.3%  - both non-winners

**So the change is a small LOSS and clause d stays exactly as written.**

**THE REASON, which is a clause interaction worth recording: DORMANCY ALREADY
PROTECTS US.** Prior OI <= 40 restricts the rule to contracts nobody holds, and
nobody routes a 3,800-lot dealer-facilitated block through a contract with 14
contracts outstanding. The population where dOI == 0 means "a customer opened
against inventory" is the LIQUID population dormancy excludes by construction.
The structural limit identified in 29v is real and unreachable from inside this
clause set.

**COROLLARY, and it is the cost of the protection:** if the rule is ever opened
up to liquid names - which is where 29p's signed split works best and where the
large informed blocks would have to trade - then clause d's blindness becomes
live, and it would need the abstain state that it does not need today.

### Amendment 29x - 2026-11-15 - CLAUSE e FIX APPLIED. The user: "your call".

The user asked whether item 2 was the 40-vs-100 question. It is not. **The
threshold stays 40** - 29a measured the decay as it rises (43%, 38%, 30%, 24%,
20%) and 40 is the peak. This is a different bug at the same threshold.

**THE CHANGE.** Dormancy now requires `open_interest <= 40` on the five prior
present sessions **AND on the signal day's own stamp**. An OI stamped on day d
reports the position AFTER day d-1 traded, so s[d] already carries the previous
session's build and is published before our order trades. Reading only the five
earlier stamps let PNR fire on a strike holding 1,220 contracts after a 1,214-lot
build three sessions earlier (29l).

**WHY APPLIED, in the order that persuaded me:**
  1. The clause did not test what it claims. It asserts "nobody holds this
     contract" while ignoring the most recent reading available.
  2. The fix uses strictly LESS future information - more conservative, not a
     loosening.
  3. **It costs the single best trade in the sample** - PNR +308%, 35% of all
     profit - which is strong evidence it is not being chosen for its result.
  4. Precision holds: 43% -> 45%.

**THE COST, accepted:** 14 fires -> 11, which slows learning on an already small
sample. Two of the three dropped are non-winners (GEV -1.9%, DOV -2.2%) and the
third is the wake case.

**IMPLEMENTED IN CODE:** `fire_orders.py`, the single source of truth, now
carries `and s[d] <= 40`. It returns 11 orders across 8 cases (was 16 orders).
Backup at fire_orders.py.bak-29x.

**ONE DISCREPANCY TO RECONCILE, recorded rather than left silent:**
`fire_orders.py` yields 8 cases - ALGN, EFX, FLEX, FTAI, INSM, STT, TTMI, VRT -
while the full re-score with the same fix gave 11, the extra three being HWM,
MTZ and PWR. Those three are PLAY80/earn5m cases, so the likely cause is that
`fire_orders.py` reads a narrower case list than the scoring scripts, not a
difference in the dormancy logic. **It must be checked before any forward
scoring runs through fire_orders.py**, because a narrower universe there would
silently shrink the forward sample.

**ECONOMICS NOW, with PNR gone** (29t): UP10 mean +131%, FLAT -44% once GEV's
bad mark is excluded, so breakeven is 1.80x and the measured range still
straddles it. Removing PNR is why the payoff numbers in 29i/29j are no longer
current - they include a trade this clause now rejects.

### Amendment 29y - 2026-11-15 - fire_orders.py WAS NOT THE RULE. THREE SPEC
### VIOLATIONS IN THE FILE DECLARED THE SINGLE SOURCE OF TRUTH.

Chasing 29x's 8-vs-11 discrepancy found that `fire_orders.py` - written on
2026-11-14 precisely so the firing orders would never be hand-typed again -
disagreed with the specification in three places. All three shrank the sample
silently.

**1. IT SCORED ONLY THE FITTING POOL.**

    POOL = {... and sealed[c] == "1" ...}

That is TEST156 alone. The scoring scripts use all 179 scheduled cases, and
AMENDMENT 29k settled that the fitted/unseen split carries almost no content.
This dropped HWM, MTZ and PWR, and would have shrunk every forward sample the
same way.

**2. A MISSING MARKET CAP WAS A FAILURE.**

    ... and MC.get(c[0]) is not None and MC[c[0]] < 100 * B

Section 3 forbids exactly this: *"A MISSING cap is UNKNOWN, not FAIL - requiring
a known cap silently excluded VRT ($80.7B, a +16.5% UP10) and ALGN."* Now an
unknown cap passes and only a KNOWN cap above the band fails.

**3. IT CARRIED HALF THE OI GATE AND NONE OF CLAUSE f.** It tested
`abs(doi) > v + 0.5` - the upper bound only - and never imported `thin_def`,
whose whole reason for existing is the header note: *"FOUR separate rules got
enforced in two places and changed in one."* The lower bound from AMENDMENT 23,
`dOI >= volume - 2 x OI_prior`, was absent. **And clause f - delta 0.25-0.65 -
was not in the file at all.** It now computes delta from the order's OWN price,
so nothing from later in the session leaks in.

**RESULT: the two implementations now agree exactly.**

    fire_orders.py       20 orders / 11 cases / 5 UP10 = 45%
    the scoring scripts  11 fires  / 5 UP10 = 45%

WM 2026-10-28 -4.4% was the last disagreement and it fails clause f.

**THE LESSON, which is the same one thin_def.py was created for and did not
prevent: a file calling itself the single source of truth is not one unless
every other script IMPORTS it.** `fire_orders.py` reimplemented the clauses by
hand instead of importing them, so it drifted the moment the spec moved - which
it did eight times today. The fix for real is for the scoring scripts to call
`firing_orders()` rather than each rebuilding the funnel, and that has NOT been
done: every script in this session carries its own copy of the clause ladder.

### Amendment 29z - 2026-11-15 - THE DOWN ARM: THE POOL IS SYMMETRIC, THE COST
### TABLE IS NOT, AND I MAY NOT DESIGN IT ON THIS SAMPLE.

The user: "remember, we are only looking at UP-arm now, there should be a DOWN
arm one which we haven't developed yet." Correct, and it revises two things.

**1. TTMI IS NOT A LOSS, IT IS A MIS-ASSIGNMENT.** A -27.5% move is a winner for
whichever arm claims it. Today it cost 88% of a slot because the UP arm fired.
In a two-armed system the question is which arm takes it, not whether we lose -
though the system still has to DECIDE, so a cross-fire still costs.

**2. THE POOL IS EXACTLY SYMMETRIC IN SIZE.** The 128-case risk set holds
16 UP10 and 16 DOWN10. The UP arm catches 5 of its 16 (31% recall) and
cross-fires on 1. **So 15 DOWN10 cases are untouched** - a pool the same size as
the one the UP arm works:

    NOW -26.9  LKQ -22.5  FFIV -20.6  FTNT -20.2  ILMN -18.6  RBLX -18.2
    OII -16.8  ENPH -15.9  TWLO -15.3  FORM -11.9  LRCX -11.8  ZWS -11.6
    CHRW -11.1  COIN -10.7  FTRE -10.6

**THE PRIZE, as arithmetic not forecast:** a DOWN arm matching the UP arm's
45%/31% would fire ~11 times and catch ~5, taking big-mover capture from
16% to 31% of the 32 available.

**BUT THE POOL BEING SYMMETRIC DOES NOT MAKE THE ARMS SYMMETRIC**, and the
record is emphatic: [[wing-asymmetry]] - puts are dominated by protective
BUYING while calls are dominated by covered SELLING, so the innocent baseline is
opposite on the two wings; AMENDMENT 20/21 - the mirrored veto failed on both
wings and "a mirror is probably the wrong shape"; [[detector-needs-long-calls]]
- the permissive version fired on 60% of DOWN10 and 0% of UP10.

### THE COST TABLE IS NOW WRONG, because it was computed on OPTIONS

Registered: "a dud costs ~55%, a cross-fire ~91%, so a direction error is 36
points of stake worse than firing on a dud." Measured on long calls. On a
DELTA-ONE expression (today's finding, replicating 2026-10-26):

    outcome of a fire            LONG CALL      STOCK
    right direction, big move   +130..194%    +11..17%
    right direction, small      -26..+163%         +5%
    flat (a dud)               -44 to -59%        ~0%
    CROSS-FIRE                 -69 to -88%  -4 to -27%

**A dud costs NOTHING on the stock and a cross-fire costs the move. So in
relative terms the gap WIDENS - cross-fire becomes the ONLY cost - and cross-fire
avoidance matters MORE for a delta-one pair, not less.** The pre-registered joint
3x3 table therefore becomes more important, not less, and it already exists.

### WHY I AM NOT PROPOSING DOWN CLAUSES TONIGHT

The pre-registration binds: *"it must be frozen without looking at which cases
the UP arm fires on. If a down clause gets chosen because it happens to avoid
our up cases, the joint result is in-sample and worthless."*

**I have had the UP arm's fire list in front of me all day.** Anything I designed
now would be selected against exactly what that clause forbids. The constraint
is real, not a formality, and it is the reason the arm has not been built rather
than an oversight.

**SO THE DOWN ARM NEEDS ONE OF TWO THINGS:** clauses frozen from first
principles with no scoring at all, or a pool where the UP arm's fires are not
visible - which on a forward sample they will not be, because neither arm has
fired yet. **The 18 Nov anchors are the first place a DOWN arm can legitimately
be built**, and both arms must then score on the same window, because a
cross-fire is only defined on a shared case.

### Amendment 30 - 2026-11-15 - THE TWO-ARM ARCHITECTURE, FROZEN. This
### SUPERSEDES AMENDMENT 21's two-threshold design.

The user: "DOWN-arm should have completely separate rules. We check which fire
UP, which fire DOWN. Eliminate when BOTH."

**THE ARCHITECTURE, as frozen:**

    1. The UP arm is clauses a-g as they now stand (Amendments 29c/29x/29y).
    2. The DOWN arm has ITS OWN clause set, reasoned from the bearish
       expressions, NOT a mirror. [[wing-asymmetry]]: puts are dominated by
       protective BUYING and calls by covered SELLING, so the innocent baseline
       is inverted and a mirrored clause inherits the wrong null.
    3. Every case is scored by BOTH arms independently, each at its OWN
       validated threshold.
    4. BOTH fire -> ABSTAIN. Reported as its own row, never folded into either
       arm's precision.

**THIS SUPERSEDES AMENDMENT 21**, which specified "one detector per direction,
TWO THRESHOLDS not two mechanisms" - the veto being the DOWN arm run loosely.
That design needs a loose threshold, which is a FITTED FREE PARAMETER chosen
after the fact. The user's version uses each arm's own validated threshold and
introduces no new parameter. Simpler and harder to fool.

**AND IT HAS AN ECONOMIC JUSTIFICATION THE OLD VETO NEVER HAD.** If both arms
fire we have detected that SOMETHING is coming but not WHICH WAY. That is
magnitude information, and magnitude is the one quantity the market prices
correctly - the project's founding premise. **So the BOTH cell contains no edge
by construction**, and abstaining there is correct rather than merely cautious.

**WHY THIS WORKS WHERE THE RETRACTED VETO DID NOT:**

    old veto   = raw activity on the opposite wing ("someone bought puts"),
                 which fires on ~40% of cases because hedging is ubiquitous.
                 Loosened it fired on 14 of ~35 and vetoed EVERY winner.
    this rule  = an INDEPENDENTLY VALIDATED detector, which fires on ~9%.

A veto triggering on 40% is noise; a detector triggering on 9% is a decision.

**THE COST IS UNKNOWN AND DEPENDS ENTIRELY ON ARM CORRELATION:**

    arms independent      P(both) = 0.7%  ->  ~0 UP fires lost
    correlated at 0.2     P(both) = 2.3%  ->  27% of UP fires abstain
    correlated at 0.4     P(both) = 3.9%  ->  45%
    correlated at 0.6     P(both) = 5.5%  ->  63%

They are probably correlated, because a chain with unusual activity tends to
show it on both wings. **So the abstention may cost a quarter to two-thirds of
UP fires**, which is material but measurable, and the 3x3 already reserves a row
for it.

**THE FAILURE MODE TO WATCH, registered now:** if the BOTH cell turns out to
hold the LARGEST movers - the cases where informed activity is heaviest on both
wings - then the rule discards the best cases. Testable the moment both arms
exist; must be checked before the abstention is accepted as a permanent rule.

**ORDERING, unchanged from 21 and still binding:** define DOWN-arm conditions,
measure their precision against the DOWN10 base rate, and only then combine.
The DOWN arm must be frozen WITHOUT the UP arm's fire list visible (29z), which
rules out this sample and makes the 18 Nov anchors the first legitimate window.

### Amendment 31 - 2026-11-15 - WHY SIZE CAN NEVER WORK. The user's mixture
### model, made quantitative, plus a max-statistic artefact.

The user: "informed bet slightly more, but they're rare, so the aggregate means
barely move even if the shift is real." That is the correct model and it has two
consequences, both measured.

**1. A SLIGHT SHIFT IS UNUSABLE WHATEVER THE RARITY.** Simulating the mixture -
a large uninformed population at size ~1 and a small informed one at size ~m,
lognormal with sigma=1.0 to match our premium spread:

    informed share      1.1x    1.3x    1.5x    2.0x    3.0x
    45%                0.526   0.575   0.615   0.687   0.781
    20%                0.528   0.573   0.613   0.687   0.780
    10%                0.527   0.574   0.610   0.686   0.782
     5%                0.528   0.573   0.608   0.688   0.778
     2%                0.523   0.571   0.609   0.689   0.784

**The AUC barely depends on how rare they are - it is set almost entirely by
HOW MUCH MORE they bet.** Rarity does not blur the signal, it only shrinks the
sample available to measure it on. And "slightly more" is the killer: the
observed shift is **1.14x on case premium**, which lands at AUC ~0.53. The
standard error of an AUC on 7 winners against 4 losers is 0.19, so it could not
be detected here even if real.

**2. AND A MAX-STATISTIC ARTEFACT MAKES IT WORSE.** "The largest order in the
case" is saturated. Measured against the pool of 47,217 single-leg call orders
(median $1,055, p95 $15,150):

    outcome class        cases   median percentile of the largest order
    UP10  (>= +10%)         20                                      99%
    FLAT  (-3%..+3%)        93                                      95%
    DOWN10 (<= -10%)        19                                     100%
    our 11 fires: winners mean 99th pctile, losers mean 99th pctile

Every case's maximum is in the tail, because that is what a maximum over a
heavy-tailed distribution does. **"This case contains a huge order" is true of
all of them and therefore discriminates nothing** - the same trap as
[[feedback-sweet-spot-is-guaranteed]], in the size dimension.

**CONCLUSION, and it closes the size question rather than deferring it.** Size
is dead as a discriminator here, and not because the effect is absent - because
the effect is SMALL and the measure is SATURATED. The recorded null that "the
top 12 fires by premium contained ZERO UP10" is now explained rather than merely
observed, and so is the negative rank correlation of -0.12 to -0.32 found today.

**WHAT FOLLOWS CONSTRUCTIVELY.** If the per-signal shift is ~1.1x, no single
observable will separate informed from wrong-footed. The enrichment has to come
from CONDITIONING, which is what the clause set already does - 12.5% to 45% -
and size cannot add to it. **Stop looking for a size signature.**

### A SEPARATE PRE-REGISTERED PREDICTION FROM THE SAME SESSION

Not supported by these 11 cases at a usable significance, but it follows from
the direction/magnitude split and is therefore worth stating before it can be
fitted: **a HIGHER-delta call should outperform, monotonically.** If the edge is
the SIDE and magnitude is priced, then less of the option's value should depend
on the size of the move. Weak supporting ordering: delta 0.44-0.46 lost 4 of 6,
delta 0.59-0.60 won 2 of 2, delta 1.00 (the stock) was positive on 8 of 11 with
a worst case of -27.5% rather than -88%. The top 4 by delta being all winners
happens 11% of the time by chance and the threshold was chosen after looking, so
this is a PREDICTION, not a result.

**IT CONTRADICTS CLAUSE f's CURRENT CEILING.** Clause f caps at 0.65 on the
argument that deeper is "a leveraged stock position rather than an option bet".
If the edge is direction, a leveraged stock position is exactly what we want.
The cap is NOT changed here - it is pre-registered as the thing to test forward.

### Amendment 32 - 2026-11-15 - THE BAYESIAN ACCOUNTING, AND A NEW TEST
### CRITERION: ORTHOGONALITY BEATS STRENGTH.

The user: "Or some other Bayesian observation." The mixture argument in
Amendment 31 generalises past size to ANY observable, and the generalisation
gives a precise search criterion in place of "find a better feature".

**WHAT THE CLAUSE SET IS ALREADY WORTH**

    base rate          12.5%   odds 0.143
    after the clauses  45.5%   odds 0.833
    => the whole clause set = a likelihood ratio of 5.83

**WHAT ANOTHER FEATURE WOULD HAVE TO ADD**

    target precision    50%    55%    60%    70%    80%
    extra LR needed    1.20   1.47   1.80   2.80   4.80

**WHAT A WEAK FEATURE DELIVERS.** An AUC of A gives roughly LR = A/(1-A) in its
best tail: 0.53 -> 1.13, 0.57 -> 1.33, 0.60 -> 1.50, 0.65 -> 1.86, 0.70 -> 2.33.

So 45% -> 60% needs LR 1.80, and a feature at AUC 0.57 supplies 1.33. **You
would need about TWO such features - and only if they MULTIPLY.**

**AND THAT IS THE BINDING CONDITION, NOT THE FEATURE STRENGTH.** Weak likelihood
ratios multiply only if INDEPENDENT, and this project's record says ours are not:

    SIX separate markers all proxied ACTIVITY        [[iv-is-the-benchmark]]
    EIGHT features collapsed into IMPLIED VOLATILITY  digest section 3
    105 GENERATED features reached AUC 0.703 against  [[feature-sweep-found-nothing]]
      0.661 hand-built - a sweep that large finding
      almost nothing IS evidence of ONE latent factor

**The option tape appears to carry one axis, not many weak ones.** Three
correlated LR-1.3 signals are worth about 1.3, not 2.2. That is why thirty
features have produced one result.

### THE NEW CRITERION, which replaces "find a better feature"

**FIND AN AXIS THAT IS NOT ACTIVITY.** And test a candidate by its CORRELATION
WITH THE EXISTING CLAUSE SET, not by its AUC:

    an AUC of 0.60 that is ORTHOGONAL beats an AUC of 0.70 that is COLLINEAR.

Candidates outside the option tape, therefore not automatically collinear:
  * signed EQUITY flow - collection bug fixed today, first rows Monday's close,
    and no history exists so it accrues only forward
  * AGREEMENT OR DISAGREEMENT WITH THE PUBLIC PICTURE - momentum, analyst
    revisions, peer moves, IV rank. The reasoning: a confident-but-wrong bull is
    usually ALIGNED with public signals, because that is where their view came
    from; an informed bull has no reason to be. Untested, cheap, and genuinely
    orthogonal by construction.
  * the stock's own pre-event behaviour relative to its peer group

**PROCEDURE, to be followed before any new feature is adopted:** measure its
correlation with the clause set's own score FIRST, and report that number beside
its AUC. A feature that cannot be shown to be orthogonal must be assumed
collinear, because the base rate of collinearity in this project is 14 of 14.

### Amendment 33 - 2026-11-15 - THE TARGET WAS WRONG. FLATS ARE ALREADY SOLVED;
### THE DOWN CASES CARRY 78% OF THE LOSS.

The user: "45.5 is only for Up10, and we are looking to reduce FLATS and DOWNS."
Correct, and doing the accounting on the right target reverses Amendment 29t's
conclusion.

**WHAT THE CLAUSE SET DOES, BAND BY BAND** (risk set 128, 11 fires):

    band        base    fired      LR      P&L    effect
    UP10       12.5%    45.5%    5.83    +131%    enriched 5.8x
    UP_SOME    14.1%    27.3%    2.29     +49%    enriched 2.3x
    FLAT       51.6%     9.1%    0.09     -44%    SUPPRESSED 10.6x
    DN_SOME     9.4%     9.1%    0.97     -69%    barely moved
    DOWN10     12.5%     9.1%    0.70     -88%    suppressed 1.4x

    grouped:  UP-any  26.6% -> 72.7%  LR 7.37
              FLAT    51.6% ->  9.1%  LR 0.09
              DOWN    21.9% -> 18.2%  LR 0.79   <- essentially nothing

**THE CLAUSE SET'S REAL ACHIEVEMENT IS CRUSHING THE FLATS, AND IT HAD NEVER
BEEN MEASURED.** Every precision figure in this file is P(UP10 | fired), which
hides the fact that the single most valuable thing the clauses do is take flats
from 51.6% of the pool to 9.1% of the fires.

**WHERE THE LOSS ACTUALLY SITS, per fire:**

    UP10      45.5% x +131%  =  +59.5 pt
    UP_SOME   27.3% x  +49%  =  +13.4 pt
    FLAT       9.1% x  -44%  =   -4.0 pt
    DN_SOME    9.1% x  -69%  =   -6.3 pt
    DOWN10     9.1% x  -88%  =   -8.0 pt
    TOTAL                       +54.6 pt expected per trade

**The DOWN cases contribute -14.3 pt, which is 78% of all the loss. Flats
contribute -4.0 pt.** So Amendment 29t's "the flats are the adversary" is right
for the unfiltered POOL (51.6% x -44% = -22.7 against 22% x -80% = -17.6) and
WRONG for the FIRES, because the filter has already dealt with them.

**THE CONSEQUENCE, and it reorders the work:**

    remove the 2 down fires from 11  ->  +84.2 pt per trade, from +54.6 pt

That is a bigger improvement than anything else measured today - larger than the
flat-exit fix (which was worth ~0.35x of breakeven), larger than the signed
split (negative), larger than any feature tested. **The two-arm abstention is
therefore not a refinement, it is the main remaining lever**, and Amendment 30's
design is the thing to build.

**AND IT HAS ALREADY SHOWN ONE INSTANCE.** STT 2026-10-14 was a DN_SOME fire
costing -69%, it is the one case both arms claim, and the DOWN arm's single fire
removed it. n=1, but it is the expensive error class and the mechanism is the
registered one.

**WHAT THIS DOES NOT CHANGE.** The DOWN arm is still null as an ENTRY signal
(1 fire, 0 DOWN10, FROZEN_down_arm.md), and the put wing is still geometrically
degenerate. Its value is as the abstention trigger, which is a much lower bar:
it need not predict down moves, only recognise the cases where the UP arm should
not trade.

### Amendment 33a - 2026-11-15 - HINDSIGHT IN 33. The user: "hey, hey.
### Hindsight again?" Three claims withdrawn, one kept.

**WITHDRAWN 1: "the DOWN arm should be optimised for recall on the UP arm's
losers."** A direct violation of the DOWN arm's pre-registration, which I quoted
myself an hour earlier: *"it must be frozen without looking at which cases the UP
arm fires on."* Optimising against a known loser list is worse than choosing
clauses that avoid our up cases - it is fitting to the labels. **The DOWN arm's
objective remains P(DOWN10 | fired) against the DOWN10 base rate, as section 3
of FROZEN_down_arm.md declares.**

**WITHDRAWN 2: "removing the 2 down fires takes +54.6 to +84.2 pt per trade."**
That removes cases I know lost. It measures the PRIZE IF they could be
identified; it is not achievable and must not be quoted as a result. The honest
statement is: *down cross-fires cost 14.3 of the 18.3 points of loss, so a
detector that could remove them would be worth up to 30 points per trade - and
no such detector exists.*

**WITHDRAWN 3: "STT already counts for something."** One overlap, found after
the labels were visible, in a sample where I had been staring at the loser list
all day. It is an anecdote, not a first instance.

**WHAT SURVIVES, and why it is not hindsight:**

The band-by-band likelihood ratios are a DESCRIPTION of what the frozen clause
set does, not a selection among alternatives:

    FLAT     51.6% -> 9.1%   LR 0.09   suppressed 10.6x
    DOWN     21.9% -> 18.2%  LR 0.79   essentially nothing

Nothing was chosen on the strength of those numbers; they report a rule that was
already fixed. The decomposition that follows - flats cost -4.0 pt of the loss
and downs -14.3 pt - is likewise a measurement, and its DIRECTION rests on
structure rather than on our labels: downs are ~22% of any earnings pool and
cost ~-80% on a long call, flats are ~52% and cost ~-44%, so ANY filter that
suppresses flats and not downs will end up dominated by downs. **That reasoning
needs no labels. The MAGNITUDES are in-sample and the direction is structural.**

**SO THE LEGITIMATE CONCLUSION IS WEAKER AND STILL USEFUL:** the down cases are
where the remaining cost is, which is a valid PRIOR for where to look. It is not
a licence to tune on the labels, and it does not promote the two-arm abstention
from "registered design" to "main lever" - that promotion was built on the
withdrawn +84.2 figure.

**METHOD NOTE, the fourth of the day.** The pattern is identical each time: I
computed something correct, then stated a consequence that used the labels. The
measurement was clean; the sentence after it was not. [[feedback-post-event-is-label-only]]
says hindsight builds training labels - it does not choose clauses, objectives
or priorities. Today it crept into the OBJECTIVE, which is the most damaging
place for it to go, because an objective chosen from labels contaminates every
test that follows it rather than just one number.

### Amendment 34 - 2026-11-15 - THE SIZE HYPOTHESIS, GIVEN A FULL-HINDSIGHT
### SCREEN AS THE USER ASKED. IT DOES NOT SURVIVE. NOTHING TO IMPLEMENT.

The user: "I asked if my hypothesis survives with a hindsight. If it does, apply
with no hindsight." The correct procedure - hindsight as a FEASIBILITY SCREEN,
not a fitting tool. If an idea cannot be seen with the labels in hand there is
nothing to build; if it can, it is frozen and scored forward.

Hypothesis: *"IF a winner, he bet slightly more - but there are fewer of them."*

**THE SCREEN.** 153 scheduled cases with >=5 single-leg call orders, ten size
measures, each against its own permuted ceiling, 1,500 shuffles.

    size measure          UP10      UP-any    BIG MOVE either way
    max premium          0.577      0.532     0.663  p=0.001  <<<
    p95 premium          0.573      0.536     0.628  p=0.010  <<<
    mean premium         0.594      0.552     0.643  p=0.003  <<<
    total premium        0.549      0.506     0.650  p=0.002  <<<
    median premium       0.531      0.503     0.601  p=0.030  <<<
    max lots             0.533      0.493     0.601  p=0.025  <<<
    n orders             0.505      0.481     0.608  p=0.021  <<<
    max/median ratio     0.571      0.546     0.629  p=0.008  <<<
    median lots          0.510      0.493     0.470
    share in top order   0.549      0.570     0.453

**DIRECTION: NOTHING CLEARS.** Best is mean premium for UP10 at AUC 0.594,
p=0.087, against a permuted p95 of 0.619.

**MAGNITUDE: SEVEN OF TEN CLEAR**, several at p<=0.003. So size knows a move is
coming and does not know which way - the project's founding premise reproduced
from the user's own hypothesis rather than asserted.

**AND THE MAGNITUDE HALF IS THE NINTH IV PROXY.** Applying Amendment 32's
criterion - test against the existing axis, not against chance:

    max premium, unconditional          AUC 0.645
    case IV alone                       AUC 0.774   <- far better
    rank correlation size vs IV              +0.306
    size WITHIN IV terciles       0.656 / 0.487 / 0.605, weighted 0.583
                                  (none individually significant)

**Size collapses within IV, and IV alone beats it by 0.13 of AUC.** That is the
ninth feature to collapse into implied volatility and brings the base rate of
collinearity in this project to 15 of 15 - which is exactly what Amendment 32
predicted two hours earlier, and the first time that prediction has been tested.

**CONCLUSION: the hypothesis does not survive the screen for the quantity we
need, so there is nothing to implement without hindsight.** It survives only on
the priced axis, and there as a worse proxy for something directly measurable.

**ONE ERROR IN MY OWN OUTPUT, recorded.** The script printed "0.583 against
0.466 unconditional"; the 0.466 is wrong - the rows had been re-sorted by IV
while the label vector kept its original order. The correct unconditional figure
is 0.645. The within-tercile numbers are computed on matched pairs and are
unaffected, so the conclusion stands, but the comparison line was nonsense and a
reader would have been misled about the size of the collapse.

### Amendment 35 - 2026-11-15 - THE CLAUSE SET IS NOT AN IV PROXY. First thing
### all day to pass Amendment 32's own criterion.

The user, on Amendment 33's "flats 51.6% -> 9.1%, downs 21.9% -> 18.2%":
"then what was that?" - i.e. if size is the ninth IV proxy, is the flat
suppression one too? I had applied the orthogonality criterion to a FEATURE and
never to the RULE.

**THE SUSPICION WAS WELL FOUNDED.** The fires ARE high-IV cases - median 63%
against 41% for non-fires, the 80th percentile of the risk set. And flats do
concentrate at low IV:

    IV tercile   n    FLAT    UP10   median IV
    low         42     71%      5%         30%
    mid         42     60%     10%         41%
    high        44     25%     23%         65%

**BUT THE BENCHMARK SETTLES IT. Pick the 11 highest-IV cases instead of the 11
the clauses pick:**

                           cases   UP10        FLAT       DOWN-any
    clause set                11   5 (45%)     1 ( 9%)    2 (18%)
    just the top 11 by IV     11   1 ( 9%)     2 (18%)    5 (45%)
    overlap between them       2 of 11

**PURE IV SELECTION IS A CRASH SELECTOR** - 45% down-any against 9% up, which
reproduces [[iv-gate-was-the-wrong-filter]] and [[call-blocks-before-crashes]]
from a different direction. The clause set picks almost entirely different cases
(2 of 11 shared) and inverts the sign.

**AND THE FLAT SUPPRESSION SURVIVES WITHIN EVERY TERCILE:**

    tercile    cases   fires   FLAT | fired   FLAT | not fired
    low IV        42       1             0%               73%
    mid IV        42       3             0%               64%
    high IV       44       7            14%               27%

Thin per cell - one fire in the low tercile, three in the mid - but consistent
in direction in all three, and the gap is large wherever there is any n.

**SO THE ANSWER TO THE USER'S QUESTION: the flat suppression is REAL and is NOT
IV.** The clause set does two things at once - it selects higher-IV cases, which
is free and partly explains the raw flat numbers, AND it does something IV
cannot, which is to pick UP cases out of a population where IV alone picks
DOWN ones.

**WHY THIS MATTERS MORE THAN ANY OTHER RESULT TODAY.** Amendment 32 set the
criterion: a feature must be tested against the EXISTING AXIS, not against
chance, and the base rate of collinearity in this project is now 15 of 15 for
features. **The clause set is the first thing to clear it.** Fifteen features
collapsed into IV; the rule does not. That is the strongest available argument
that the rule is measuring something real rather than re-cutting activity -
stronger than its precision figure, which is in-sample.

**LIMITS, stated.** All in-sample. 11 fires, terciles of 1/3/7. The comparison
is legitimate in a way the precision figure is not - the clause set was frozen
before this benchmark was conceived, and nothing was selected on it - but the
MAGNITUDES carry the same one-month caveat as everything else.

### Amendment 35a - 2026-11-15 - CORRECTION TO 35. The flat suppression IS
### mostly IV. What survives is the DIRECTION, not the flat number.

The user: "So, basically you are saying that the lowest IV segment of the
already high IV fires reduces FLATS, right?" Not quite - and checking it
corrects Amendment 35's mechanism.

**35 OVERSTATED THE WITHIN-TERCILE EVIDENCE.** It said the flat suppression
"survives within every tercile". Two of those terciles hold ONE and THREE fires:

    tercile   cases  fires  FLAT|fired  FLAT|not   suppression
    low IV       42      1          0%       73%   n=1, meaningless
    mid IV       42      3          0%       64%   n=3
    high IV      44      7         14%       27%   2.2x in odds

**Pooled it is 10.6x; within IV, in the only cell with usable n, it is 2.2x.**

    IV selection alone     flats 51.6% -> ~25%   (the high tercile's own rate)
    the clauses then       flats  25%  ->  14%
    pooled reads as        flats 51.6% ->   9.1%  - which FLATTERS the clauses

**AND THE USER'S SPECIFIC READING IS WRONG IN THE OTHER DIRECTION.** Within the
11 fires, IV does not order the outcomes at all:

    STT   IV 30%  DN_SOME  -4.1%   <- the LOWEST-IV fire is a loser
    HWM   46%  UP_SOME | EFX 46% UP10 | PWR 50% UP_SOME
    ALGN  51%  FLAT            <- the only flat, mid-pack
    INSM  63%  UP10 | VRT 69% UP10 | FTAI 70% UP10 | MTZ 71% UP_SOME
    FLEX  80%  UP10
    TTMI  87%  DOWN10 -27.5%   <- the other loser, at the TOP

    lowest-IV 5 fires:  1 UP10, 1 FLAT, 1 down, mean gap +3.4%
    highest-IV 5 fires: 3 UP10, 0 FLAT, 1 down, mean gap +4.5%

If anything the HIGH-IV fires did better, and the two losers sit at opposite
extremes. There is no IV ordering to read inside 11 cases.

### WHAT SURVIVES, AND IT IS THE PART THAT MATTERS

**IV selection explains most of the FLAT suppression. It explains NONE of the
direction.** The benchmark in 35 is untouched:

    the 11 highest-IV cases   1 UP10 ( 9%), 2 FLAT, 5 DOWN-any (45%)
    the 11 the clauses pick   5 UP10 (45%), 1 FLAT, 2 DOWN-any (18%)
    overlap 2 of 11

So the correct decomposition of the rule is:

    MAGNITUDE selection, largely equivalent to an IV screen - free, observable,
      and already priced, which is why it earns nothing on its own
    + a DIRECTION signal that IV does not have, and that points the OPPOSITE way
      to IV's own tilt (IV alone selects crashes)

**That is exactly the shape the project's founding premise predicts** - magnitude
priced, direction not - and it is a better description of the rule than "it
suppresses flats 10.6x", which credits the clauses with the free half.

**35's CONCLUSION STANDS, ITS MECHANISM DOES NOT.** The clause set is not an IV
proxy, because no IV screen reproduces its direction. But I attributed that to
the flat suppression, and the flat suppression is mostly IV.

### Amendment 36 - 2026-11-15 - THE INVENTORY WAS A MENU. The user: "That table
### looks like a hindsight again, no?" Yes. Withdrawn.

I produced a seven-row table of direction statistics with p-values from 0.0046
to 0.11 and called it "the whole inventory". **Presenting seven p-values from one
sample is worse than presenting none: it is a menu, and the reader - or the
author - picks from it.** Almost every row carries a choice made TODAY, after
the labels were in view:

    row                                    the post-hoc choice in it
    |move| >= 5% and >= 3%                 I tested FOUR thresholds, reported all
    OOS "UP-any" 7 of 9                    switched target after UP10 gave 1 of 4
    OOS "DOWN-any" 0 of 9                  same target switch
    stock excess 9 of 10                   switched INSTRUMENT after the option
                                           version read weakly
    UP10 5 of 11, p=0.0048                 in-sample; the clause ORDER and
                                           SELECTION were explored on these cases

Only the IV-benchmark row has a comparator not chosen to flatter the rule, and
that is defensible only because fifteen prior features had already collapsed
into IV, making it the obvious comparator before today.

### WHAT THE SPEC ALREADY SAID, AND IT SETTLES THIS

Section 4, written before any forward data existed:

    PRIMARY   P(UP10 | fired) ON THE FORWARD CORPUS, against that corpus's own
              UP10 base rate, as a DIFFERENCE IN POINTS, 95% bootstrap
              CLUSTERED ON ANCHOR DATE, MIN_ARM = 8 fires.

**There is no forward corpus. The pre-registered test has NOT BEEN RUN** - not
passed, not failed. Unrun.

And section 6 is titled "IN-SAMPLE REFERENCE - recorded, never a pass". **So the
specification classified everything measured today as not-evidence before it was
measured.** I spent the day generating numbers the spec had already ruled
inadmissible, and then assembled them into a table as though the quantity of
them compensated for the character of them.

### THE ONE-LINE STATE OF THE PROJECT ON DIRECTION

**Unrun.** The clause set is frozen, its development-sample behaviour is
described, and the test that decides it requires anchor dates that have not
happened. The 18 Nov anchors are the first three.

### THE STANDING RULE THIS SHOULD HAVE TRIGGERED

Before reporting any statistic, state whether it was specified before the data
was examined. If it was not, it is a DESCRIPTION of the development sample and
must be labelled as one - never a p-value in a list. A list of post-hoc
p-values is the most persuasive and least informative object this project can
produce, and today it produced one.

### Amendment 37 - 2026-11-15 - LEAKAGE AUDIT. The detector is clean. One
### comparator was not. The user: "was it not directly used an outcome?"

The question separates three things that had been conflated all day.

**1. LEAKAGE INTO THE DETECTOR: NONE.** Verified in code. `fire_orders.py`
line 105 enforces `ds[i+1] >= r["anchor"] -> skip`, so clause d's dOI window
is strictly pre-anchor. Every other clause reads the order itself, the NBBO at
the trade, the five prior open-interest stamps plus the signal day's own, and
`spot_at_trade`. **Nothing dated on or after the anchor reaches the rule.**
Consequence: the frozen rule can be run forward unmodified - there is no
look-ahead to strip out first.

**2. ONE REAL LEAK, IN AN ANALYSIS RATHER THAN THE RULE.** The "case IV" used
for Amendment 35's terciles and the IV benchmark was

    median of imp_volatility over ALL candle rows for the underlying

with NO DATE FILTER. Measured: of 37,787 call rows with an IV and a known
anchor, **14,874 (39%) are dated ON OR AFTER the anchor.** Mean distortion 1.3
points, but HCSG shifts 20 points (62% -> 42%) and BIIB 12.

**CORRECTED, STRICTLY PRE-ANCHOR - and the benchmark is UNCHANGED:**

    leaked IV       top-11 by IV: 1 UP10, 5 DOWN-any | clause set 5, 2 | overlap 2
    pre-anchor IV   top-11 by IV: 1 UP10, 5 DOWN-any | clause set 5, 2 | overlap 2

The IV ordering at the top is robust to the distortion, so the leak was real and
inconsequential there. 35a's tercile medians shift slightly; the n=1 and n=3
cells that caused that claim to be withdrawn are unaffected either way.

**3. OUTCOMES USED TO EVALUATE, AND TO CHOOSE WHAT TO EVALUATE: PERVASIVE.**
That is what Amendment 36 withdrew and it is unchanged by this audit.

**THE RULE TO CARRY FORWARD.** Any quantity built from the candle file, the
order file or the quote file must be constructed with an explicit
`date < anchor` filter at the point of construction, including quantities used
only for CONTROLS and BENCHMARKS. A comparator is not exempt because it is not
a clause - a leaked comparator makes the rule look better or worse for reasons
that will not repeat. This one did not bite; the next one need not be so kind.

### Amendment 38 - 2026-11-15 - DORMANCY'S PROVENANCE IS NOT WHAT THIS FILE
### CLAIMED. The user: "Have we used dormant rule?"

I have said several times today that the clause doing ~95% of the filtering was
never fitted. **The record does not support that.**

**WHERE 40/5 ACTUALLY COME FROM.** `FROZEN_isolated_position.md`, written
2026-11-12 (file mtime 11-13 02:13). Its own first lines:

    "Frozen BEFORE the 2023+2025 corpus is scored. Written from isolate2.py,
     which produced the in-sample result below on the 218-case October
     playground."

**The same case pool.** Not an independent corpus. The 2,128-case broad_daily
rebuild described later in that file was the corpus it was frozen FOR, not the
corpus the thresholds came from.

**THE 5 HAS A REASON. THE 40 HAS NONE.**

    MIN_PRIOR   "5 consecutive prior sessions, so a one-session dip cannot
                 qualify"                              <- structural, stated
    UNHELD      "open_interest <= 40 on each of MIN_PRIOR consecutive prior
                 sessions"                             <- NO DERIVATION ANYWHERE

Searched both frozen specs and the theme file: 40 appears fully formed, with no
sweep, no argument, no "chosen because". **In a project that records why the
2-lot rule, the $400 floor, the delta cap and the OI gate's factor of 2 exist,
the single most load-bearing number has no provenance note.**

**AND IT HAS NOW BEEN LOOKED AT.** Amendment 29a swept 40/60/100/150/250/500
against October outcomes and found 40 is the peak. Nothing was changed, but the
sweep is a look, and Amendment 29x then AMENDED the clause (adding the
signal-day stamp) after investigating PNR - a case I investigated because it was
the largest contributor to the trade result.

**WHAT CANNOT BE ESTABLISHED:** whether 40 was chosen by looking at outcomes or
picked as a round number. The absence of any note is consistent with both. The
honest position is that we do not know, and the claim of independent provenance
is withdrawn.

**CONSEQUENCE.** There is no clause in the UP arm with demonstrably independent
provenance. The dollar floors were outcome-informed and are inert; the delta
band came from the reach work but was tested and amended here; dormancy's
origin is October-playground work with the key number undocumented. **This does
not invalidate the rule - it means the forward test carries the whole burden,
which Amendment 36 had already concluded for a different reason.**

### Amendment 39 - 2026-11-16 - CLAUSE f: THE HIGH-DELTA END IS A FALLBACK, NOT A BAND

The user, 2026-11-16: **"Delta and reach are the same variable in different
clothes, so USE DELTA"** and **"0.65 ONLY if there are no closer ITM OTM
strikes"**.

**UNITS.** All geometry talk is DELTA from here. Delta is monotone decreasing in
reach (delta ~= N(-reach)), so the two select identical orders and share ranks,
p-value and monotonicity - but the NUMBER reads the opposite way, and the reach
form has been quoted misleadingly:

      reach  -0.50  -0.25   0.00  +0.25  +0.50  +0.75  +1.00  +1.50
      delta   0.69   0.60   0.50   0.40   0.31   0.23   0.16   0.07

**FROZEN_reach's AUC 0.304 IS AUC 0.696 IN DELTA** - higher delta, closer to the
money, more likely UP10. Always state the delta form.

**WHAT CHANGES.** Clause f read `delta in [0.25, 0.65], widening to 0.70 only if
the chain lists no strike in band`. The override sat on 0.70 only, so 0.65 was a
STANDING allowance: an order could sit at delta 0.62 by choice, with a 0.40
strike listed right beside it, and pass. That is a deliberate near-ITM bet, not
a grid artefact, and the thesis says an informed buyer wants payoff per dollar.

    f. GEOMETRY (AMENDED)   delta at the TRADE price, CALLS ONLY:
         STANDING BAND   [0.25, 0.40]
         FALLBACK        up to 0.65, admitted ONLY IF the chain listed NO
                         strike that day with a delta inside [0.25, 0.40]
         LAST RESORT      up to 0.70, only if nothing inside [0.25, 0.65]
       The more permissive form wins ONLY when the grid forces it. Rank the
       listed strikes by distance to the band and require the order to be ON the
       nearest admissible one.

**MY READING OF THE FREE PARAMETER, flag it if wrong.** The user gave the
fallback (0.65) but not the standing ceiling. 0.40 is taken from their earlier
instruction on 2026-11-14 - *"why don't we use delta for spoor trades, say
0.2 - 0.4?"* - which the band at the time (0.25-0.65) was already looser than.
The two statements are consistent only if 0.40 is the standing top and 0.65 the
grid fallback. **This is a reading, not a quote.**

**WHY THIS IS A REAL TEST AND NOT A TIGHTENING.** The nearest-strike form was
always the point of the grid constraint: *"if the first OTM is too far (say 35
for 30.5 stock) he would likely buy a 30 OTM call"*. A coarse grid (step /
implied move > ~0.5) forces the near-ITM strike. What the old clause could not
tell apart was FORCED and CHOSEN. This can, because it asks what the chain
offered.

**WHAT IT MIGHT COST, UNRESOLVED.** VRT's K212.5 at delta 0.606 paid 1.88x and
CLH's 310 at 1.6% ITM are both defended in this file as "the nearest strike, not
an ITM bet". Under the amendment they survive ONLY IF their chains listed nothing
in [0.25, 0.40] that day. **That cannot be checked from playground_orders.csv -
it records strikes that TRADED, and the clause asks what was LISTED.** It needs
the chain, which FRESHNOV has (reqSecDefOptParams returns every strike) and the
October corpus does not. So: implementable forward, not retro-checkable.
Previously clause f rejected 1 order in 29 and was credited with nothing; this
form will reject more and is NOT inert.

### Amendment 39a - 2026-11-16 - CORRECTION TO 39, and "WHEN IN DOUBT, SKIP"

**TWO FIXES.**

**(1) 39 WRONGLY EXTENDED "USE DELTA" TO FROZEN_reach.** It does not apply there.
FROZEN_reach's `reach_w` is PUT-side, CASE-level, premium-weighted, and predicts
a DOWN gap - and its own text says "Do not adjust the threshold, the ask-share
cut, the 10-bar minimum, the weighting, or the sign." Restating it as a call-side
delta AUC was wrong on wing, unit and outcome, and manufactured a contradiction
with an unrelated order-level number. WITHDRAWN.
**Delta is the language for CLAUSE f. It is not a licence to re-express a frozen
statistic.** Units are interchangeable; a freeze is not.

The equivalence itself holds and is now measured, on 47,201 outright pre-anchor
call orders with IV backed out of the trade price:
      Spearman rank correlation, reach vs delta      -0.9978
      reach [-0.25,+0.75] selects 31,294 orders
      delta [ 0.25, 0.65] selects 33,016 orders, Jaccard 0.945
So for clause f the two forms pick the same orders and delta is simply the
better-read unit.

**(2) THE FALLBACK IS A SKIP, NOT A WIDENING.** The user: *"Less fires, more
confidence in spoor, remember?"* and *"'when in doubt' = skip :)"*. Amendment 39
treated the 60% cut as a cost and kept a fallback for unverifiable cases. Both
were the wrong way round.

    f. GEOMETRY (AMENDED AGAIN)   delta at the TRADE price, CALLS ONLY:
         ADMIT          delta in [0.25, 0.40]
         ADMIT up to 0.65 ONLY ON POSITIVE EVIDENCE that the chain listed NO
                        strike in [0.25, 0.40] that day
         OTHERWISE      SKIP. Absence of chain data is NOT evidence the grid
                        forced the strike. No last-resort 0.70 tier.

MEASURED COST, and it is the intended effect: [0.25,0.40] selects 13,221 of the
33,016 orders the old band took - **40%, so the clause now rejects 60%** where
before it rejected 1 in 29. It is no longer inert and that is the point.

**VRT IS NOW A SKIP, AND THAT IS ACCEPTED.** VRT's K212.5 at delta 0.606 paid
1.88x, but playground_orders.csv records strikes that TRADED, not strikes that
were LISTED, so whether its grid forced that strike cannot be established. Under
this rule it is skipped. Losing a known winner to a conservative gate is the
trade being made deliberately. FRESHNOV carries the full chain from
reqSecDefOptParams, so forward cases can be adjudicated rather than skipped.

### Amendment 39b - 2026-11-16 - CLAUSE f STANDING BAND IS [0.25, 0.50]

**The user, twice: "maybe 0.25 to 0.5 delta" then "No, I said 0.25 to 0.5."**
That is the band. My 0.40 ceiling in 39/39a was an INFERENCE from the
2026-11-14 remark "say 0.2 - 0.4" and it was wrong to carry it forward as the
spec. Corrected.

    f. GEOMETRY (CURRENT)   delta at the TRADE price, CALLS ONLY:
         ADMIT          delta in [0.25, 0.50]
         ADMIT up to 0.65 ONLY ON POSITIVE EVIDENCE that the chain listed NO
                        strike in [0.25, 0.50] that day
         OTHERWISE      SKIP. Absence of chain data is NOT evidence the grid
                        forced the strike. No 0.70 tier.

MEASURED, on 47,201 outright pre-anchor call orders:
      [0.25, 0.40]   13,221   28.0%   +4.5% to +14.6% OTM (p10..p90)
      [0.25, 0.50]   22,599   47.9%   +1.9% to +13.3% OTM
      [0.25, 0.65]   33,016   69.9%   -1.4% to +12.0% OTM
So the band admits 47.9% of orders where the old 0.65 form took 69.9%. The
clause still does real work - it is not the inert version it was before 39 -
but it is looser than the 28.0% I had written in.

**WHAT 0.50 ADMITS THAT 0.40 DID NOT: the AT-THE-MONEY strike.** 9,378 orders,
19.9% of the population, moneyness +1.3% to +6.1%. My argument for excluding it
was NOT that informed buyers avoid ATM - they probably do not - but that ATM is
maximum crowd cover, so an informed ATM buyer is invisible to us whether or not
they exist. The user has decided otherwise and this is recorded as the reason
the question was raised, not as a dissent.

**AND IT MAY BE MOOT, WHICH FRESHNOV WILL SETTLE.** An at-the-money contract on
a liquid name is rarely DORMANT - prior OI <= 40 at the money is uncommon - so
dormancy should remove most of what the wider ceiling admits, making the 0.40 vs
0.50 choice close to irrelevant in practice. This CANNOT be checked on
playground_orders.csv: its oi_prior coverage is selected on the outcome
([[oi-coverage-selected-on-outcome]]), so every dormancy statistic from that
file is void. FRESHNOV_oi.csv has uniform coverage by construction and answers
it. If ATM contracts turn out to be dormant often, revisit.

### Amendment 39c - 2026-11-16 - LONG CALLS ONLY. SHORT PUTS ARE OUT.

**The user: "long calls only for spoors looking UP" and "Short puts = OUT of
here."** Out as a FOOTPRINT and out as a STRUCTURE. This closes V2.

THE SPOOR IS A BOUGHT LONG CALL. Already encoded: clause i as a GATE
(trader-initiated long), CALLS ONLY in clause f, outright single-leg via the
OPRA code plus the same-instant co-trade test.

**WHAT IS NOW EXPLICITLY EXCLUDED, and why each:**

  SHORT PUTS   directionally bullish ([[wing-is-not-view]]) but overwhelmingly
               PREMIUM HARVESTING - the seller is expressing yield, not a view -
               so the population is contaminated by construction. It also breaks
               capped loss, which is why it never belonged in a structure either.
               V2 of this spec floated it as a bullish leg; that was an
               exploratory sentence, never a spec
               ([[feedback-dont-promote-remarks-to-rules]]). CLOSED.
  CALL SPREADS a short call caps the upside the informed buyer believes they
               already know. Also 87% of large pre-crash put buys had a short
               leg, so packages are where the hedging lives.
  STOCK-TIED   codes o and p would mark these, but IB does not pass them. A
               KNOWN BLIND SPOT, not a working filter - stated so nobody later
               reads the absence of o/p as evidence there were none.

**STILL OPEN AND NOT DECIDED HERE: what WE trade.** "Long calls only" was
applied to the FOOTPRINT. The instrument for our own position is a separate
decision and the arithmetic favours the stock - a long call needs ~31% of fires
to be genuinely informed against ~3% for stock, because a FLAT costs a call
~44% and costs stock ~0%, and most fires are FLATs
([[required-informed-fraction]]). Do not read 39c as settling it.

### Amendment 39d - 2026-11-16 - SPREADS AND PACKAGES OUT, AND WHAT THAT COSTS

**The user: "Same with spreads, packages."** Absolute, same status as short puts.
Already listed in 39c; recorded here with the DETECTION LIMIT, because the rule
being absolute and our ability to enforce it being absolute are different things.

THREE INDEPENDENT PACKAGE TESTS EXIST. FRESHNOV HAS TWO.

  OPRA condition code (f g i j o h p)   marks 26.9% of FRESHNOV orders MULTI
  same-instant co-trade test             catches a further 4.3% of code-SINGLE
                                         orders - they replicate the 4.4% measured
                                         on an earlier slice, so the test works
  dxFeed `spread_leg` boolean            NOT AVAILABLE in FRESHNOV. IB does not
                                         pass it. The forward dxFeed tape has it.

**SO ~4-5% OF WHAT WE CALL "OUTRIGHT" IS PROBABLY A PACKAGE LEG.** Put that next
to the base rate: if informed trades are ~2% of the pool, hidden package legs
OUTNUMBER THE TARGET ABOUT TWO TO ONE ([[dilution-arithmetic]]). The
contamination is not small relative to the signal; it is larger than it.

**THE RESIDUAL IS THE WORST KIND.** Codes `o` and `p` - STOCK-TIED packages -
are ENTIRELY ABSENT from the IB tape. Either IB drops them or they are coded
differently. So delta-neutral packages, which is precisely the dealer and
institutional flow the thesis exists to exclude, are invisible to us here.
**Nobody may later read the absence of o/p as evidence there were none.**

**CONSEQUENCE FOR THE TWO CORPORA, worth knowing when results from them
disagree:** FRESHNOV is the larger clean-provenance sample (212 undrawn cases)
but is instrumented with 2 of 3 package tests, no stated aggressor and no quote.
The FORWARD dxFeed tape is smaller but carries `spread_leg`, `aggressor_side`
and bid/ask at 100%. Bigger-and-blinder versus smaller-and-sharper.

### Amendment 40 - 2026-11-17 - CLAUSE c FORWARD SIGNS WITH IB, NOT dxFeed

The user, asked to choose after the evidence below: "switch to IB".

**WHY.** Clause c forward read dxFeed's `aggressor_side`; backward read the IB
pre-trade quote. That made the forward test a DIFFERENT rule from the one the
in-sample reference was measured on.
- OPRA carries no aggressor. dxFeed's flag is inferred from a quote, and on
  78 test prints that quote had already moved to the trade price (23/23 of the
  inside prints) - [[dxfeed-signs-inside-prints]].
- Forward tape 11-10..17, single-leg calls >= $400 with dxFeed BUY and an IB
  REAL quote (1,184): IB says LONG 558 (47%), INSIDE 573 (48%), SHORT 53 (4%).
  The dxFeed clause admitted about TWICE what the IB clause admits - drifting
  toward the permissive version that fired on 60% of DOWN10 and 0% of UP10.
- Literature: Savickas & Wilson 2003 (CBOE, true direction) quote rule 83%,
  best of four, cannot sign mid-spread; Grauer, Schuster & Uhrig-Homburg
  (ISE Open/Close) ~60-64% on modern data, failures inside the spread. Signing
  is reliable AT/THROUGH the quote and not inside it - exactly the zone dxFeed
  labels and IB abstains on.

**TIMING - before any forward outcome.** No forward case had been scored
under the frozen rule (no forward scorer existed; LUNR and WWW resolved
unscored). This changes measurement, not a threshold, and was decided without
seeing a single forward fire.

**COVERAGE.** Clause b1 is $1,000; the 14:30 quote_sweep quotes every single-
leg order >= $1,000 on tns_orders.csv. So the IB requirement costs nothing on
the live rule (verified in quote_sweep.py: SINGLE, premium >= MINPREM, both
sides, unexpired). If the sweep misses a day (TWS down) those orders ABSTAIN
until quoted. IB keeps option quote ticks just under 5 weeks and NEVER for an
expired contract, so an order on a contract that expires before the next sweep
is lost for good - the sweep runs soonest-expiry first for that reason.

**GAYDA CHECK on the in-sample fires** (Gayda 2025, SSRN 5144915: small
AUCTION fills < 50 lots in a 1c market are reversed - buys print at the bid).
All 22 firing orders / 12 cases from fire_orders.py: none in a 1c market
(narrowest 0.10), none auction-coded, all lean >= 0.96. The in-sample fires
are not exposed. On the whole backward tape 283 of 9,885 IB-LONG calls >= $400
(2.9%) fit the 1c/<50 pattern - possible refinement, not adopted.

**WHAT DID NOT CHANGE:** aggr_rule.py, the 0.80 lean, every other clause.
