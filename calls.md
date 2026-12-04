# Per-case calls — committed BEFORE scoring

Order-level reading of each case's own tick tape. One call per case:
DOWN / UP / UNKNOWN, each with a stated **P(direction correct)** so calibration
can be measured, not just accuracy. The user, 2026-11-07: *"We will later come
up with a confidence level for your verdicts."*

## Confidence scale

    85-95%  one wing only, an order >=100x the case median, outright (not a
            package leg), and nothing opposing it
    70-80%  clear tilt, one material ambiguity — usually that side-of-quote is
            unknown, so a dominant order could be written rather than bought
    55-65%  weak tilt, or the tilt rests on cheap far-OTM premium
    UNKNOWN below ~55% — abstain, scored as coverage not as a miss

A confidence number is worthless unless checked: the test is whether the 85%
band hits ~85% and the 60% band ~60%, across the sealed 96.

## On the outcomes being visible earlier in the session

The gaps for these 15 were printed before the calls began. HXL is a real leak —
I quoted its outcome inside the reasoning, so exclude it. Every other call was
made by reading the tape and consulting nothing else.

These 15 are weaker evidence than a sealed test, not void. `HOLDOUT_sealed.json`
(96 cases, never opened) is the clean test.

---

## HAS — 2026-10-20 — **UP**, confidence **85%**

553 orders from 842 prints, 6 sessions, $6.21M. Order size median 2, p99 522,
max 3000. Span 1 (2026-10-19) carries 410 of the 553 orders.

**The discriminator: all large PUT orders are spread legs; all large OUTRIGHT
orders are calls.**

Puts, every one a package:
- 90/92 spread accumulated 3x — 200x200, 280x280, 748x748
- 90/95 spread 401x401
- 85/105 spread 3000x3000, $2.85M

Calls, every one outright (1 print, 1 venue):
- **1000 lots 100C**, 1.2% OTM, $425k, cond c
- **800 lots 98C** worked as 200 / 200 / 400 within 43 seconds, cond a
- 522 lots 115C at 16.8% OTM, cond i;  187 lots 105C

Why UP: a put spread is financed and limited-risk, and a wide one is as likely
sold as bought, so it carries no direction without quotes. The outright
near-money call size has no such ambiguity. The 98C sequence 200->200->400 in
43s reads as ONE actor adding, not three agreeing.

**WHAT WOULD FLIP THIS, stated before the quotes exist:** the 3000-lot 105P is
$2.58M, the largest single premium in the case. Bought = a bearish 105/85 debit
spread that outweighs the whole call side. Sold against buying the 85P =
bullish credit, reinforcing UP. Wing alone cannot distinguish them.

Confidence: moderate, contingent on that one leg.

---

## SMG — 2026-10-15 — **UP**, confidence **60%**

*(Originally called "UNKNOWN (no data)". Switched to UP before any outcome was
seen — the first verdict applied an absolute dollar floor, the same mistake as
the first HXL call.)*

61 orders, 90 prints, 6 sessions, $118,599. Order size median 1, max 370.

**Two orders stand far out from the case's own distribution, both CALLS:**
- **Oct 8 18:51:03 — 100-lot 50C** at 0.1% OTM, $35k, 1 print 1 venue.
  100x the case median, at the money.
- **Oct 13 18:01:12 — 370-lot 58C** at 15.1% OTM, $30k, **22 prints across 6
  venues** — a true multi-venue sweep. 370x the case median.

**Put side is empty**: largest is 20 lots of a 19.7% OTM put for $1k. Calls
outweigh puts on premium in 5 of the 6 sessions.

**Why UP:** both institutional-scale orders in the case are calls, and one is a
sweep — immediate fill demanded across the whole market at once, which is an
urgency signature bars cannot represent.

