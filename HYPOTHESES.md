# HYPOTHESIS REGISTER — reading UP10 cases one at a time
Started 2026-11-12. Numbered H1.. as formed. **Nothing here is tested.** These
are readings of individual cases; "worked / did not work" means the shape was
present or absent when the tape was read, not that anything was measured.

Method, at the user's instruction: read ONE case, state what it suggests on its
own terms, only then say whether it matches an existing hypothesis. Do not
synthesise across cases before each has spoken.

Cases read so far: ALL 36 in-scope UP10 cases in the playground.

---

## H1 — THE ACTOR KNOWS THE PRICE LEVEL, NOT THE DATE
*So they fix the STRIKE and spread across whatever EXPIRIES have liquidity.*

**Formed on:** HRI 2026-10-27 (+22.7%). On 10-21 the same strike 140 was bought
in BOTH expiries in the same session, 245 lots of 11-20 C140 and ~248 lots of
12-18 C140, each taking 100% of its contract's day. Spot 131.84, so 140 is a
genuine level 6.2% above the market.

**Mechanism:** a speculator takes the cheapest expiry, a hedger takes the one
matching their book. Only someone with a price target and no date view fixes
the strike and lets the expiry fall where the depth is. It is also the only way
to get size at one strike when a single contract is thin.

**Worked:** HRI — textbook, matched size across two expiries, both 100% of day.
**Did not work:** TXT 2026-10-29. The strike there (77.5) sat at the money
against a 76.80-78.33 spot for the whole window — not a level above the market,
just wherever spot was. The big 10-23 order was in one expiry only.
**Partial:** TXT 10-21 did show 77.5 in both 11-20 and 12-18 in one session,
but at ~$14k, trivial beside the $153k single order two days later.

**Notes:** H1 is the only hypothesis so far with a stated motive rather than a
described shape. It is also the narrowest, and one case against it already.

---

## H2 — ONE STRIKE IS THE REPEATED DESTINATION
*Across sessions, opening call money returns to the same strike. Order size,
count and expiry all vary; the strike does not.*

**Formed on:** HRI + TXT + BRZE together (which, per the user's method note, was
premature — it should have been formed on one and checked on the next).

```
  HRI    strike 140    10-21, 10-22, 10-26
  TXT    strike 77.5   10-21, 10-23, 10-27, 10-28
  BRZE   strike 32.5   10-12, 10-13, 10-14, 10-15, 10-16
```

**Mechanism:** the strike does not change because the view does not change.
Everyone else's strike moves — a hedger rolls with spot, a speculator buys
what is cheap today, a dealer scatters across the chain laying off risk.

**Worked:** HRI, TXT, BRZE.
**DID NOT WORK:** GPN 2026-10-30 (+13.2%). Two different strikes on two
different days — 11-20 C85 on 10-26, 12-18 C95 on 10-28 — and no return visit
to either.

**Notes:** falsified as stated after four cases. May survive in a weaker form
(concentration within a session rather than across them), but that is a
different hypothesis and would need its own number.

---

## H3 — A SINGLE ORDER OWNS THE CONTRACT-DAY
*One order is most or all of that contract's volume for the session, and dOI
rises by about the order's size — nobody else is in it and none of it closes.*

**Formed on:** HRI 10-21, 11-20 C140: 245 lots, 100% of the contract's day,
dOI 244.

```
  HRI  11-20 C140   100% of day   dOI 244 vs 245 lots
  HRI  12-18 C140   100% of day   dOI 260 vs ~248
  TXT  11-20 C77.5   94% of day   dOI 597 vs 625
  GPN  11-20 C85     97% of day   dOI 189 vs 313
```

**Worked:** HRI, TXT, GPN (its 10-26 leg).
**Did not work:** BRZE — 59 orders on 10-12, each 1-4% of the day. GPN's 10-28
leg — 15 slices, each 9%.

**Notes:** H3 and H4 are mutually exclusive descriptions of the SAME decision
executed two ways. A case shows one or the other, never both in the same
contract. Possibly the same actor adapting to available depth.
CAUTION: a high share of a contract-day is also what THINNESS looks like, and
in the top-25 largest orders of the whole playground the 90-99% share cases
were mostly NOT UP10 ([[chain-share-is-thinness]], [[daily-oi-cannot-describe-
a-tick]]).

---

## H4 — MANY FILLS AT ONE INVARIANT PRICE
*A resting limit worked in clips: dozens of orders in one contract at
essentially one price.*

