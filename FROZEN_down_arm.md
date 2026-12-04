# FROZEN — THE DOWN ARM, v1
# WRITTEN 2026-11-15 BEFORE ANY MEASUREMENT. The clause set below was committed
# to disk before a single put-side number was computed, so that it cannot be
# adjusted to fit what it hits. Any later change must be a dated amendment.

## 0. WHY THIS CANNOT BE A MIRROR

The bearish expressions are BUY PUTS, SELL CALLS and SHORT STOCK. Two are
immediately excluded by the same reasoning the user applied to the UP arm's
withdrawn V2 — "Informed WILL not sell a put" — because selling an option
carries uncapped risk and an informed trader taking legal risk does not add
unbounded financial risk. Shorting stock costs borrow and is uncapped. **So the
informed bearish expression is a BOUGHT PUT**, and the arm is about telling it
apart from the other reasons people buy puts.

**AND THE INNOCENT BASELINE IS INVERTED, which is the whole problem.**
[[wing-asymmetry]]: the call wing's dominant innocent flow is covered SELLING,
the put wing's is protective BUYING. On the call wing "bought at the ask" is
itself discriminating, because the innocent crowd is selling. On the put wing
the innocent crowd is ALSO buying at the ask — a hedger pays the offer without
hesitation, insurance being a cost of doing business. **So clause c, the UP
arm's single most load-bearing direction test, carries almost no information
here.** This is why a mirror fails and why the retracted veto fired on 40% of
cases.

## 1. THE CLAUSES

A case fires DOWN when it contains at least one order satisfying all of D-a..D-f,
and the case as a whole satisfies D-g.

    D-a. ONE-LEG PUT     leg_type == SINGLE and side == P.
                         Same reasoning as the UP arm: a spread leg or tied
                         hedge expresses something other than direction.

    D-b. SIZE            b1 per-order premium >= $1,000
                         b2 per-order lots    >= 2 contracts
                         b3 case total        >= $1,000
                         IDENTICAL to the UP arm deliberately. These are
                         materiality and execution floors, not direction tests,
                         so there is no reason for them to differ by wing.

    D-c. BOUGHT          aggressor bought the put. RETAINED AS A GATE, NOT AS
                         EVIDENCE: a written put is the opposite trade and must
                         be excluded, but buying is not itself informative here
                         because hedgers buy too. No quote -> ABSTAIN.

    D-d. NOT CLOSED      dOI >= the order's OWN LOTS, d+1 strictly before the
                         anchor. Identical arithmetic; a closing trade carries
                         no view on either wing.

    D-e. DORMANT         open_interest <= 40 on the 5 prior present sessions
                         AND on the signal day's own stamp (the 29x fix).
                         **THE JUSTIFICATION IS DIFFERENT FROM THE UP ARM'S.**
                         On the call wing dormancy excludes covered-call writers.
                         Here it excludes RECURRING PROTECTIVE PROGRAMMES: a
                         corporate or fund hedge is a standing practice, rolled
                         quarter after quarter, so its strikes carry history. A
                         put nobody held is not part of a programme.

    D-f. GEOMETRY        |delta| in [0.10, 0.50] at the trade  (AMENDED D1 -
                         the original [0.25,0.65] was INHERITED from the UP arm,
                         which was the mirror error section 0 forbids; the
                         derived values come from where the median down move
                         lands. It changes no result - see section 5.)
                         Originally stated as [0.25, 0.65], widening to 0.70
                         if the chain lists no strike in band that day.
                         **THE REASONING IS DOWN-SPECIFIC.** A hedger insures a
                         TAIL: they buy cheap, far-out strikes, because the point
                         is catastrophe cover and at-the-money insurance is
                         prohibitively expensive. So protective buying
                         concentrates at LOW absolute delta. An informed bear
                         wants PARTICIPATION in a move they believe is coming and
                         buys where the move will land. The band therefore
                         excludes the hedging crowd at the bottom, which is the
                         opposite of what it does on the call wing.

    D-g. NO COLLAR       THE ONE CLAUSE WITH NO UP-ARM ANALOGUE. The case must
                         not also contain a qualifying SHORT CALL order at a
                         HIGHER strike in the SAME expiry. A long put financed by
                         a short call is a COLLAR - a hedge on a stock position,
                         structurally bearish-looking and carrying no view. The
                         OPRA code catches a collar executed as one package;
                         this catches one assembled from separate orders, which
                         is exactly the hole Amendment 29r identified on the
                         call side.