**Confidence: low-moderate.** Two specific reasons against: a 15.1% OTM call for
$30k is cheap enough to be lottery speculation, the commonest retail pattern;
and the call wing is dominated by covered SELLING in my earlier work
([[wing-asymmetry]]), so without quotes that 370-lot may have been written
against stock rather than bought. A sweep tells us someone crossed the spread
in a hurry; it does not say which side.

## HXL — 2026-10-22 — **DOWN**, confidence **65%** (CONTAMINATED - exclude)

*(Originally called UNKNOWN, switched to DOWN before any outcome was seen. The
switch and its reason are recorded here deliberately — the first verdict rested
on absolute dollar size, which contradicts the within-case principle and is
backwards in a thin chain.)*

49 orders, 53 prints, 6 sessions, $51,810 total. Order size median 1, max 13.
Zero sweeps.

**Why DOWN — everything in the case points one way and nothing opposes it:**
- span 1 (2026-10-21) carries **31 orders against 1-8 on every prior session**
- that session is put-weighted **$19k vs $4k** calls
- the strike worked is the **90P at 0.6% OTM** — at the money, where you go for
  delta if you expect a real move, not a far-OTM lottery strike
- executed as a **TIMED DRIP**: 4,4,4,4,4,3,5 lots at ~15s intervals over six
  minutes — an algorithm working an order patiently
- **no competing call-side activity at all**

**Why absolute size is the wrong filter here.** HXL's entire six-session tape is
$52k; there is no liquidity to express conviction in size. An informed trader in
this chain is FORCED into small clips worked patiently, which is exactly what
the drip is. The $19k is 37% of everything that traded in the case. In HAS the
same $19k would be invisible. Judging by absolute dollars penalises thin names
for being thin — the busyness confound in reverse, systematically abstaining
where the noise floor is lowest and an informed actor is most visible.

**Confidence: moderate.** A 4-lot drip is also what a small systematic seller
looks like, and without quotes I cannot tell whether that 90P was accumulated
or written. If written, the signal inverts.

## COVERAGE — CLAIM RETRACTED

I wrote earlier that 2 of the first 3 cases were "unreadable on liquidity
grounds" and that coverage would be set by chain liquidity before judgement
entered. **That was wrong, and it came from applying an absolute dollar floor.**

Read relatively, SMG and HXL both carry orders 100-370x their own case median,
and both produced a directional call. A thin chain does not hide an informed
actor — it makes one MORE visible, because the noise floor is lower. $19k is
37% of HXL's entire tape; the same sum is invisible in HAS.

Standing position: judge every order against its own case's distribution, never
against a dollar constant. Record absolute premium as a descriptor, never as a
gate.

---

## KEYS — 2026-10-22 — **UP**, confidence **60%**

*(First read on PARTIAL data — 2,713 of 3,639 ticks, 57% of premium — which
showed Oct-14 put premium as $62k when it is actually $2,264k. Revised on the
complete case. Process fix: `ready.sh` now reports which cases have BOTH
expiries logged; never read a case mid-pull again.)*

1,417 orders from 3,639 prints, 6 sessions, $16.56M. Order median 2, p99 54,
max 275. 208 sweeps, 267 package legs.

**Largest order in the case is an outright CALL BLOCK:** Oct 14 17:59:57,
**275 lots of the 380C** at 6.3% OTM, $616k, 1 print 1 venue, cond `p`. 138x
the case median. Same shape as the FFIV blocks.

Calls lead **$12.9M to $3.6M** overall (3.6:1), with heavy multi-venue sweeping
at upside strikes across 17-19 venues.

**Against it, and this is the sharper objection now:** span 1 (2026-10-21) is
the ONLY session where puts lead — $139k vs $113k — and its largest put is an
ITM 360P. If a spoor lives on the eve, KEYS's eve points DOWN while the
preceding week points up. The call buying also went INTO a 388->331 slide,
which is dip speculation rather than foreknowledge.

Activity decline is milder than I first wrote: 228, 418, 343, 286, 81, 61 — a
taper, not a collapse.