**Formed on:** BRZE 2026-10-20 (+51.7%). 10-12: fifty-nine orders, all 11-20
C32.5, all at $1.05-1.10, 19 to 159 lots, nearly every one flagged LONG,
dOI 3,981. Repeated on 10-13 (20 orders, $1.15-1.30), 10-14, 10-15, 10-16.
Spot 29.07, strike +12.3% OTM. Largest single order only $38,000.

**Worked:** BRZE (spread over five sessions), GPN 10-28 (compressed into one —
eight orders of exactly 200 lots at exactly $1.75, ~1,987 lots, dOI 2,204).
**Did not work:** HRI, TXT — both expressed as one dominant order instead.

**Notes:** the signature is PRICE INVARIANCE across fills, not clip uniformity.
BRZE's clips ranged 19-159 lots while the price held at 1.05-1.10; GPN's were
uniform at 200 but that is the same thing seen through a different execution.
This is also the shape found live on LUNR 2026-11-10 — where it turned out to
be a position being CLOSED (dOI -450). **The shape alone does not establish
direction; dOI does.**

---

## H5 — THE SESSION BEFORE THE ANCHOR IS WRONG-FOOTED
*The visible flow on the last pre-anchor session leans the WRONG way.*

**Formed on:** HRI 10-26 — calls SHORT at 150/140/140/135/135/125, puts BOUGHT
(P125 30+30 lots $45,300, P120), into a pullback from 133.67 to 127.11. Next
session +22.7%.

**Worked:** HRI 10-26; TXT 10-28 (puts bought, C80 dOI -55, i.e. closing).
**Not yet checked:** BRZE, GPN.

**Notes:** if real this is a CONTRA indicator and sits oddly beside everything
else, which looks for confirming flow. It may just be dealers hedging, or the
crowd reacting to a pullback. Weakest of the five and the most likely to be
nothing.

---

## WHAT IS ALREADY DEAD — do not re-form these

| idea | why it died |
|---|---|
| strike distance predicts gap SIZE | +0.17 rank corr on 33 cases; UP10 money went NEARER the money (3.2% OTM) than FLAT (4.4%). Consistent with `reach_w`, AUC 0.304 — the signal points the other way |
| expiry choice ("they buy the monthly") | the bucket is the ANCHOR DATE. UP10 and DOWN10 both cluster 10-27..10-30 and both read 79%/93%; FLAT is spread and reads 34% |
| clip uniformity as a GATE | 32 settings, max lift 1.57x against a null MEDIAN of 1.57x, max-stat p = 0.504 |
| one-sidedness as a SIGNAL | non-monotone; works only as a VETO — 8% UP10 when opening flow is put-heavy against a 23% base |
| "20x the case median" size | an activity measure: $420 to $150,000 across cases, +0.34 correlated with order count |

## THE THREE CONFOUNDS TO CHECK BEFORE BELIEVING ANY OF H1-H5

Each has eaten a finding today. Check a candidate against all three before
reporting it.

1. **THE DATE** — killed the expiry hypothesis.
2. **THE PRICE LEVEL** — killed "early and small wins" on LUNR, r = -0.95
   against the entry stock price.
3. **THE ACTIVITY LEVEL** — killed R4 clause b and every chain-share marker.

And the fourth, specific to this theme: **dOI**. H4's shape appeared on LUNR
and was a liquidation.

---
---

# H6 - H20, formed after reading all 36 in-scope UP10 cases
2026-11-12. Observation only. Nothing measured, nothing tested.

## H6 - THE BUILD LANDS LATE, 1-2 SESSIONS BEFORE THE ANCHOR
The biggest opening call contract-session sits at **-1 or -2** in: AXGN, KNSA,
SDGR, APPN, PNR, HAS, JLL, Z, BTSG, ALAB, OUST, RHI, ASST, CNXC, GPN, VSAT,
CRDO. At -4 or earlier in only: BRZE(-6), HRI(-4), TXT(-4), REGN(-5), AEHR(-5),
BLDR(-6), EFX(-6), LEU(-4).
**Roughly two to one in favour of late.** Contradicts the intuition that the
informed are early, and contradicts the LUNR reading where the real build was
at -4/-5. CAUTION: a late build has less time to be unwound, so "survives to
the anchor" may be selecting for it.