## 2. WHAT IS DELIBERATELY ABSENT

    NO SHORT CALL        Uncapped risk. Excluded by the same reasoning that
                         withdrew V2 from the UP arm.
    NO CALL-SIDE VETO    Amendments 20/21 retracted vetoing on raw opposite-wing
                         activity in both directions. The two-arm abstention
                         (Amendment 30) replaces it and operates on VALIDATED
                         detectors, not raw activity.
    NO IV OR SKEW GATE   High IV means the market already knows
                         ([[iv-gate-was-the-wrong-filter]]), and put skew is
                         largely a persistent name trait rather than an event
                         signal.

## 3. THE PASS LINE, declared before measurement

    PRIMARY     P(DOWN10 | fired) against the risk set's own DOWN10 base rate.
    CEILING     best-of-search on shuffled labels, as for the UP arm.
    EXPECTATION Precision must beat the base rate AND clear the permuted
                ceiling. Because the innocent baseline is inverted, the prior
                is that this arm is WEAKER than the UP arm, and a result at or
                below base is the expected outcome rather than a surprise.
    IN-SAMPLE   Any number measured on the October pool is IN-SAMPLE: the
                labels have been visible throughout 2026-11-15. The measurement
                tests whether the arm is PLAUSIBLE, not whether it works.

---

## 4. FIRST MEASUREMENT — 2026-11-15, same day, IN-SAMPLE

Scored by `score_down_arm.py` against the clause set above, unchanged.

### THE RESULT: THE ARM DOES NOT FIRE

    PUT risk set 117 cases, 14 DOWN10 = 12.0% base rate
    D-a..D-f                 3 fires | 0 DOWN10 | precision 0%
    plus D-g NO COLLAR       1 fire  | 0 DOWN10 | precision 0%
    the one fire: STT 2026-10-14, DN_SOME -4.1%
    collar exclusions: FIX -9.0%, VRSN -1.5%  (both non-DOWN10)

This is not a weak detector. It is almost no detector - one fire on 117 cases.

### WHY: THE IDENTICAL FUNNEL ON BOTH WINGS

Every clause attrits the two wings at nearly the same RATE, until the last one:

    stage                              CALLS   PUTS   put/call
    single-leg orders                  47217  32307       0.68
    usable OI cell                     23775  14507       0.61
    premium >= $1,000                  11853   7101       0.60
    lots >= 2                           7777   4451       0.57
    OPENED (dOI >= lots)                4796   2506       0.52
    DORMANT (<=40 incl. signal day)      189     67       0.35
    BOUGHT at the ask                     21      7       0.33
    delta band 0.25-0.65                  20      3       0.15

    retention:  dormancy  calls 4%  puts 3%      <- same RATE
                bought    calls 11% puts 10%     <- same RATE
                delta     calls 95% puts 43%     <- THE DIVERGENCE

### D-f's REASONING IS CONFIRMED, WHICH IS THE ONE REAL FINDING HERE

All four put orders the band rejects are BELOW 0.25. None is above 0.65.

    FIX  K1160 vs spot 1414.87   delta 0.146
    GEV  K730  vs spot  828.61   delta 0.187
    FTAI K140  vs spot  162.22   delta 0.208
    GEV  K730  vs spot  805.66   delta 0.242

Strikes 15-20% below spot at deltas of 0.15-0.24: textbook catastrophe cover,
sitting exactly where D-f predicted protective hedging would sit. **The clause
works as designed.** It was written before any of this was measured.

### SO THE FAILURE IS SUPPLY, NOT REASONING

Seven put orders reach the band in a 179-case pool, against twenty-one calls.
The dormant pool is a third the size on the put wing (67 against 189) and the
near-money dormant pool is a seventh. **Informed-looking put buying in dormant
strikes barely exists in this sample** - consistent with
[[spoor-lives-in-outright-otm-calls]], which was the standing hypothesis.

A plausible mechanism, offered as reasoning not measurement: puts are traded so
heavily for hedging that few near-money put strikes are ever DORMANT. The
clause that isolates informed buying on the call wing has almost nothing left to
isolate on the put wing, because the wing has no quiet strikes.

### WHAT THE ONE FIRE BOUGHT, which is not nothing

**STT 2026-10-14 is the ONLY case both arms claim, and the UP arm got it wrong**
- stock -4.1%, option -69%. Applying Amendment 30's abstention:

    UP arm as traded          11 fires  mean option P&L +53.1%  median +30.0%
    abstain on BOTH           10 fires  mean option P&L +65.3%  median +80.0%

n=1, so this is a single observation and not evidence. But it is the direction
Amendment 30 predicted, by the mechanism it claimed: both arms firing means a
move is detected and its sign is not.