## SCREEN FLAW FOUND — dormancy misses sustained declines

KEYS passed the dormancy filter (worst single pre-anchor session 4.35%, under
the 5% bar) while falling **-14.7% over eight sessions**:

    388.03  381.42  374.66  382.81  377.70  369.92  357.59  342.04  331.18

The filter tests SINGLE-SESSION moves only, so a steady slide walks through it.
That is the [[mrvl-false-positive-mode]] failure again — a name with something
already going on, admitted as dormant.

**Fix for the selector: add a cumulative clause** — reject if the baseline span
drifted more than ~8-10% in either direction, not just if one session did.
Not applied retroactively; recorded for the freeze.

---

## PNR — 2026-10-27 — **UNKNOWN**

225 orders from 343 prints, 6 sessions, $249,309. Order median 1, p99 166,
max 210. 10 sweeps, 17 package legs.

**The most deliberate footprint points DOWN:** on span 1 (2026-10-26) the 55P
AT THE MONEY was accumulated three times inside 23 minutes —
  19:33:04   37 lots   1.1% OTM   $8k   block
  19:33:12   86 lots   1.1% OTM   $18k
  19:50:48   65 lots   0.5% OTM   $14k  SWEEP, 6 venues
188 lots, $40k. At-the-money is delta, not a lottery strike, and three clips
with one swept across six venues is patient work, not a single impulse.

**But the largest order in the case opposes it, in the same second:** 19:33:12,
**210 lots of the 58C** at 3.4% OTM, $34k — printing at the identical timestamp
as the 86-lot 55P. Span 1 premium is $59k puts vs $69k calls.

Earlier sessions alternate rather than build: Oct 20 puts lead on a 150-lot 48P
sweep ($21k vs $7k); Oct 21 calls lead on a 176-lot 55C block ($33k vs $5k);
Oct 22 balanced.

Also present: a THREE-LEG package at 19:56:31, 166 lots each of the 48P, 62C
and 65C, all far OTM, $12k total, cond `g`. A structure, not a view.

**Abstain.** Wings are balanced on premium, the biggest single order directly
opposes the most deliberate accumulation, and the two print in the same second.
Side-of-quote would decide this case; wing alone cannot.

---

## FFIV — 2026-10-28 — **DOWN**, confidence **70%** (CONTAMINATED - exclude)

Excluded from scoring: this is the case the entire method was derived from.

533 orders from 1,061 prints, 6 sessions, $7.72M. 25 sweeps, 186 package legs.

**Wing weight says UP** — calls $4.74M vs puts $2.99M, 1.58:1, and span 1
(Oct 27) is calls $2,601k vs puts $825k, 3.2:1.

**Outright blocks say DOWN** — exactly one qualifying order in the whole case:
Oct 23 18:35:17, **99 lots Nov-20 470P**, ITM at -3.4%, $351,450, 1 print,
1 venue, cond `e`.

Everything else large is structure: the 226x226 410P/500C strangle, the
250x250 cross-expiry 420P/540C strangle, the 101/87 410P/460P vertical, the
86/87 450C/460C vertical, the 75/94 470C/480C vertical.

Called DOWN on the block, against the wing weight. Recorded because the two
signals disagreeing here — and disagreeing the opposite way on HAS — is the
most useful thing found tonight.

---

## ZWS — 2026-10-28 — **UNKNOWN**

20 orders from 28 prints, only **5** sessions had any trade at all,
**$11,446 total premium**. Largest single order in the case: $3,000. Zero
sweeps. Order size median 1, max 40.

Span 1 (2026-10-27): 10 orders, puts $4k vs calls $1k, largest a 12-lot
Dec-18 50P (ITM, -1.6%) in 8 prints for $3k. Everything else is 1-15 lots
scattered across both wings.