## H7 - NEAR-TOTAL CONVERSION: dOI MATCHES THE LOTS
HRI 246 lots/+244 · TXT 658/+597 · HAS 1309/+1285 and 843/+810 · GPN 2198/+2204
· LEU 324/+325 · BTSG 119/+120 · ALAB 496/+468 · PNR 178/+142 · BRZE 4159/+3981.
Nothing is being closed against these; the whole print opens.
Weak or absent in: OUST 871/+337, AGIO 1411/+811, VSAT 640/+67, Z 478/+184.
**This is the one shape that recurs in almost every case and is cheap to
measure.** It is also the clause that killed the LUNR false positive.

## H8 - A LADDER OF ADJACENT STRIKES IN ONE SESSION
Not one strike, several, all opening, same day.
HAS 10-19: C97.5, C100, C105 — 1,309 + 843 + 355 lots, $1.1M, one session.
ALAB 10-20/10-26: C260, C280, C300, C310. LEU: C100, C110, C115. VSAT 10-26:
C65 and C70. CRDO: C145, C150, C160, C175, C180.
Absent in HRI, TXT, BRZE, PNR, which each stayed on one line.
**Mechanism:** someone buying a quantity larger than one strike can absorb
spreads ACROSS strikes rather than across expiries. This is H1's sibling and
they are mutually exclusive — ladder across strikes OR across expiries.

## H9 - PRICE INVARIANCE INSIDE THE CONTRACT-SESSION
Many orders, one price. GPN 22 orders at 1.35-1.80 · BRZE 130 orders at
1.00-1.25 · PNR 5 at 1.50-1.60 · FDXF 6 at 2.00-2.30 · BLDR 2 at 4.00-4.10 ·
TXT 3 at 2.45-2.68.
Wide and therefore absent in: VSAT 3.80-6.40, CRDO 8.20-12.50, LEU 6.60-8.10,
ALAB 21.55-29.85.
**A tight range across many fills is a resting limit. A wide range is someone
chasing.** Note this is a RATIO measure and must be normalised by the option's
own price before it means anything.

## H10 - THE BUYING HAPPENS INTO A FALLING STOCK
The underlying declines into the anchor and then gaps UP.
KNSA 83.18 -> 72.89 (-12%) then +22.1% · LEU 114.94 -> 98.37 (-14%) then +11.2%
· CLS 304.81 -> 246.25 (-19%) then +12.2% · CRDO 182.27 -> 147.27 then +10.8% ·
ALAB 290.22 -> 257.44 then +10.5% · AEHR 63.87 -> 55.30 then +13.1% ·
BTSG 62.37 -> 58.35 then +11.0% · FLEX 87.50 -> 76.52 then +11.6%.
Opposite in: VSAT 58.99 -> 70.30 then +11.3%, HRI rose then pulled back.
**Eight of 36 is a lot.** It is also exactly what LUNR showed on the session I
read closely — buying into weakness with nobody following. If real, it is the
single most actionable observation here, because it is free to compute and
contradicts momentum.

## H11 - THE STRIKE SITS ABOVE THE RECENT HIGH, NOT ABOVE SPOT
KNSA bought C85 while spot was 72.89-83.18 — above the window's HIGH of 83.18.
VSAT bought C70 and C75 while spot ranged 58.99-70.30. OUST bought C35 at spot
29.71. SDGR C30 at spot 26.72.
**Mechanism:** a target price is a level, and the natural reference is the
recent high, not today's print. This is H1 restated against a better anchor and
would explain why "% OTM from spot" measured flat.

## H12 - A QUARTER OF UP10 CASES HAVE NO DETECTABLE OPENING CALL FLOW AT ALL
FTAI, INSM, CLS, DRS, FLEX, VOYG, TRN, GDDY, EPAC — nine of 36 show no opening
call contract-session above $5,000, several with hundreds or thousands of
orders in the case (FLEX 2,457, INSM 935, CLS 452).
**Any detector has a ceiling of about 75% recall on this population**, and the
missing quarter is not a data problem — the orders are there, they are just not
opening calls.

## H13 - THE VISIBLE ORDER IS THE TIP: dOI EXCEEDS THE LOTS WE SEE
HAS C105: 355 lots but dOI +800. Z C30 on 10-07: 177 lots, dOI +273.
VSAT C75 10-27: 238 lots, dOI +495. VSAT 12-18 C70: 271 lots, dOI +297.
**The build is bigger than the orders clearing our $5,000 cut.** Which means a
size floor is throwing away part of the signal, consistent with the premium
sweep where $10,000 ran at 1.60x against $2,500 at 2.75x.

