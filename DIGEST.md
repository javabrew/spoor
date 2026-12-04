# Spoor — a digest for someone joining to help with the ML

Written 2026-11-08, updated 2026-11-10. Assumes you know options and ML, and
nothing about this project. Sections 1-9 are background and still hold.
Sections 10-12 are the current state and are what changed.

---

## 1. The question, in one sentence

**When a stock is about to make a large move, did somebody who knew trade its
options beforehand — and can we see it in the tape before the move happens?**

"Spoor" is the project name: the trace an animal leaves. We are looking for the
footprint of informed trading in options data, in the days before a price event.

---

## 2. Why options, and why this is hard

Someone with material non-public information has a reason to use options: the
leverage is enormous, and a $50k premium outlay can control a position worth
millions. So if informed trading exists anywhere, it should be visible here.

The difficulty is that **everything that looks like informed buying also looks
like something boring**:

- A huge call purchase may be a **covered call being written** by a fund that
  owns the stock. Identical on the tape, opposite meaning.
- It may be one **leg of a spread** — the other leg cancels the view.
- It may be a **tied hedge**: options bought against a simultaneous stock trade,
  delta-neutral by construction, expressing no direction at all.
- It may just be a **busy name**. Volatile stocks have busy option chains, and
  volatile stocks are the ones that gap. Most "signals" this project has found
  turned out to be measuring busyness.

Separating these is most of the work.

---

## 3. Vocabulary (use these words, they are fixed)

| term | meaning |
|---|---|
| **CASE** | the unit of observation: one `(symbol, anchor)` pair plus its option tape. One case = one feature row = one label. Say "53 cases", never "53 windows". |
| **ANCHOR** | the session the price event happened on. Price-derived: an after-close release gaps the *next* session, and that session is the anchor. Anchor is **excluded** from measurement — it contains the event. |
| **SPAN** | sessions counted *back* from the anchor. Span 1 = the session immediately before. Measurement span is typically spans 1–7. |
| **SEGMENT** | the kind of event: EARNINGS (scheduled) vs UNSCHEDULED. **Never pool them** (see §8). |
| **PRINT / ORDER / CAMPAIGN** | three different sizes. A PRINT is one row in the tape. An ORDER is every print sharing the same instant *and* contract — routers fragment one order across venues, so ~54% of prints are fragments. A CAMPAIGN is all orders in a contract on a day. **The ORDER is the thing a human decided.** |
| **CLIP** | contracts per trade = `volume / count`. Distinguishes one 500-lot from fifty 10-lots at identical volume. |
| **GAP** | the anchor session's return. The label. |
| **LEAN** | where a trade printed inside the bid-ask: `(price − mid) / (ask − mid)`. +1 = at the ask, −1 = at the bid, 0 = midpoint. |

### Labels

Five-way, by the anchor session's return:

```
  UP10      gap >= +10%
  UP_SOME   +3% to +10%
  FLAT      -3% to +3%
  DN_SOME   -10% to -3%
  DOWN10    gap <= -10%
```

Population base rates over 34,624 earnings events: UP10 11.3%, DOWN10 11.0%,
FLAT 77.7%. Up and down are **symmetric** — there is no directional skew to
exploit, and no regime effect across four years.

---

## 4. The data

Three separate streams, from two vendors. This matters because a rule can be
unevaluable if one stream is missing, and that has silently broken results here
before.

| stream | source | file | what it gives |
|---|---|---|---|
| **trades** ("the tape") | Interactive Brokers, `whatToShow="TRADES"` | `p*_ticks.csv` | every option print: time, strike, expiry, side, price, size, exchange, **condition code**, spot at the trade |
| **open interest + daily volume** | dxFeed (via tastytrade) | `oi_exact.csv` | OI and volume per contract per **day** |
| **bid/ask** | Interactive Brokers, `whatToShow="BID_ASK"` | `quotes_large.csv` | the quote prevailing *at* each order |

### Hard constraints you need to know

- **IB keeps option tick history for only ~34–49 days.** Everything must be
  collected inside that window or it is gone. This is the binding constraint on
  sample size, and it is why pools get exhausted.
- **Quotes are expensive.** `reqHistoricalTicks` returns the *last* N ticks
  before a timestamp. Asking for 1,000 BID_ASK ticks ending at the close covers
  only the final minutes of a session. The only correct method is **one request
  per order, ending at that order's own timestamp** (~11 seconds each).