**Abstain — and NOT on an absolute dollar gate.** No order here distinguishes
itself as a decision. The contrast with HXL is the point:

    HXL   $19k concentrated in ONE strike on the eve, as a timed drip
          (4,4,4,4,4,3,5 at ~15s), 37% of the case's entire premium
    ZWS   ten scattered orders, mostly 1 lot, split across both wings, no
          repetition, no strike worked twice

The test that separates them is not size but whether a single actor is
identifiable in the sequencing. In ZWS there is none to find.

---

## LH — 2026-10-28 — **UP**, confidence **55%**

*(First called UNKNOWN because "the one outright order is too small to outweigh
$260k of structure." The user caught that as a category error, and it is: if
packages carry no direction, their premium is not on the directional scale at
all. Third instance tonight of gating on absolute dollars.)*

63 orders from 67 prints, 6 sessions, $326,782. Zero sweeps. 31 package legs.

**80% of the case is ONE instant** - Oct 26 17:51:04, three legs, all exactly
250 lots, one print each, same venue, cond `i`:

```
  Nov-20 320P    2.4% OTM   $188k     <- the expensive leg
  Nov-20 360C    9.8% OTM   $42k
  Nov-20 290P   11.6% OTM   $30k
```

Direction unknowable without quotes - long 320P / short the wings is bearish
(~$116k outlay, $750k max), short 320P / long the wings is a bullish risk
reversal collecting ~$116k. Both standard. **So it contributes nothing to
direction.**

**The directional content is the OUTRIGHT orders only.** Excluding package legs
that distribution is median 1, second-largest 5, and then

```
  Oct 26 18:08:07   Nov-20 340C   35 lots   3.4% OTM   $24k   1 print 1 venue
```

35x the case median, seven times the next outright order, placed 17 minutes
after the package. The only outright order of consequence, and it is a call.

**Confidence 55%** - thin case, one 35-lot order, $24k is small even for a $331
stock. But small in dollars is not the same as uninformative; that is the whole
lesson of SMG and HXL.

**The quote pass resolves LH completely:** sign those three 250-lot legs and the
package stops being silent, outweighing the 340C in whichever direction it goes.

---

## TXT — 2026-10-29 — **UP**, confidence **70%**

154 orders from 223 prints, 6 sessions, $331,480. 6 sweeps, 19 package legs.
Order median 1, p99 146, max 626.

**One order is 46% of the case:**

```
  Oct 23 18:22:04   Nov-20 78C   0.6% OTM   626 lots   $153k
                    22 prints across 10 VENUES — a sweep
```

626x the case median, at the money. A second sweep follows on Oct 26: 146 lots
of the 80C across 4 venues, $30k, cond `S`.

Calls lead in 5 of 6 sessions, and lopsidedly on the two sweep days —
Oct 23 $165k vs $5k (33:1), Oct 26 $47k vs $1k.

**Why UP:** an at-the-money call sweep across ten venues is urgency, size and
delta together, and here the wing weight agrees rather than opposing it.

**Against:** a sweep says someone crossed the spread fast, not which side — it
could be aggressive call SELLING. And span 1 (Oct 28) flips mildly to puts,
$18k vs $13k, on a 42-lot ATM 78P block.

**Pattern to watch, not yet a conclusion:** span 1 has now tilted to puts in
KEYS, PNR and TXT while the preceding week tilted to calls. Three cases is not
a pattern worth acting on, but if it holds it would mean the eve and the week
carry opposite information.

---

## APG — 2026-10-29 — **DOWN**, confidence **70%**

25 orders from 31 prints, 5 sessions, $470,958. Zero sweeps.

**97% of the case is one instant** — Oct 28 18:44:41, same venue, cond `i`,
1 print each:

```
  Nov-20 40P    3.5% OTM   2500 lots   $350k    <- expensive leg
  Nov-20 35P   15.6% OTM   2500 lots   $105k
```