## H14 - ONE CONTRACT-SESSION TAKES MOST OF THE CASE
HRI: $145k of ~$200k. TXT: $162k of ~$190k. AXGN 10-27: $3,385k of $4,535k.
GPN 10-28: $385k of ~$530k. ALAB 10-26: $1,095k of ~$1,500k.
Spread out instead in: BRZE (five sessions), KNSA, CRDO, LEU, VSAT.
**Concentration of the CASE into one contract-session**, as distinct from
concentration of a contract-session into one order (H3).

## H15 - ** STRUCK 2026-11-12 ** was: THE AGGRESSOR IS "INSIDE", NOT LIFTING
Observed: across almost every case the dominant `aggr` tag is INSIDE (between
bid and ask); LONG is rare. I read that as UP10 builds being executed inside
the spread, contradicting FROZEN_persistent_lift's lean clause.

**IT IS NOT A FACT ABOUT ACTORS. LEAN MEASURES THE ROUTING CHANNEL.**

```
                                     at ask   above mid   INSIDE   at bid
  I  single-leg auto electronic        46%        3%        5%      43%
  a  single-leg AUCTION (AIM/SAM)      12%       16%       41%      12%
  f  multi-leg book                    13%       11%       52%       8%
  g  multi-leg auction                 11%       20%       32%      14%
```

A straight-routed order hits the quote - bimodal 46/43. An order sent to a
PRICE-IMPROVEMENT AUCTION is filled INSIDE by design: the customer may have
sent a market order with total conviction and the auction improves them into
the middle. A spread leg prints at the mid by construction, its price being an
allocation of the package's net price.

So "builds read INSIDE" says the orders were auction-routed, not that the
buyers were unhurried. The user's intuition - a call bought AT THE ASK is more
conviction - is right about INTENT; lean cannot measure intent because the
channel dominates it. And the retail-plausible population (`a`, median $604)
is exactly the one this blinds us to.

**HOW TO READ LEAN FROM NOW ON:** interpretable ONLY on `I` prints, where it
genuinely means bid or ask. On `a`, an INSIDE fill is the NORMAL outcome and is
NOT evidence against conviction - treat as unsignable. On `f`/`g`, meaningless.

Also struck for a second reason: IB resolves a quote on 4.4% of all orders and
14.7% of orders >= $2,500, with only 4.6% cleanly signed LONG/SHORT. H15 was
reading a 4.6% sample of a field that measures something else.
See [[aggressor-lean-is-an-attribute]].

## H16 - NEAR-MONEY AND FAR-OTM BOUGHT TOGETHER
AXGN: C35 (9% ITM) and C40 (11% OTM). GPN: C85 (+4%) and C95 (+16%).
FDXF: C105 (-2%) and C120 (+12%). HAS: C97.5 (-2%) and C105 (+6%).
**Two positions with different purposes — delta and convexity — placed by the
same case within days.** Could be one actor sizing both, or two unrelated
participants. Nothing here distinguishes them.

## H17 - THE EXPIRY IS THE FIRST MONTHLY PAST THE EVENT, ALMOST WITHOUT EXCEPTION
11-20 dominates every case. 12-18 appears as a SECOND line (HRI, TXT, BLDR,
VSAT, CNXC, AGIO, GPN). 11-13 weeklies appear in only CRDO, ASST, AEHR, OUST.
Already shown to be confounded with the anchor date at the population level,
but WITHIN a case the choice of 11-20 over an available 11-13 is a real
decision and has not been examined that way.

## H18 - BIG MOVES CAME FROM SMALL CAPS WITH FEW ORDERS, NOT BUSY CHAINS
The three largest gaps — BRZE +51.7% ($5.2B, 451 orders), AXGN +31.4% ($3.0B),
HRI +22.7% ($5.1B, 136 orders) — are small caps with modest order counts.
The busiest chains — CRDO 3,835 orders, FLEX 2,457, ALAB 1,614, INSM 935 —
gapped 10-12%, the bottom of the UP10 range.
**Inverse relation between chain busyness and gap size.** Consistent with
cheap/small names gapping harder, and with the activity confound running the
other way from intuition.