- **OI is daily; an order is an instant.** If a contract sees 50 orders and OI
  rises 200, nothing says which order opened them. For 61% of large orders the
  order is <30% of the contract's day volume, so the daily OI is unattributable
  to it. This is a real ceiling on any OI-derived feature.
- **`open_interest <= 0` means MISSING, not zero.** 22% of rows. Treating it as
  zero invents enormous fake OI builds.
- **OI lags one session**: the build from day *d* is `OI(d+1) − OI(d)`.

### The condition code — the most useful field, and we only found it today

The `cond` column carries the Cboe/OPRA special condition code, which states
**leg type directly**:

```
  MULTI-LEG (exclude from any outright test):
    f  complex book / COA          g  complex electronic auction (C-AIM/C-SAM)
    i  multi-leg FLOOR trade       j  complex
       (manual, open outcry)
    h  pre-arranged option-only spread/straddle, electronic cross
    o  pre-arranged OPTIONS + STOCK package, electronic cross
    p  institutional BLOCK TIED-HEDGE, options+stock, physical floor pit
  NOT KNOWN TO BE MULTI-LEG (kept):
    '' UNKNOWN leg type, 52% of prints - the ABSENCE of a flag, not a
       statement of single-leg. See the note below.
    a  SINGLE LEG, auction (AIM/SAM) - documented
    c  customer-to-customer cross   S, b, e, k, n, v, l
  An uppercase I would be single-leg auto electronic. This tape has none -
  only lowercase i, which is the floor trade. The case matters.
```

Verified before adopting: size-matched co-occurrence in a *different* contract
at the same instant runs **3% for `a`, 64% for `f`, 75% for `g`, 42% for `i`** —
the data reproduces the documentation exactly.

**The blank code is not known to be single-leg.** It is the *absence* of a
flag — "no special condition applied" — and it is 52% of prints. The evidence is
consistent with single-leg but does not establish it: size-matched
cross-contract co-occurrence is 15% for blank against 3% for the documented
single-leg code `a`, and both climb with how busy the case is (blank 3% → 6% →
18% from quiet to busy names, `a` 0% → 1% → 4%), which is the signature of
coincidental simultaneity rather than unflagged spread legs. Among blank-coded
call prints ≥$5k it is 8%.

So **clause a is a negative test**: it excludes codes *known* to be multi-leg
and keeps everything else. "Not known to be a spread leg", never "known to be
outright". Any residual contamination sits in the blank bucket.

`h`, `o` and `p` are invisible to any option-only test, because their other leg
is **stock** or they are pre-arranged crosses. Only the flag catches them. `p`
is the dangerous one: a tied hedge is delta-neutral by construction, so it looks
like enormous conviction and expresses no view at all.

**31.8% of prints and 33.9% of all premium are multi-leg.** Before today we
inferred spread legs from a size-matching heuristic that missed 31% of them and
falsely condemned 8,726 genuine outright trades. `o` and `p` are invisible to
any option-only test because their other leg is *stock* — only the flag catches
them, and `p` in particular is a delta-neutral tied hedge that looks like
massive conviction and means nothing.

---

## 5. What we are doing today, concretely

### The detector

`detect.py`. It is **not a cross-sectional model**. It reads one case's tape,
applies a rule set clause by clause, and emits exactly one of two answers:

```
  UP10     this case contains a qualifying order -> predict a >= +10% move
  UNKNOWN  everything else. Scored as coverage, never as a miss.
```

Nothing is averaged across cases and no case is compared to another. The only
score is **precision on the fires**, always reported beside the pool's own base
rate, because precision does not transfer between samples with different base
rates — only *lift* does.

### The rule (R4), as it stands today

A case fires when it contains ONE order satisfying all of:

```
  a  OUTRIGHT   not exchange-flagged multi-leg (uses the condition code)
  b  LARGE      >= 20x that case's own median order size
  c  DOMINANT   >= 2x the largest opposing outright order in the case
  d  UNBOUNDED  a long call
  f  OPENING    OI rose in that contract
  g  SURVIVES   OI at the anchor is most of the peak built
  h  SINGLE     a large share of that contract's whole-day volume
  i  AGGRESSOR  the initiator went LONG, not short  (added today, needs quotes)
```

Clause **e** (CHEAP: premium ≤4% of spot) was **deleted today** — see §8.

Supporting rules: abstain whenever unsure (R4b); a self-raised structural
objection disqualifies rather than reduces confidence (R5); never use
premium-weighted wing ratios (R6).

### The LEAN — the one thing that disambiguates