### CONSEQUENCE FOR THE ARCHITECTURE

**The DOWN arm v1 may be useful ONLY as the abstention trigger, not as an entry
signal.** That is close to what AMENDMENT 21 proposed - the veto being the DOWN
arm - except that here the arm at its OWN threshold is already so selective that
it fires once, and that once is a cross-fire warning. No loose threshold is
needed; the strict one is sparse enough.

**WHAT IS NOT LICENSED BY THIS.** Loosening D-e or D-f to manufacture fires. The
supply diagnosis says the wing is empty at these clause values, and loosening to
fill it would admit precisely the protective hedging the clauses exist to
exclude - which is how the retracted veto failed. **If the DOWN arm is to work
it needs a DIFFERENT mechanism, not looser thresholds**, and this measurement
does not suggest one.

**STATUS: v1 frozen, measured, null on precision, retained as the abstention
trigger pending a forward test. Not loosened.**

---

## 5. AMENDMENT D1 — 2026-11-15. D-f's NUMBERS WERE INHERITED, WHICH WAS AN
## ERROR. DERIVING THEM DOES NOT RESCUE THE ARM, AND SHOWS WHY NOTHING WILL.

The user: "Of course, different delta band for DOWN." Correct, and it catches a
real mistake: section 1 gave D-f DOWN-SPECIFIC REASONING and then used the UP
arm's numbers, 0.25-0.65. That is a mirror wearing different prose - exactly
what section 0 said the arm must not be.

### THE DERIVATION, done properly

Down moves in this pool are LARGER than up moves:

    UP10   n=16  mean +14.1%  median +12.8%  max +22.7%
    DOWN10 n=16  mean -16.9%  median -16.4%  max -27.5%
    |down|/|up| = 1.19 on means, 1.28 on medians

A strike placed where the move LANDS therefore sits at a lower absolute delta on
the put side. At 30 days:

    IV 45%:  median up move -> call delta 0.20 | median down move -> put delta 0.07
    IV 60%:                    call delta 0.28 |                     put delta 0.13
    IV 80%:                    call delta 0.35 |                     put delta 0.23

So the informed-bear strike is at |delta| 0.07-0.23, and a 0.25 FLOOR excludes
it entirely. **The derived band is |delta| in [0.10, 0.50]** - floor below where
the move lands, ceiling where an option stops being an option bet.

### IT CHANGES NOTHING

    |delta| band        orders  fires  UP10  FLAT  DN_S  DOWN10  precision
    0.25-0.65 inherited      3      3     0     1     2       0         0%
    0.10-0.50 DERIVED        6      4     1     2     1       0         0%
    0.05-0.50                6      4     1     2     1       0         0%
    0.10-0.65                7      5     1     2     2       0         0%
    NO BAND AT ALL           7      5     1     2     2       0         0%

Zero DOWN10 at every setting including no band. The widened band admits GEV
-1.9% and FTAI **+17.1%** - a put buyer in a case that went UP.

### THE REAL FINDING: THE PUT WING IS GEOMETRICALLY DEGENERATE

    where the median down move LANDS      |delta| 0.07 - 0.18
    where the observed HEDGERS sit        |delta| 0.146 - 0.242

**THE SAME PLACE.** So on the put wing no delta band can separate an informed
bear from a hedger, because both want the same strike for different reasons -
the bear because that is where the move lands, the hedger because that is where
catastrophe cover is affordable.

**ON THE CALL WING THEY ARE SEPARATED.** Our UP fires sit at 0.376-0.600, well
INSIDE the expected move, while covered-call writers sit outside it. An informed
bull buys nearer the money than the move requires - paying for participation -
and the innocent crowd is further out. That gap is what clause f exploits.

**THIS ASYMMETRY IS GEOMETRIC, NOT BEHAVIOURAL**, and it follows from the down
move being bigger. It is not a sample artefact and it will not improve with
more data.

### CONSEQUENCE, and it is a constraint on all future DOWN work

**Any DOWN clause must separate on something OTHER than strike placement**,
because strike placement is degenerate on that wing. Candidates NOT yet tested
and NOT proposed here: timing relative to the announcement, order-arrival
structure within the session, the stock-side signed flow ([[hedge-footprint-not-in-price]]),
or corroboration outside the option tape. What is ruled out: geometry, and
loosening dormancy or the size floors - which would admit the hedging the arm
exists to exclude.

**STATUS: D-f's numbers are AMENDED to the derived [0.10, 0.50] because the
inherited values were indefensible, NOT because they perform better - they do
not. The arm remains null on precision and is retained only as the abstention
trigger of Amendment 30.**