## H19 - THE LAST PRE-ANCHOR SESSION SHOWS LITTLE OR CONTRARY FLOW
Extends H5. In HRI the final session is calls SOLD and puts BOUGHT. In TXT the
final session is puts bought and a call position closing (dOI -55). In many
others the last session simply does not appear in the top contract-sessions at
all.
**If the build is at -1/-2 (H6) but the FINAL session is quiet or contrary,
then "-1" and "-0" are different animals** and the distinction matters for
when we can still enter.

## H20 - THE SAME STRIKE IS REVISITED, BUT ONLY IN THE SMALL CASES
H2 was falsified on GPN. Restricting to cases with under ~250 orders it holds
better: HRI(140), TXT(77.5), PNR(55/57.5), BRZE(32.5), CNXC(30), SDGR,
BTSG(60/65). It fails in the busy ones: GPN, CRDO, ALAB, VSAT, LEU, HAS.
**Strike persistence may be visible only where one actor is a large share of
the chain** — i.e. it is a thinness-dependent observation, which is the
confound that has eaten three findings already.

---

## RANKING, by how cheap they are to check and how little they overlap

```
  cheapest and most distinct:   H7 (conversion), H10 (falling stock), H12 (ceiling)
  needs a within-case control:  H8, H9, H14, H18
  needs better quote data:      H15
  confound-suspect by design:   H6 (survivorship), H20 (thinness), H17 (date)
  restatements of earlier:      H11 (of H1), H19 (of H5), H20 (of H2)
```

---
---

# THE FRAME, corrected 2026-11-12 — RARE, NOT LARGE

The user: *"Of course, if we see no spoor in the name, so be it. We need those
with tells."* And: *"INDIVIDUAL RARE, not LARGE."*

**Most UP10 cases contain no spoor.** Looking for what winners SHARE therefore
finds only what every options chain does before earnings, which is why H3, H4,
H7, H9, H10 and H14 are all satisfied by FLAT cases at equal or greater size.
Those were population comparisons and they could not have worked.

**Every measure that failed tonight was a MAGNITUDE measure** - how big, how
unusual, how concentrated, how one-sided. Magnitude is what ordinary earnings
positioning looks like. HAL put 6,903 lots and 9,250 contracts of new open
interest into one strike one day before its event, at 550x that contract's own
normal volume, and the stock moved 1.85%.

**A RARITY measure says something existed that did not exist before.** Not
"this is a big position" but "there was no position here and now there is".
HRI's C140 had sixteen contracts outstanding in the world. ALAB's C245 had one.

Accept low recall. A tell present in one case in twenty is still a tell; a
shape present in every case is not. The register's job from here is to collect
RARE individual configurations, not common ones.

---

## H21 — THE SINGLETON: the crowd never shows up   ** USER-ENDORSED **

A position established in ONE session, in a contract asleep before and asleep
after. Not large. SINGULAR. What defines it is what does NOT happen around it.

```
  .HRI261120C140   UP10 +22.7%
    vol  1  2  6  6  1  1  1  1  [246]  2  19  9  5
    OI   3  9  9 15 16 17 16  [260] 261 269 277 277

  .KNSA261120C65   UP10 +22.1%
    vol  3  2  [270]  10  13  1  2  1  1
    OI  10 10  12  [280] 288 288 275 275 272
```

Against the same shape in FLAT cases:

```
  .LW261120C55     FLAT — not unique at all
    vol 15 12 2 1 [271] 9 8 5 [322] 59 60 31 16 32 58 26 26 6 ...
    OI  15 19 19 20 20 [290] 290 303 [510] 565 619 627 ... 689
    two bursts, then sustained 26-60 lots EVERY session, OI grinding 20 -> 695

  .ACT261120C50    FLAT — unique on the way in, then LEAKS
    vol 1 6 [1500] 220 103 7 47 8 118
    OI  7 [641] 572 580 580 533 519          open interest DECLINING
```

**Every other hypothesis in this register describes the burst. H21 describes
the absence around it.** The "after" is observable pre-anchor: HRI's quiet
2/19/9/5 runs 10-22 to 10-26, all before the event.

**Partial counterexample: CHRD C170**, a 500-lot singleton that held at 605,
FLAT — but with a tail of 21/36/36 behind it rather than silence.

---

## H22 — POSITION versus PROGRAMME (and why the FLATs look identical)

**The realisation that reframes everything above: dOI > 0 does not mean
somebody BOUGHT.** Open interest rises when a line is opened, and it rises
identically whether a fund opened a long call against a market maker, or an
OVERWRITER opened a short call against one. We have read every build as
bullish accumulation. A large share may be the opposite.