> **Superseded 2026-11-10.** This section's pessimism about coverage was wrong.
> The "only a third of orders can be quoted" figure was a dead IB socket plus a
> cached-failure bug, not a data limit; live resolution is ~99.9% and there are
> now 6,628 signed orders. The *continuous* lean remains the right construction
> for the reason given below — most prints are inside the spread — but it is
> measured on the whole large-order population now, not a seventh of it.

Every clause above is **equally true of a buyer and a seller.** If I buy 500
calls the tape records "500 calls traded"; if I *sell* 500 calls it records
exactly the same thing. Open interest rises either way, because a new position
was created either way. Size, strike and expiry are identical. A buyer is
bullish; a seller is the opposite; **nothing in the trade record separates
them.** That is why the detector fired before down moves (22% of DN_SOME) as
often as before up moves (20% of UP10) — it was finding writers and calling
them buyers.

The lean is the fix. Every option has a bid and an ask. A trade printing **at
the ask** means the buyer paid up — the buyer was the impatient one. **At the
bid** means the seller took less — the seller was impatient.

```
  lean = (price - mid) / (ask - mid)      +1 at the ask, -1 at the bid, 0 at mid
```

It turns "500 calls traded" into "someone eagerly *bought* 500 calls" or
"someone eagerly *sold* 500 calls". Only the first is a signal.

**It is an ATTRIBUTE of an order, not a predictor.** Testing whether average
lean differs between up-cases and flat-cases pools it across every order and
destroys what it is for. It came back identical on that test (54% vs 55% above
the midpoint, p=0.902) and that null means nothing — it was the wrong question.
The right question conditions on it: *does a case containing a buy-initiated
qualifying order go up more often?* At 6 cases vs 5 that is 3/6 against 3/5,
which is no measurement at all.

Measured capability, on 39 true-aggressor orders ≥$5k:

```
  at the ask    (lean >= +0.9)   23%   clean LONG-initiated
  at the bid    (lean <= -0.9)   28%   clean SHORT-initiated
  ambiguous     (|lean| < 0.1)    5%
```

So **~51% of economically relevant orders sign cleanly** and only 5% sit on the
midpoint. Median relative spread is 13.3%, so a fill at the offer is a genuine
choice rather than a rounding artefact.

**Where it goes blind:** crosses (`c`) and price-improvement auctions (`a`) have
no aggressor — a cross is two customers pre-arranging a price. That is 19% of
qualifying orders, *the same in both arms*, and crosses are if anything smaller
than regular orders (median 30 lots vs 50). So the fear that informed size hides
in negotiated execution is not supported by the data.

It is used as an **asymmetric tie-breaker**, never a gate: `lean <= -0.9`
disqualifies (that person wrote the call), `lean >= +0.9` confirms but never
fires alone, anything else is ignored — never abstain merely for want of a
quote.

### Sample size, and why the thresholds were loosened

At 80 cases with a 26% base rate, power to detect a given lift:

```
  detector fires on   1.5x    2.0x    2.5x    3.0x
    10% of cases       17%     44%     76%     95%
    20% of cases       27%     74%     97%    100%
    30% of cases       43%     93%    100%    100%
```

**A 1.5x effect is invisible** at any realistic coverage. 2.5x and above is
reliably detectable — which is the economically relevant range anyway, since
break-even needs ~4.3x. But the detector must fire on at least 20% of cases,
and at the strict thresholds it fires on **9%**.

So R4b ("abstain whenever unsure") is in direct tension with the sample size.
Abstention is free when candidates are abundant; here the 34-day retention
window caps how many cases can ever exist, so each abstention costs power that
cannot be replaced. The thresholds were therefore **temporarily loosened**
(`R4-LOOSE`: LARGE 20x→5x, DOMINANT 2.0x→0.5x) to reach 20% coverage.

**Calibrated on coverage alone — no outcome was consulted.** Picking thresholds
to hit a fire rate is label-free; picking them to maximise hits is fitting.
Note DOMINANT at 0.5x *inverts* the clause: it no longer requires the call side
to dominate the put side, only that it not be less than half. That is a real
weakening of the thesis. The strict values must be restored before any
economic claim.

### Today's specific goal

Collect **`SCHED_PLAY80`** — 80 earnings cases (5 UP10, 16 UP_SOME, 39 FLAT,
13 DN_SOME, 7 DOWN10) — tune the detector on it, freeze the rule in writing,
then score **`SCHED_TEST156`** (10 UP10, 32 UP_SOME, 75 FLAT) exactly once.

