# Spoor

Detecting informed options trading before corporate events.

The name is the hunting term: the track an animal leaves. You never see the
quarry, you read what it left in the ground. That is the method here - the
informed trade is invisible, its spoor is volume and open interest.

It also holds for the awkward case. The user's prior: in the absence of
punishment nearly everyone with inside information uses it, and because it IS
punished, a fraction spread the trade across friends and relatives to avoid
detection. **Careful quarry leaves fainter spoor, not none** - which means the
signature to look for may be breadth and persistence rather than one large
print, and which is why every peak-based metric tried so far has failed.

## Scope

**Spoor is the 5x+ trade**: detect the accumulation, buy the cheap call,
collect on the event. Not the drift trade - that is a real and separate
observation (if followers notice the same flow the option reprices before any
news, and that version has a stop, which this one does not) but it is a
different strategy and does not belong here.

## The question

Not "does informed trading happen" - take that as given. The tradeable
quantity is **P(event | anomaly)**, and it needs a denominator:

```
P(anomaly | deal)   measured, 18-91% depending on definition
P(deal | anomaly)   1.3-5.2% unfiltered - the number that matters
breakeven           entry / exit, so 0.40->2.60 needs 15.4%,
                    0.25->4.10 needs 6.1%, 0.20->5.00 needs 4.0%
```

At the entries this trade targets the bar is **2.5-6%**, against an unfiltered
base rate of 1.3-5.2%. So scoring has to deliver somewhere between **nothing
and about 4x** - not the 3-12x quoted earlier, which came from fixing on one
example payoff (0.40 -> 2.60) that the strategy does not aim at.

**The bar is `entry / exit` and it has been sitting in the data all along.**
Compute it FIRST (payoff.py); filters cannot be judged against an unknown
threshold.

A winner with no volume beforehand is not a missed trade - there was nothing
to detect. Those are excluded, and counted once as the CEILING on how many
opportunities exist. That sets trade count, not hit rate, and trade count
decides whether a working model can be told from a lucky one.

## Pipeline

```
ma_events_big.py   EDGAR full-text search -> acquisition targets
                   (DEFM14A, PREM14A, SC 14D9, SC 13E3, DEFM14C, PREM14C)
collect.py         raw option panel, sessions -5..20 around each announcement
features.py        ~25 features per (name, window), no hypothesis
model.py           fit + four breakage tests
base_rate.py       the denominator: firings per name-year with no deal
mine.py            did the volume land on the contracts that PAID?
```

## What is established

* **DXFeed serves EXPIRED option symbols** with daily volume and open
  interest. This is the enabling fact; without it none of this is possible.
* Subscriptions must be chunked (~35) or DXFeed rejects them outright.
* **Strike grids must come from each name's live chain.** Guessing spacing
  from price level requests symbols that do not exist and returns empty,
  which reads as "no activity" - it silently zeroed a third of the first
  sample.
* Controls must use the price AT the control date, not the pre-event price.
* Base rate: 2.8 firings per name-year on an absolute filter.

## What is NOT established

Everything else. Every apparent signal so far has been one stock:

```
cheap-contract volume ratio, winners vs losers      3.1x
same, excluding ROKU                                1.3x
```

ROKU supplies 12 of 54 winners and carries the effect. At n=42/40 the
remainder is not distinguishable from noise.

## Known traps, all of which produced a confident wrong answer first

1. **Conditioning on known events** proves nothing tradeable - you cannot
   condition on the event at the time.
2. **Absolute thresholds are liquidity filters.** $50K notional cannot fire
   on a thin name where 300 contracts against a usual 25 IS the signal.
3. **Relative thresholds are hypersensitive** the other way - when normal is
   2 contracts a day, one 50-lot is 25x.
4. **One example payoff is not the bar.** Breakeven is entry/exit and moves
   from 15.4% to 4.0% across plausible entries.