Which makes the FLAT builds legible for the first time:

- **HAL C33** — oil services, $26B, stock 33.00-33.61, strike exactly 1% out,
  9,250 contracts of new OI. That is the canonical covered-call strike in a
  canonical covered-call name.
- **LW C55** — OI 20 -> 695 over a month on sustained 26-60 lot days, never
  stopping. Not a position. Somebody rolling a line continuously.
- **ACT C50** — opened 641 and distributed to 519 inside a week.

**A one-off position is a STEP FUNCTION. A programme is a SLOPE.** A writing
programme rolls, trades continuously, lives near the money, and comes back
every expiry. HRI's C140 - sixteen contracts outstanding, one day of 246, then
nothing for weeks through a +22.7% gap - is not that.

H21 and H22 may be the same observation from two angles: the singleton is
singular precisely because no recurring process produced it.

**WHAT WOULD TEST IT — NOT RUN, at the user's instruction ("DO NOT TEST YET").**
A programme has ancestors. HAL C33 for November should have an October, a
September and an August version at the equivalent strike; HRI C140 should have
none. Daily option candles reach back to 2023, so every previous month of the
same name is retrievable. Logged here and left alone.

**Caveat, stated now:** this story was constructed from six contracts. A story
that explains six things is cheap. CHRD is the one it does not explain — a
singleton that held, in a FLAT case — and under H22 it has to turn out to be
either a position that was simply wrong, or a programme being misread.

---
---

# THE TARGET, as the user specifies it — 2026-11-12 late

Three statements in sequence, each narrowing the last:

1. *"Should not be big, reasonable: not too small but not institutional large
   either."*
2. *"We are looking for RETAIL spoors."*
3. *"One order here, another there... it could well be multiple but NOT burst
   of orders."* then *"may be across 2-3 sessions."*

## H23 — THE SIZE BAND IS A BEHAVIOURAL CLAIM, NOT A THRESHOLD

Too small is retail noise — 67% of LUNR's pre-anchor orders were ONE LOT.
Too large is a desk, and a desk is semi-informed at best. It is also
self-defeating: a million dollars cannot enter a thin OTM line without being
seen and without moving the price being paid.

**An edge has a size limit, and the limit belongs to the edge, not the
capital.** Already visible in the premium sweep of 2026-11-10 — $1,500-$2,500
at 2.71-2.75x, decaying to 1.60x by $10,000 — which has been on file the whole
time while I spent an evening ranking cases by LARGEST order.

The true giants in this data are all desks and all non-events:
```
  VRSN C310  $1,771,770  one order, 99% of its day    FLAT
  FLR  C55   $1,125,000  5,000 lots                   FLAT
  HAL  C33   $1,062,000  6,903 lots, 9,250 new OI     FLAT +1.85%
```

## H24 — SCATTERED, NOT BURST

```
  one big order                    a desk
  fifty orders in one session      an execution ALGORITHM
  a few orders over 2-3 sessions   a PERSON
```

An algorithm slices to minimise impact on a parent order. A person has no
parent order. **Slicing is therefore evidence AGAINST the actor we want**, and
I spent the evening treating it as the signature — BRZE's 59 fills at one
price, LUNR's 23 clips at lean 1.00, GPN's eight 200-lot slices at exactly
$1.75 are all desks.

**Why scattered rather than once:** either one actor adding as conviction
builds, or — the more interesting reading — SEVERAL PEOPLE WHO HEARD THE SAME
THING, acting independently. Information inside a company does not reach one
person, it reaches a department. Three or four unrelated modest orders over a
couple of days, uncoordinated, pointing the same way.

That second reading predicts what the first does not: **the orders need NOT
look alike.** Different sizes, different prices, possibly different venues. A
sliced algo produces uniform clips; four separate people do not.

### The shape, as currently specified

```
  a few outright CALL orders - not one, not fifty
  each modest: thousands, not hundreds of thousands
  spread across 2-3 distinct sessions
  NOT clustered inside any single session
  in a strike area that is otherwise quiet
```

### What this does to the rest of the register

**BURST CONCENTRATION BECOMES A DISQUALIFIER.** H4 (many fills at one
invariant price), H9 (price invariance) and the 99%-of-contract-day shape now
argue AGAINST rather than for. FFIV, SANM, RMBS and VRSN all showed that shape
and all were non-events.