The target is **UP = any move ≥ +3%** (UP10 + UP_SOME), which is 26% of the
playground. Targeting UP10 alone gives only 15 positives in the entire retention
window, and no split of 15 yields both a usable playground and a usable test.

---

## 6. The economics — why "a signal" isn't enough

A winning trade pays about **8.2× the premium** (95% CI 3.9–14.6). So break-even
precision is **12.2%**. Required *lift* is that divided by the pool's base rate:

| pool | base rate | lift needed |
|---|---|---|
| unscheduled, scanning everything daily | 0.66% | **18.5×** |
| scheduled, on a known report date (UP10) | 2.86% | 4.3× |
| scheduled, on a known report date (DOWN10) | 7.35% | 1.7× |

Equivalently, as a constraint on the false-positive rate: unscheduled needs
**FPR ≤ TPR/21** — silence on 98% of non-events. Our measured ratio is about
1:5 at best.

**This is why the project is now scheduled-only.** Knowing the date raises the
base rate ~4–10× and cuts the search from ~159,000 case-decisions a year to
~2,500. It also removes hindsight from the measurement span: with earnings you
know the date in advance, so the window is defined the same way in a test as in
production. Every unscheduled case was chosen knowing a gap had landed there.

---

## 7. What has been ruled out

Do not re-run these.

- **Direction from daily or 5-minute bars** — 26 separate tests, all null.
  Option dollars are a **magnitude** signal, not a directional one: both wings
  rise 1.5–1.6× before moves in *either* direction.
- **Premium-weighted wing ratios** — 46% on 13 cases, below chance. A strangle
  adds premium to both wings while expressing no view.
- **Dealer-hedge direction** — 1 of 8. Option prints *follow* stock moves 3–12×
  more than they precede them.
- **IV / IV-rank gates** — cheap options pay far more per winner (19.0× vs
  2.2×) but gating on low IV collapses recall 55%→6% and makes the break-even
  universe *worse*.
- **The "trace" (unusual-activity) measure** — a +29pt effect became −2pt once
  arms were matched on activity. It was measuring busyness.
- **Within-case ramp** (late-span activity minus early-span, which cancels the
  activity level) — null on the current pool, all four variants inside their
  permuted ceilings.

---

## 8. Methodological traps — read this part twice

This project has produced more false positives from method errors than from the
market. Every one below actually happened.

1. **Never pool scheduled and unscheduled.** The 15 cases the entire rule set
   was derived from were **12/15 earnings**, and they were then tested all day
   against a pool that was 90% unscheduled. Wrong cell throughout.

2. **Always compare against a permuted ceiling, never against 0.5 or 0.** At
   these sample sizes a freely chosen feature reaches AUC 0.56–0.70 on shuffled
   labels. The bar is what the *same* feature reaches on noise, not chance.

3. **A threshold found by sweeping is not evidence.** Every chain has a best
   cutoff. If you search nine cells and report the best, correct for it or say
   you didn't.

4. **Match the arms on activity before claiming anything.** Six separate
   "markers" in this project turned out to be proxies for how busy the name was.

5. **Never average across contracts.** Case-level ask share is 0.513 vs 0.513 —
   perfectly flat — while the same data at contract-day level separates by 18.8
   points. Averaging destroys the single-order structure the whole thesis is
   about.

6. **Post-event data builds labels, never features.** Obvious, and still caught
   twice in one hour (an AUC fell 0.733 → 0.358 when anchor-day rows were
   dropped).

7. **A relative measure can be a liquidity measure.** Dividing by a *contract's*
   baseline rewards dead contracts: a 20-lot order looks 20× unusual against a
   baseline of 1. Normalise by the **name's** liquidity instead.

8. **State the base rate beside every hit rate.** A 59% direction hit rate
   sounds good until you learn always-guess-UP scores 81% on that pool.

9. **Spot must be the spot *at the trade*.** Got this wrong five times. A
   string-comparison timezone bug once assigned the session close to 401 rows.

---

## 9. Where ML comes in, and what to be careful of

The honest position: **we are not yet at the point where ML helps.** The reason
is sample size, not model choice.

- The positive class is **31 UP10 cases**, or **50 at UP >= +3%**, in the clean
  set of 128 (2026-11-10). The sealed test half is not collected. Any model with
  more than a handful of parameters will fit noise. For reference, the measured
  rule at 19% recall and 13% false-positive rate has P(>= hits) = 0.16 — so the
  sample cannot presently distinguish a 1.5x lift from nothing.