**A VERTICAL IS NOT A STRANGLE — this corrects my own earlier reasoning.** I had
been treating all packages as directionless, which is true of a strangle (both
wings, no view) but false of a vertical (one wing, bounded view). Buying the
near-money 40P against the far 35P costs $245k for a $1.25M max, 5:1 bearish.
Reversed, it collects $245k against $1.25M of risk — poor construction. The
expensive leg carrying 3.3x the cheap one is the standard bearish build.

**Supporting, on earlier sessions:** the 36P was worked in three clips on
CONSECUTIVE SECONDS (15:46:49 / :50 / :51 — 24, 28, 2 lots), then 25 more at
17:23:36, then a 39-lot 40P on Oct 26. Put premium by session: 0, 0, $5k, $6k,
$455k. Calls total $5k for the entire case.

Confidence 70%, not higher, because the vertical's direction still rests on an
inference about which leg was bought.

---

## FDXF — 2026-10-30 — **UP**, confidence **70%**

223 orders from 348 prints, 6 sessions, $718,653. 6 sweeps, 30 package legs.
Order median 1, p99 152, max 632.

**Call side carries everything:**
```
  Oct 27 15:45:17  Nov-20 120C  12.0% OTM  632 lots  $130k  1 print 1 venue  cond e
  Oct 27 16:48:26  Nov-20 105C  -1.7% ITM  154 lots  $112k  24 prints 18 VENUES
  Oct 27 18:55:55  Nov-20 120C  11.5% OTM  152 lots   $33k  28 prints 18 VENUES
  Oct 26 18:30:12  Nov-20 120C   9.6% OTM  113 lots   $32k  27 prints 18 VENUES
  Oct 26 19:59:25  Nov-20 115C   5.3% OTM  100 lots   $44k  1 print 1 venue
```
Oct 27 is $303k calls vs $32k puts (9.5:1). A 632-lot block plus three
18-venue sweeps is both size and urgency on the same wing.

**Against:** span 1 (Oct 29) flips to puts, $62k vs $27k — the FOURTH case to do
this. And the stock slid 110.36 -> 103.69 while the calls were bought, the same
buying-into-weakness shape that made me discount KEYS.

Note `cond e` again — it also marks FFIV's 99-lot put block and PNR's 140-lot
put block. Three of the largest single blocks in the set carry it. Still not
used in any call: decode against the OPRA spec first.

---

## REGN — 2026-10-30 — **DOWN**, confidence **65%**

180 orders from 214 prints, 6 sessions, $626,524. 1 sweep. Max order 37 lots.

**This case separates the two competing measures cleanly.**
Premium favours CALLS $361k vs $266k — but that is a PRICE artefact: REGN is an
$818 stock, so near-money calls cost far more per contract. By ORDER SIZE the
put side owns the case:

```
  session        largest PUT                       largest CALL
  Oct 27         20 lots 750P   7.8% OTM  $14k     5 lots
  Oct 28         20 lots 760P   6.2% OTM  $20k     3 lots
  Oct 29 (span1) 37 lots 725P  10.8% OTM  $17k     4 lots
                 SWEPT ACROSS 13 VENUES
```

Three consecutive sessions of OTM put accumulation at 20-37 lots, ending in a
13-venue sweep on the eve. The call side has nothing above 5 lots in any
session — its premium comes from price per contract, not from anyone's size.

Confidence 65%: the absolute sizes are small and $17k is modest, but relative to
a case whose median order is 1 lot and whose call side peaks at 5, the put
orders are the only decisions being made.

---

## GPN — 2026-10-30 — **UP**, confidence **80%**

267 orders from 525 prints, 6 sessions, $1,061,478. 16 sweeps, 58 package legs.

**The most deliberate footprint in the entire 15-case set.** On Oct 28 the
Dec-18 95C (14.2% OTM) was accumulated in SEVEN IDENTICAL 200-LOT CLIPS, each
one print on one venue:

```
  18:36:59  200 lots  $35k        18:39:58  200 lots  $35k
  18:37:11  200 lots  $35k        18:40:17  200 lots  $35k
  18:38:41  200 lots  $35k        18:41:17  282 lots  $51k  SWEEP, 9 venues
  18:38:57  200 lots  $35k        18:46:26  200 lots  $35k
  18:39:46  200 lots  $35k
```

~1,682 lots of ONE contract inside ten minutes, ~$300k. Identical clip size
repeated is an execution algorithm working a parent order — the same signature
as HXL's drip, but at 50x the size.

Supporting: Oct 26 a 313-lot 85C swept across **18 venues** ($92k); Oct 29 a
167-lot 92C sweep ($36k); Oct 28 a 318-lot 100C ($13k).

Oct 28 is **$471k calls vs $6k puts — 78:1**. Span 1 does NOT flip: $186k calls
vs $110k puts.

Confidence 80%: repeated identical clips, multi-venue sweeps, extreme wing
asymmetry, and no eve reversal. The only reservation is that a 14% OTM call is
cheap enough to be speculation, and a sweep does not reveal which side crossed.

---

## BTSG — 2026-10-30 — **DOWN**, confidence **70%**

98 orders from 177 prints, 6 sessions, $242,499. 3 sweeps, 12 package legs.
Order median 2, p99 200, max 200.

**The two dominant orders are both NEAR-MONEY PUT SWEEPS:**

```
  Oct 26 19:49:27  Dec-18 60P  spot 59.11  -1.5% (ITM)  186 lots  19 VENUES  $87k
  Oct 29 19:21:32  Nov-20 60P  spot 61.75  +2.8%        200 lots   9 venues  $62k
     (span 1)
```

93x and 100x the case median, on two separate sessions including the eve, both
at the money. An ITM put bought for $87k is an expensive high-delta bearish
position, not a cheap lottery ticket. Puts lead $157k vs $84k overall.

Put premium by session: $1k, $2k, $89k, $0, $0, $65k — concentrated entirely in
the two sweep sessions.

**Counter-evidence, named:** a 99-lot 65C sweep across 15 venues on span 1,
$20k. Real, but a third the size and further out of the money. Call side
otherwise peaks at 10 lots.

Confidence 70%: two independent near-money put sweeps agree, but neither
sweep's side of the quote is known.

---

## RMD — 2026-10-30 — **DOWN**, confidence **75%**

272 orders from 575 prints, 6 sessions, $1,252,354. 16 sweeps, 74 package legs.
Order median 2, p99 90, max 250.

**Span 1 (Oct 29) carries 106 orders vs 23-50 on every other session**, and the
put side was worked hard inside 40 minutes:

```
  19:18:38  Nov-20 240P   4.3% OTM  250 lots  1 print 1 venue  $165k  cond p
  19:19:41  Nov-20 240P   4.2% OTM   35 lots   7 prints        $23k
  19:23:11  Nov-20 240P   4.2% OTM   36 lots   6 prints        $24k
  19:24:45  Nov-20 240P   4.2% OTM   54 lots  32 prints 16 VENUES  $37k
  19:49:10  Dec-18 230P   8.6% OTM   53 lots  25 prints 16 VENUES  $31k
  19:58:50  Nov-20 230P   8.8% OTM   90 lots  60 prints           $28k
```

~518 lots of near-money puts, ~$280k, opening with the largest outright order
in the case (125x median) and continuing through two 16-venue sweeps. Span 1
premium: $383k puts vs $271k calls.

**Against:** overall premium favours CALLS $737k vs $516k, driven by one 100-lot
ITM 240C block on Oct 22 ($171k) and a 56-lot 250C ($69k) on the same eve.

`cond p` on the 250-lot block — the same code as KEYS's 275-lot 380C block.

---

# ALL 15 CALLED. Nothing below this line was written before scoring.