**H1, H3, H8, H14, H16 describe institutional execution.** Under this frame
they are not weak hypotheses, they are hypotheses about the WRONG POPULATION.
Finding them satisfied in FLAT cases is exactly what should happen.

**H12 reads differently.** A quarter of UP10 cases showing no large opening
call flow is not a recall ceiling. It may be WHERE THE RETAIL SPOORS ARE,
invisible because every filter built so far has a size floor pointed at desks.

**The original FROZEN_accum was closer than its restatement.** It asked for
>= 4 orders across >= 2 sessions, which is nearly this shape. What it lacked
was an UPPER size bound and any requirement that the orders be SEPARATED - it
would have fired identically on 59 clips in one afternoon. Restating it to
">= 3 sessions" this afternoon moved it further from the target, not closer.

### Two fields this makes newly relevant, both unused

**VENUE.** Retail flow is routed — payment for order flow sends it to
wholesalers and particular exchanges. It does not sweep twenty venues in one
second the way LUNR's put seller did. `exchange_code` is on every dxFeed print
and `n_venues` is in the playground.

**THE ACTOR'S ABSENCE ELSEWHERE.** A desk trades the name constantly. Somebody
who knows one thing, once, appears once. A stronger form of H21: not "the
contract was asleep" but "this participant has no history".

---

## H25 — STRUCTURE SHOWS UP AS OPPOSITE dOI, NO CONDITION CODE NEEDED   ** USER-ENDORSED **

The user, 2026-11-12: *"Without the code you could also observe some closed or
some opened same time."*

The OPRA condition code is **46% blank and that is unfixable**. But a spread,
a roll or an adjustment leaves evidence in OPEN INTEREST, and dOI has a sign on
every contract-day. So the dark 46% is dark on one field only.

```
  one contract dOI+, another dOI-, same case/session, similar size
      -> a ROLL. Somebody closed one line and opened another.

  two contracts both dOI+, similar size, same session
      -> a SPREAD opened, both legs new.

  one contract dOI+, NOTHING ELSE MOVING in the chain
      -> a POSITION. Nobody rolled into it, nobody rolled out of it.
```

A genuine retail single-leg buy leaves the third pattern. A call line opening
in the same session a neighbouring line closes by a comparable amount is
somebody adjusting - a roll up, a roll out, a repair - and carries no new
information whatever the code says.

**IT COVERS SOMETHING THE CODE NEVER DID.** A roll executed as two separate
single-leg orders minutes apart is coded `a` TWICE. The exchange sees two
outright trades. Only open interest reveals that one of them was a close.

**WHERE I ALREADY SAW IT AND MISREAD IT:**
- TXT 10-26, C80, 146 lots, **dOI -55**. Logged as "closing" and passed over.
  If something else in TXT opened that session by a similar amount, the whole
  thing was a roll and the case's apparent build is smaller than counted.
- HRI 10-28: 12-18 C140 goes 297 -> 141 on the anchor day while the 11-20 leg
  holds at 277. Same strike, two expiries, one closing and one not - profit
  taken on the near leg with the far one left to run, not two actors.

**WHAT IT CHANGES:** "nothing else moved" becomes a REQUIRED condition rather
than an incidental observation. H21 says the contract was asleep before and
after. H25 says the REST OF THE CHAIN was still at the moment it happened - no
offsetting close anywhere in the name.

Measurable on data already held for every case, blank codes included.

---
---

# THE WORKING PAIR — H21 + H25, endorsed by the user 2026-11-12

They are ONE IDEA ON TWO AXES. The spoor is an ISOLATED EVENT.

```
  H21   isolated in TIME     the contract was asleep before and goes back
                             to sleep after. No follow-on, no crowd arriving.

  H25   isolated in the CHAIN  nothing else moved. No offsetting close
                             anywhere in the name that session, so it is not
                             a roll, a spread leg or an adjustment.
```

Everything else in this register - H1 through H20, H23's size band, H24's
scatter - describes the EVENT ITSELF: how big, how sliced, which strike, which
expiry, how priced. Every one of those is satisfied by FLAT cases at equal or
greater magnitude, because they describe what an options chain does before
earnings.

**H21 and H25 describe the ABSENCE AROUND the event.** That is why they are
different in kind, and why they are the two worth carrying forward.

The negative conditions, stated together:

```
  before    the contract trades in ones and twos
  the day   a position appears
  around    nothing else in the chain offsets it
  after     silence resumes; open interest holds flat at the new level
```