- A hand-built rule reached AUC 0.661; 105 machine-generated features reached
  0.703 — and the top features were IV and clip size, i.e. the same two things
  the hand rule already used.
- The useful ML contributions here are probably: (a) a principled way to set
  **one** threshold without overfitting, (b) calibration, (c) honest uncertainty
  on tiny samples, (d) feature *selection* under a max-statistic correction.

If you build anything, the non-negotiables are: one row per `(symbol, anchor)`;
a permuted-label baseline reported alongside every number; segment never mixed;
and the sealed test set scored exactly once.

---

## 10. Where things are

Everything is joined into one table now, so you do not have to re-join six
sources by hand. That hand-joining caused several of the bugs in section 8.

```
  study/spoor/
    PLAYGROUND.md          the column contract - READ THIS FIRST
    CLEAN_SET.csv          128 cases, one row each. THE set.
    CLEAN_SET_open.json    the same minus 2 seal-breached cases = 126, for scoring
    playground_orders.csv  101,910 ORDERS x 53 columns, everything joined
    playground_cases.csv   181 cases x 41 columns

    build_playground.py    builds the above (run dedupe_tapes.py FIRST)
    pg_cases.py            case roll-up + a coverage/sanity audit
    clean_set.py           applies the completeness filter, prints by band
    legsplit.py            splits blank condition codes single vs multi leg
    fire_pnl.py            prices the fires on realised closes
    strangle.py            straddle P&L on the fires

    detect.py              THE DETECTOR - one case in, UP10 or UNKNOWN out
                           usage: SPOOR_LEANGATE=1 python3.12 detect.py CLEAN_SET_open.json
    RULES_v2.md            the rule set, with every deletion and why
    GLOSSARY.md            35 terms, the authoritative vocabulary
    fill_quotes_all.py     bid/ask, one request per ORDER
    collect_tns.py         dxFeed TimeAndSale forward collector (live only)
    oi_exact.py            OI + daily volume (dxFeed)
    SEALED_DO_NOT_SCORE.md why TEST156 must not be touched
```

**A CASE is `(symbol, anchor)`. An ORDER is every print sharing
`(date, ts, expiry, strike, side)`.** One row per case is the unit of
observation for any model. Never per contract, per strike or per contract-day.

Key columns: `segment` (the band), `gap`, `lean`, `aggr`, `cond`, `leg_class`,
`doi`, `conversion` (+ `conversion_ok`), `multiple` (realised payoff),
`quote_status`, `sealed`, `is_anchor`.

Three things the table encodes so you cannot get them wrong:

- **`is_anchor`** — the event session is flagged, not removed. Filter it out
  before measuring anything. Two look-ahead bugs came from panels that quietly
  contained the event day.
- **`conversion_ok`** — 900 rows had an OI build in the thousands against a
  contract-day volume of 1 lot. Source mismatch, not a build. Conversion is
  NULL below a 10-lot floor.
- **`draw` is provenance, not a class.** `PLAY80`, `TEST156` are which file a
  case was sampled from. They are not kinds of case and must never be counted
  alongside bands.

`study/themes/spoor.md` is the running lab notebook — long, chronological, and
the place to look for why any decision was made.

---

## 11. Honest state, as of 2026-11-10

**The collection problem is solved.** 128 clean cases: UP10 31, UP_SOME 19,
FLAT 60, DN_SOME 12, DOWN10 6. Clean means the tape is complete, there are >= 4
pre-anchor sessions, the gap is computable from the close series and over half
the orders are priceable. 53 of 181 were dropped on those grounds.

**The lean is now measured, not hoped for.** 6,628 signed orders (3,487 calls,
3,141 puts). The earlier worry that IB could only quote a third of orders was
wrong — it was a dead socket plus a caching bug. The live resolution rate is
~99.9%. Section 5's pessimism about lean coverage is superseded.

**R4 has had its first real test, and it is not significant.** On the 126-case
scoring pool with the lean gate on, it fires on 17 cases:

| band | cases | fired | rate |
|---|---|---|---|
| UP10 | 29 | 5 | 17% |
| UP_SOME | 19 | 4 | 21% |
| FLAT | 60 | 6 | 10% |
| DN_SOME | 12 | 1 | 8% |
| DOWN10 | 6 | 2 | 33% |