5. **The unfiltered base rate is not the achievable hit rate.** It is the
   floor before any selection.
6. **Penny stocks and SPACs** pollute every event list built from filings.
7. **Market-wide days** (2025-04-09 tariff rally) are not idiosyncratic
   events.

## Next

* Finish the 228-target price fetch; count how many delisted names drop out.
* Delisted targets are NOT lost - the options survive in DXFeed, and the
  announcement can be dated from the day the whole chain repriced.
* Grow further with 13D filings, which reuse the same EDGAR path.
* Fit on 2021-2025, test on 2026. Never a random split.

## Data cache - DO NOT RE-FETCH

Everything pulled from tastytrade on 2026-10-23 is in `study/spoor/data/`.
Roughly 50,000 option-symbol candle subscriptions went into it, plus ~250
option chains and ~450 price histories. That is a heavy load on a retail data
entitlement, and the tastytrade account is the **daughter's**. Re-running the
collectors is not free and should not be done casually.

```
hist_big.json          633 names, daily closes 2022-12 to 2026-10
ma_px_big.json         199 M&A targets, daily closes from 2021-06
ma_targets_clean.json  228 acquisition targets from EDGAR, SPACs removed
ma_events.json         116 dated announcements (largest one-day gap)
earn_events.json       153 earnings gaps - the falsification control
strike_conv.json       ~250 names' REAL strike spacing, learned from live chains
panel_ma.csv           29,890 rows, 92 names, both windows
```

`strike_conv.json` is the one to protect. Without it every option symbol is a
guess, and guessing returns empty for names whose grid does not match - which
reads as "no activity" and silently zeroed a third of the first sample.

DXFeed limits: chunk candle subscriptions to ~35 or it rejects them outright,
and it emits no candle at all on a day a contract did not trade.

## Validated finding (2026-10-23)

Before takeovers, options volume shifts OUT of the money. Total volume does not
change.

```
                    pre     ctrl    ratio    paired sign test
share_itm          0.04     0.17     0.26    17/74   p=0.000
share_otm20        0.35     0.17     2.04    48/74   p=0.014
mny_vw             1.16     1.09     1.06    52/74   p=0.001
vol_total         3,421    3,306     1.03    37/74   p=1.000  <- flat
vol_peak_day      1,004      864     1.16    37/74   p=1.000  <- flat
```

Out of sample, 30 unseen 2026 deals: share_itm lower in 24/30 (p=0.001),
share_otm20 higher in 21/30, mny_vw higher in 21/30.

Paired so no single name can carry it - pooled rows made ROKU 23% of the data
and it drove every earlier result. The stock drift runs AGAINST the finding
(+0.30% pre vs -1.02% ctrl), so the moneyness shift is understated.

Shape: flat across all 20 sessions, no build-up. Concentrated in the tails -
deep ITM share collapses to a quarter, >60% OTM rises 12x from a 0.2% base.

================================================================================
2026-10-24  THE FINDING ABOVE IS SUPERSEDED. Read this before acting on it.
================================================================================

The shift described above was measured on every contract collected - deep ITM
through far OTM, every listed expiry. Narrowing to the contracts the strategy
would actually buy destroys most of it.

  NARROWING   moneyness >= 1.05, nearest 2 listed expiries  (mine_short.py)
  MATCHING    compare inside each DTE bucket, one vote per name (dte_matched.py)

                          as reported above    narrowed + DTE-matched
  share_mny_1.3+          2.79x,  p=0.043      35/61,  p=0.31   chance
  vol_total               1.57x,  p=0.023      34/61,  p=0.44   chance
  mny_vw                  1.09 -> 1.16         43/61, +0.030, p=0.002  SURVIVES

Why it collapsed: the headline was two effects stacked. The ITM leg collapsing
(contracts this trade never buys) and flow moving to the front expiry. A nearer
expiry is cheaper, further OTM for the same premium, and trades more - so the
OTM-share and volume rows come along for free and carry no information.