Neither requires the condition code. Both are computable from daily volume and
open interest per contract, which `oi_track.py` now collects, plus the tick
tape for the "before" and "after" texture.

**What has NOT been done: neither has been checked against a FLAT case.** The
FLAT giants examined so far - HAL, LW, ACT, CHRD, VRSN, FLR - were looked at
for magnitude, not for isolation. LW visibly fails H21 (a slope, not a step)
and ACT visibly fails it (open interest leaks). CHRD passes H21 on the
evidence seen so far and is FLAT, and has not been checked against H25 at all.

---

## THE OI WINDOW — fixed 2026-11-12, agreed with the user

```
  BEFORE   5-10 sessions
  AFTER    1-2 sessions
```

**Open interest is published by OCC every session for every listed contract**,
independent of whether we were watching the tape. `oi_track.py` reads it from
daily candles. The playground's OI was sparse only because it was derived from
our own captured orders - which is why a third of the 29 call fires had a
vacuous or missing prior-volume history.

**BEFORE, 5-10 sessions.** OI is a LEVEL, not a flow, so one clean prior
reading already establishes that nobody held the contract. The extra sessions
buy something different: they separate a POSITION from a PROGRAMME (H22). A
writing or rolling programme grinds upward for weeks - LW went 20 -> 695 over a
month. A position is flat and then steps. A week or two of history is what
distinguishes a step from a slope.

**AFTER, 1-2 sessions, and that is exactly enough:**
```
    day d     the build trades
    day d+1   OI(d+1) publishes before the open   -> it OPENED
    day d+2   OI(d+2) publishes before the open   -> it STUCK
```
Which matches the entry timeline: fire on d, decide d+1 or d+2. By d+2 both
facts are known and the entry window is still open.

**This is the check that would have caught LUNR.** C11 traded 867 lots on
11-10 and open interest went 1,079 -> 629 by the next morning. One session
after was enough to see it was a liquidation.

**CONSEQUENCE: the "dormant" clause is really an UNHELD clause.** Across the 29
fires the binding condition was prior OI <= 40 contracts - ALAB C245 had ONE
contract outstanding in the world, ELAN C27 had one, AMKR C39 had two. Most had
traded before, in ones and twos. The weak volume clause was vacuous in 4 of 29
and should be dropped: a contract can trade heavily all day and end with LOWER
open interest if every print is a close, which is exactly what LUNR did.

"Not traded" is a statement about attention. "Nobody held it" is a statement
about position. The second is what we want.

---

## THE OI DEPTH TEST — H21/H25 rebuilt, and it WEAKENED

2026-11-12. `isolate2.py` on `deep_oi.json` - 749 contracts, 13,111
contract-days, median 17 sessions each against the playground's median 4.
DEPTH, not density: the value is in seeing far enough BACK to state that open
interest sat at 16 for three weeks before the build.

```
                      v1 sparse OI        v2 deep OI
  UP10 precision        30.4%  1.84x        35.0%  2.12x
  down outcomes          8.7%  0.53x        15.0%  0.91x
  up-minus-down          8  (p=0.100)       6  (p=0.199)
  fire-set overlap       9 cases of 22 and 18 - about HALF
```

**The direction asymmetry - the one claim that survived the volatility
objection - got WEAKER with better data**, and two DOWN10 cases now fire
(FFIV C500 +275 into -20.6%, FORM C115 +95 into -11.9%).

**The instability is worse than the p-value.** Changing nothing but the data
source for the same conceptual rule replaced half the fire set. A rule that
identifies a real phenomenon should fire on roughly the same cases when its
inputs are measured more accurately. This one did not - which means v1's fire
set was substantially an artefact of WHICH CONTRACT-DAYS OUR TAPE HAPPENED TO
CAPTURE, and so was v1's asymmetry.

**NOTHING FROM 2026-11-12 SURVIVES.** Final tally:

```
  magnitude measures      satisfied by FLAT at equal or greater size
  deep-OTM put signal     a volatility screen; volatility is priced
  put vetoes (4 forms)    built on a bearish signature that does not exist
  lean / conviction       measures the ROUTING CHANNEL, not intent
  direction asymmetry     p=0.199 and unstable under better measurement
```

What the day DID produce, which is not nothing: a working research instrument,
a corpus going from 13 to 22 anchor dates, and four measurement facts -
IB drops uppercase `I`; lean is routing not conviction; venue is a
disqualifier not a marker; open interest is the only field complete in both
tapes.