Recall 19% on UP >= +3% against 13% on everything not up — ratio 1.46x.
**P(>= hits) is 0.35 on UP10 and 0.16 pooled.** That is inside what no signal
produces. Treat it as a partial assessment, not a result.

Note what UP10 and UP_SOME agreeing (17% vs 21%) means: if the trace carries
direction but not magnitude, the two should look alike, because gap size depends
on what was already priced. Do not expect monotonicity in magnitude.

**The economics, on realised closes** — buy the call the rule names, hold
through the event, sell at the anchor close. All 17 fires: +25.5% per trade.
Out-of-sample only (13 fires, after removing four that are in the 15-case set
the rule was derived on): **+9.9%, or -1.1% with a 10% exit haircut.** Breakeven
needs the UP cases to average 1.66x with no cost, 1.95x with a 10% haircut.
They average 1.92x. It sits exactly on breakeven.

The lever is not the winners. Losing fires retained 36/67/74/90/97% of the
debit; only the gap-down fires went to ~4%. A 20% recovery floor is worth +2.7
points. **Suppressing the two DOWN10 fires is worth +31%.**

---

## 12. Why this is still a partial assessment — the part that matters for ML

**The rule can only fire, never discount.** It is constructed on long calls
only, deliberately. But a stock about to fall still produces aggressive call
buying, and the rule has no mechanism to down-weight it. The two worst trades
show the two distinct failure modes:

- **FFIV**, 450C expiring 2026-11-20 bought 2026-10-23 with spot 451.83:
  $247,640 swept **at the ask** across 17 venues, 94% of that contract's whole
  day, five sessions before the stock fell 20.6%. The call went to 0.02x. No
  aggression filter excludes this. It is a genuine informed-looking buy that was
  simply wrong.
- **ENPH**, 32.5C expiring 2026-11-20 bought 2026-10-22 with spot 31.30:
  lean 0.31, which is 5.5 cents above mid on a 35-cent spread — not a lift of
  the offer. Dies at `LEAN_MIN = 0.5`. But the best winner in the set (LH,
  4.04x) had lean 0.04, so tightening that threshold on these 17 cases is
  curve-fitting.

In **both** cases the informed money was in **puts** — 2.2x to 4.4x, sitting in
the same tape — and the construction forbids looking at it. So the false
positives in down-moving names are a cost of the UP-only design, not evidence
against the lean.

**The blank condition codes are now splittable.** 51% of prints carry no
condition code, so clause a ("outright, not a leg") was unverified on half the
tape. Calibrating on the codes that are known (multi = f,g,i,j,o,h,p; single =
a): a size-matched sibling at the same instant fires on 66.8% of true multi-leg
orders and 2.1% of true single-leg ones. Applied to the blanks, 7% look
multi-leg — 2% among the large ones that survive clause b. **16 of the 17 firing
orders have zero same-instant siblings at any size.** Limits: it catches only
simultaneous legs, and at 67% sensitivity the true multi share of large blanks
is nearer 3%. See `legsplit.py`.

**Forward data will be better than anything above.** `collect_tns.py` streams
dxFeed TimeAndSale, where every trade record carries `bid_price`, `ask_price`,
`aggressor_side` (100% populated), `spread_leg` and the OPRA condition codes.
That removes both reasons clause i abstains — the aggressor is stated rather
than inferred from the spread. It is live-only, so it improves future cases and
does nothing for the 128 in hand.

### What is next, and what is parked

Next is the **DOWN side, with its own construction — never a mirror of the call
rule.** Data is ready: 3,141 signed put orders, 5 of 6 DOWN10 cases and 8 of 12
DN_SOME have at least one. Two constraints: 18 DOWN cases against 48 UP, so it
will be weaker still on significance; and puts are dominated by protective
buying, so "large put buying present" fires nearly everywhere and measures
hedging, not conviction.

Parked by decision, not forgotten: what to do with wrong-direction fires, and
cases where an UP and a DOWN rule would both fire. A straddle on the 17 UP
fires, entered at the fire-date close and exited at the anchor close, returned
mean 1.09x / median 1.05x, profitable 5 of 10, with all of it from two cases.
Two legs is four spread crossings and 9% will not survive that.

One warning if you touch that: the naive `implied - |gap|` test says the move
beat its priced move in only 2 of 10 fires. **That test is wrong here.** These
contracts expire weeks after the anchor, so a position exited at the anchor
still holds three to four weeks of extrinsic value. Treating the exit as
intrinsic-only is exactly the bug that produced a fake +5.25% edge on a
different theme in this project. Use realised closes.