What survives is one metric, +0.030 of moneyness. share_mny_1.3+ and 1.5+ are
both dead, so the effect sits near the money and NOT in the 5x tickets.

NO 20-to-0 DYNAMICS, checked per name and not only pooled (dynamics.py).
Concentration on each window's biggest day: pre spikier in 47 of 87, chance 43.
The pre peak day sits FURTHER from the announcement than the control peak -
41% of pre peaks in the last 5 sessions against 47% of control peaks. Both
slope metrics at chance.

THE BAYES ARITHMETIC. mny_vw >= 1.35 gives LR+ 3.0 while keeping 10% of real
pre-windows. Raw-level AUC is 0.598 - and raw level is all that exists live,
because a name's counterfactual control window is unobservable.

    prior   0.4%    5%     20%    40%
    post    1.2%   13.6%  42.9%  66.7%

A universe-wide scan runs at the 0.4% prior and is hopeless. The same signal at
a 20% prior - 13D filed, strategic review, banker hired, press reporting
interest - returns 43%, which clears the breakeven on a 5x payoff several times
over.

SO SPOOR INVERTS. Not "scan everything and let the tape find the deal" but
"narrow the pool by other means, then use the tape to confirm."

BEST REMAINING SHOT, untested: mid and microcaps. All 61 paired names were
liquid enough to have a fetchable option grid. Open-interest builds are also
untested in the narrowed cut.

--------------------------------------------------------------------------------
2026-10-24 (later)  CORRECTION: "not in the 5x tickets" was WRONG.
--------------------------------------------------------------------------------

That line confused two things. "Near the money" describes where the DETECTOR
works. It does not constrain what you buy - the signal flags a name-window, not
a contract. And just-OTM short-dated is the BEST payoff band in the panel.

per_name.py - one row per takeover, moneyness 1.05-1.25, DTE <= 30, entry =
close session 1, exit = best of the next 5 closes:

  57 of 86 takeovers had a tradeable contract in the band
  median of the per-name medians        6.7x
  names whose median contract paid 5x+  38/57   67%
  names whose median contract lost       5/57    9%
  paired: pre beat its own control      30/31   median 9.8x vs 0.77x

WHAT YOU PAY sorts outcomes harder than which strike:

  median entry   names  med mult   >=5x   lost
  <= 0.25           22      7.0x    73%     9%
  0.25-0.60         15      7.6x    87%     0%     <-- the band
  0.60-1.20          9      9.8x    56%    33%
  > 1.20            11      3.8x    27%    18%

Spot $10-25 was the best price level: 79% of names 5x+, none lost.

TWO BUGS FOUND AND FIXED HERE:
 1. A contract with no post-event print was scored ZERO. Wrong - MKTX gapped
    +29% and its calls merely stopped printing, so a 5-15% OTM strike was deep
    ITM and exercisable. Now floored at INTRINSIC against the post-event spot.
    MKTX went 0.0x -> 20.5x. 9 of 117 contracts were affected.
 2. The control leg has 18% dropout against 8% for pre windows, so dropping
    silent contracts biased the no-deal leg upward.

THE REMAINING FAILURES ARE GENUINE AND INFORMATIVE. ROG (+9% gap), TASK (+15%),
APTV (+8%) paid nothing because THE DEAL PREMIUM WAS SMALLER THAN THE STRIKE
DISTANCE. Median gap across the sample is 24%, so a 1.05-1.15 strike is almost
always covered and a 1.25 strike needs a 25%+ premium. SUNS is the one suspect
row - the stock FELL 7% on its announcement date.

ALL OF THE ABOVE IS CONDITIONAL ON A DEAL LANDING. It is the payoff side. The
detection side is still LR+ 3.0, and the no-deal leg is still unpriced on a
fair sample.

--------------------------------------------------------------------------------
2026-10-24 (later still)  BAND-WIDTH ERROR, and the detection band stays WIDE.
--------------------------------------------------------------------------------

TWO CORRECTIONS FROM THE USER, both right:

 1. "we are not trading, remember?" - Claude wrote "my recommendation is 6-15%
    out". That is a trade selection and the project is at the pattern-finding
    stage. Narrowing the band before the pattern is found discards the signal.
 2. "I meant much wider than 0-3" - the moneyness bands in the sweep had
    DIFFERENT WIDTHS. 0-3% out is 3 points wide, 6-15% is 9, 20-35% is 15,
    35-70% is 35. A wider band collects more contracts per name, so the
    per-name medians were never comparable and the "best band" was partly a
    width artifact.

FIX: rank the strikes (by_strike_rank.py). Every rank is exactly one strike
wide for every name, whatever that name's spacing. It is also the only unit
that exists on a real chain.

  strike             names  med % out  cost  med mult  >=5x  >=3x  lost   ctrl
  1st strike IN         32       -3%   1.98      3.2x   12%   53%    6%  1.08x
  1st strike OUT        80        8%   0.49      6.1x   65%   82%    4%  0.90x
  2nd strike OUT        64       20%   0.40      6.0x   55%   70%   12%  0.55x
  3rd strike OUT        42       25%   0.34      8.4x   62%   71%   12%  0.78x
  4th strike OUT        34       32%   0.28      7.3x   56%   62%   12%  0.42x
  5th strike OUT        23       39%   0.16      6.0x   61%   78%    9%  0.67x
  6th+ strike OUT       66       38%   0.11      2.7x   27%   48%   29%  0.26x

The 1st strike out covers the most names (80), has the lowest loss rate of any
OTM rank (4%) and the highest 3x rate (82%). The 6th+ row is a residual bucket,
not one strike wide. Every rank LOSES in a control window, and the far ranks
lose most - 0.26x at 6th+.

DETECTION ON THE WIDE BAND beats the narrow cut Claude had been using:

  band                    mny_vw        share_upper_half   n_contracts
  0-20% out  (wide)    38/55  p=0.006   35/55  p=0.058   24/55  p=0.42
  2-15% out            31/45  p=0.016   30/45  p=0.036   15/45  p=0.036
  2% in - 25% out      41/62  p=0.015   38/62  p=0.098   21/62  p=0.015
  5-25% out (earlier)  35/57  p=0.111   34/57  p=0.185   24/57  p=0.29

mny_vw holds on three of four bands and is STRONGEST on the widest near-money
band. Widening helped - a second reason not to narrow.

NEW AND UNCHECKED: n_contracts is LOWER before the event (15/45 and 21/62,
p=0.036 and 0.015). Fewer distinct strikes traded. That is the right direction
for an informed-trading story - flow concentrating rather than spreading - but
it may be mechanical, since volume piling into one strike leaves fewer others
printing at all. Not yet tested.

================================================================================
2026-10-24  THE DYNAMICS ARE ONE DAY. And the signal is not deal-specific.
================================================================================

The user asked three times for the dynamics 20 -> 0 rather than aggregates.
Every aggregate came back flat. Here is why: the whole effect is session 1.

SHARE OF EACH NAME'S WINDOW VOLUME BY SESSION, 0-15% out, frozen contract set,
two nearest expiries alive at the event (track2.py):

  sess   20  19  18  17  16  15  14  13  12  11  10   9   8   7   6   5   4   3   2   1
  pre   3.1 3.2 2.7 3.4 4.2 2.3 4.5 5.9 4.8 3.1 4.1 6.6 4.0 5.2 5.5 4.0 4.3 3.7 7.8 17.6
  ctrl  3.9 3.6 3.2 4.8 2.0 5.0 3.8 6.3 7.6 7.8 6.5 6.2 6.3 6.0 2.5 4.0 2.9 6.2 5.6  5.9
                                                                        (5.0 = flat)

Sessions 20 through 3 are indistinguishable from the control. One day out of
twenty cannot move a 20-day average, which is exactly why 'flat' kept coming up.

THE STOCK WAS NOT MOVING. Median session-1 stock move -0.80%, and -1.46% over
the last five sessions, while band option volume ran 2.5x a normal day against
0.5x in controls. So this is not a price run-up being front-run, which also
matches the earlier run-up AUC of 0.514.

TEST, one-sample against each window's OWN average active day (pairing against
the control costs two thirds of the sample because controls often have NO
trading in this band at all):

  pre    19/31 above their own average day   median ratio 1.64   75th 3.98
  ctrl    7/43                               median ratio 0.21   75th 0.67
  Fisher exact p = 0.00015   AUC 0.733   permutation p = 0.0003 (20k shuffles)

  threshold            sens   FPR   LR+      0.4%     5%    20%    40%
  mny_vw >= 1.35       0.10  0.03  2.97      1.2%  13.5%  42.6%  66.4%
  session-1 > 1x avg   0.61  0.16  3.76      1.5%  16.5%  48.5%  71.5%
  session-1 > 2x avg   0.48  0.09  5.20      2.0%  21.5%  56.5%  77.6%
  session-1 > 3x avg   0.42  0.05  8.91      3.5%  31.9%  69.0%  85.6%

LR 9 against LR 3 for the 20-day aggregate, AND it keeps 42% of real windows
instead of 10%. Both numbers improved at once.

>>> BUT IT IS NOT DEAL-SPECIFIC. EARNINGS FIRE IT HARDER. <<<

Same test on panel_earn.csv (232,154 rows, cached):

  dataset                 names   sess1 > own avg   med ratio   75th
  M&A  pre-announcement      31       19/31  61%        1.64   3.98
  M&A  control               43        7/43  16%        0.21   0.67
  EARNINGS pre              118      96/118  81%        3.10   5.81
  EARNINGS control          135       42/135 31%        0.44   1.15

So the signal says "AN EVENT IS IMMINENT", not "a deal is imminent". That is
the user's own framing - "if our candidates behave like earnings then some
UNKNOWN event is brewing" - but it reframes the measurement completely.

THE CONTROL WAS THE WRONG CONTROL. 'ctrl' is a quiet window 120 days earlier.
The pre window ends the day before a major announcement. ANY event-imminence
detector separates those two. Live, the comparison is not spike-vs-quiet, it is
THIS spike against every other reason a name spikes: earnings, FDA dates,
investor days, index events, noise.

WHAT THAT CHANGES, concretely:
 1. LR 9 is overstated for live use. Unknown by how much.
 2. Earnings dates are PUBLIC, so excluding names about to report is free and
    removes the largest confound. Not yet done - earn_events.json covers a
    different name set and overlaps the M&A list in only 4 names, so earnings
    dates for the 92 M&A names still have to be fetched.
 3. NEXT TEST, free and cached: among windows that DID spike on session 1, what
    separates an M&A spike from an earnings spike? Both panels are on disk. If
    nothing separates them, Spoor needs the pre-narrowed pool to supply the
    prior and the tape only confirms timing.

================================================================================
2026-10-24  THE PANEL'S EVENT DATES WERE WRONG. ALL OPTION RESULTS ABOVE ARE VOID.
================================================================================

The user asked "we are still looking at acquired companies, right?" The companies
were right - all 92 are real acquisition targets, ROKU included. THE DATES WERE
NOT. They were found by scanning each name's price history for its biggest gap,
and for roughly half the sample that gap is an earnings reaction.

Three independent checks agree:
  - 42 of 92 event dates fall within 2 days of an 8-K item 2.02 (earnings)
  - only 29 of 92 sit in a plausible window before a merger proxy
  - matching against announcements found properly (below), only 16 of the 92
    were dated within 5 days of the truth

This is why the earnings panel showed the session-1 spike HARDER than the M&A
panel: for half the M&A names the "event" WAS earnings. Everything measured on
this panel - the session-1 spike, mny_vw, the payoff multiples, the strike-rank
table - is void. Not wrong in direction necessarily, just not evidence.

WHAT FINALLY WORKED (deals.py), after SEC form archaeology resolved only 26 of
92 because a target's "first merger filing" is often from an older unrelated
deal and the item-1.01 chain breaks:

    AN EARNINGS GAP REVERTS. A TAKEOVER GAP DOES NOT.

After a cash acquisition the stock pins near the offer and its volatility
collapses - it stops being a stock and becomes a bond with a closing date.
So an announcement is A GAP FOLLOWED BY STILLNESS:

    gap    >= 8% in one session
    pinned  every close in the next 30 sessions within +/-10% of the gap close
    quiet   realised vol after < 50% of the 20 sessions before

199 target names on disk -> 50 announcements, needing no filings and no API.
LXP (+405%) is the known reverse-split artifact and must be dropped. Vol ratios
above ~0.4 are the weak ones (ROKU at 2026-06-12, VSAT, TXMD, LNSR, MIRA, SMC).

26 of the 50 are in the old panel, 24 real deals were missing from it entirely.

WRONG TURNS ON THE WAY, so they are not repeated:
 - DEFA14A and 425 are routine annual-meeting proxy material, NOT merger forms.
   Including them put "first merger filing" at 2002 for LE.
 - hist_big.json is the 633-name S&P universe and does NOT contain the targets.
   Target prices are in ma_px_big.json. Using the wrong file made the gap check
   return None for 82 of 92, which a bad error message reported as "no item
   1.01" - the candidates had been found all along.
 - classify.py tried to separate targets from acquirers via Form 25/15
   deregistration and produced nonsense (10 "targets", with ROKU and LNTH
   miscategorised). Deleted from use. Do not revive it.

NEXT, and it needs the DXFeed pull through tastytrade - the user's call:
re-collect the option panel around the 50 CORRECT dates, then redo the dynamics
and the mine. Nothing before that re-collection is worth re-reading.

================================================================================
2026-10-24  THE THESIS TEST, on a correctly dated panel. panel_v2.csv
================================================================================

THESIS (the user's, stated after reading the 11 clean names by hand):
  "Before an acquisition, near-money call open interest rises by a large
   multiple off a small base while the stock does nothing."

PANEL: 52 verified announcement dates -> 40 collectable -> panel_v2.csv, 15,435
rows, 39 names, 37 with both windows. Session 0 sits on the verified date for
39 of 39. Control at 364 calendar days back = 52 weeks = 4 quarters, so it is at
the SAME point in the earnings cycle (120 days put it mid-quarter, which is what
made 48% of pre-windows earnings-adjacent against 3% of controls).

12 names uncollectable: DXFeed serves expired OPTIONS but not delisted
EQUITIES, so the mega-caps that have since closed have no spot series
(K DAY VRNT EA HOLX EXAS CWAN WBD), and four have no chain at all
(DFS ANSS MRO USM). The survivors are mostly mid-caps - which is where the
thesis predicts the effect lives.

MEASUREMENT: summed open interest over a contract set FIXED at session 20 by
strike (0-15% out) whose expiry survives to the event. Smoothed ratio
(end+10)/(base+10). Each contract back-filled with its earliest observed OI and
forward-filled after, because OI exists whether or not the contract trades.

RESULT
  Part 1  multiple        pre 1.84x  ctrl 1.26x   11/15   p=0.12
  Part 2  base <= median  pre 3.91x  ctrl 1.19x    6/8    <-- the effect is HERE
          base >  median  pre 1.65x  ctrl 1.54x    5/7
  Part 3  stock move <=5% pre 5.10x  ctrl 1.37x    2/4    UNTESTABLE, n=4
          stock move > 5% pre 1.84x  ctrl 1.26x    9/11   p=0.065
  Shape   pre  1.44 1.54 1.55 1.55 1.59 1.60 1.84 1.87 1.93 2.01   (sess 10->1)
          ctrl 1.21 1.29 1.37 1.37 1.38 1.41 1.44 1.44 1.51 1.26

VERDICT: direction confirmed, magnitude confirmed, significance NOT reached.
The "small base" clause is the strongest part - where starting OI is small the
pre window builds 3.9x against a control that does not move; where starting OI
is large pre and control are indistinguishable. ATKR is the cleanest single
case: base of 6 contracts -> 68.7x, its own control 1.2x off a base of 1,196.

The "while the stock does nothing" clause COULD NOT BE TESTED. Only 4 of 15
names had a stock move under 5%. In this corrected sample 11 of 15 moved more
than 5% before the announcement, and the significance sits in that group - the
opposite of what the four hand-read names suggested.

TWO MEASUREMENT TRAPS FOUND AND FIXED HERE:
 1. base OI of 0 made (end/max(base,1)) collapse into "whichever contract ended
    with the most OI" - a control window read 10,373x. Smoothing fixes it.
 2. indexing the path to whatever had a row at session 20 counted a
    not-yet-traded contract as zero at the start. CZR read 190x and the control
    median then rose FASTER than pre, appearing to refute the thesis. Back-fill
    fixes it and the result reverses. Flagged because a fix that flips a
    conclusion deserves suspicion - but the old denominator was provably broken
    and the new one is the defensible one.

THE DYNAMICS ARE NOT INDEPENDENT EVIDENCE. path(1) and the Part-1 multiple are
the same number (median relative difference 0.1%). One p-value governs the whole
result: 0.12 to 0.18.

THE BINDING CONSTRAINT IS SAMPLE SIZE: 15 of 37 names usable, the rest having no
near-money call with two sessions of data. And the tension to resolve next: the
small-base result points at thin option markets, which is exactly where the data
runs out.

================================================================================
2026-10-24  OUT-OF-SAMPLE RESULT: THE OI THESIS IS NOT SUPPORTED.
================================================================================
Test pre-registered in PREREGISTERED.md before panel_full.csv was collected.
panel_full.csv: 27,707 rows, 84 names, 75 with both windows (123 clean events,
90 collectable, 33 with no listed options or no price series).

PRIMARY, unseen names only:   pre > ctrl in 8/14   p=0.79   NOT SUPPORTED
  pre median 1.74x   ctrl median 1.49x
SEEN set, for comparison:     pre > ctrl in 11/15  p=0.12   pre 1.84x ctrl 1.26x

Clause 2 (small base) held directionally: base <= median ratio 1.26,
base > median ratio 0.85. Weak, and it cannot rescue a failed primary - the
pre-registration says so explicitly.
Clause 3 (stock flat) UNTESTED: only 5 unseen names moved less than 5%.

WHY THIS IS THE CLASSIC SIGNATURE OF A FITTED HYPOTHESIS: strong in the 15
names used to form it, absent in the 14 that were not. The thesis was built by
reading four names by hand (OGN ATKR DV MKTX), and ATKR's 68x off a base of 6
did most of the persuading. Out of sample the equivalent cases are TEL (ctrl
27.6x) and TKO (ctrl 11.7x) - big multiples off small bases in the CONTROL
window, which is what a small denominator does whether or not a deal follows.

POWER IS THE HONEST CAVEAT, NOT AN ESCAPE: only 14 of 54 unseen names with both
windows had a usable near-money contract set. The rest have no near-money call
with two sessions of data. A third of the auto-dated events also gap under 3%,
where a leaked deal and a wrong date (an item-1.01 credit facility) cannot be
told apart. Both reduce power; neither makes 8/14 into evidence.

ASSETS KEPT: events_final.json (123 dated events), data/filings.json (all 228
targets' SEC filings), panel_full.csv, PREREGISTERED.md, seen.json.
