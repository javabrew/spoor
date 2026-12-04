# Spoor v.1
Every number below is measured on `panel_full.csv` (123 verified M&A
announcements, 84 names collected, correct dates). Nothing is assumed.
Written 2026-10-24.

## What it is
A daily scan for unusual cheap near-money call volume, relative to the same
stock's recent past. It does NOT try to know why the grass is wet. It finds wet
grass; the news layer decides rain or irrigation.

## Universe
| rule | why |
|---|---|
| US optionable equities, spot $3–$25 | sub-$10 paid 5.79x median per name and sub-$25 2.32x, against 1.32x over $150, which also lost 43% of the time |
| cheap near-money calls must actually trade: >= 3 active sessions and >= 100 contracts in the trailing 10 | below that there is nothing to see and nothing to buy. 46 of 62 event windows passed this |
| exclude any name with earnings inside the window or within 3 days of it | costs ~20% of real deals (19 of 108 were announced within 2 days of earnings, 16 of them the SAME day) — accepted by the user for a readable list |

## Signal, computed at the close each day
Contract set: **calls**, strike/spot **1.00–1.30**, price **<= $2.00**, **<= 45 DTE**.

1. today's total volume in that set
2. the same measure for every day in the name's trailing 6 months
3. **FIRE** if today sits at or above the 99th percentile of that distribution
4. **CONFIRM** if the last 3 sessions summed exceed 4x the trailing normal day

Step 4 is the strongest thing found all day: `spike3` ranked windows at
**LR 4.36** in the top 5 of 92, against 3.4 for vol/OI and chance for
everything else. The 3-session window beat the 10-session one.

Threshold is set by FIRE RATE, not by statistics. Expect roughly 10–15
names/day at the 99th percentile across ~1,200 eligible names, 5–8 at the
99.5th, lumpy around earnings season and expiry weeks.

## Trade
| | |
|---|---|
| strike | the **nearest strike above spot**. 1st strike out: 6.1x median, 82% paid 3x, only 4% lost. Further out is not better — 6th+ strike out gave 2.7x and lost 29% |
| tenor | 30–45 DTE |
| price | <= $1.00 ideally; median winning contract cost $0.43 |
| size | small and equal, ~40 positions. $50k total is the scenario's own scale |
| order | limit at mid or better. **The spread is the dominant cost** — 10–20% round trip on a nickel-to-dime-wide $0.50 contract, paid on all 40 |

## Exit
- hold **3 sessions**
- no event and UOA has stopped -> **close**. A miss costs median −11.4% mid-to-mid
  over 3 sessions (mean +3.6%); call it −20% after spread
- event lands -> sell into the gap, best close of the next 5 sessions

Breakeven at a −20% miss cost and a 5.58x mean payoff is **4.2%**. At −50% it is
9.8%. The 3-session exit is what makes the economics work.

## What v1 cannot do, stated plainly
- **No news layer**, so the prior stays near 0.4% per name-window. At ~9%
  sensitivity that is about **one deal a month for 200–300 names read**. The
  funnel only works properly when news generates the candidates and this filter
  ranks them: LR 4.4 takes a 20% prior to 52%, and 0.4% to 1.8%.
- **No put data.** Every panel is calls only. So a directional bet cannot be told
  from a hedge, a volatility trade, or one leg of a spread.
- **No aggressor side.** Historical candles are unsigned, so "volume" may be
  someone writing calls. Live `TimeAndSale` carries `aggressor_side`, the bid and
  ask at the print, and a `spread_leg` flag — the live version can do what the
  backtest cannot.
- **It is not validated out of sample.** The one pre-registered test today failed
  (8/14, p=0.79, OI accumulation). The LR 4.36 is from in-sample tail ranking on
  data already seen and needs its own holdout.

## Known false positive to watch
AXTA's control window is the largest 3-session spike in the entire sample —
larger than any real pre-announcement window. It had earnings 11 sessions
earlier, just outside the scoring range. Every LR quoted here rests on one or
two such windows; a single extra false positive roughly halves them.

---

## 2026-10-24, same day: THE SIGNAL STEP IS WITHDRAWN

`panel_hist.csv` (68,843 rows, 82 names, median 111 sessions of prior history
per event) allowed the UOA percentile to be computed the way a live scan must -
each session against that name's own PRIOR sessions, no lookahead. Result:

    threshold   expected   observed   fired   ratio      p
          99%       3.0%       3.6%       2    1.20   0.50
          98%       5.9%       7.1%       4    1.21   0.42
          95%      14.3%      14.3%       8    1.00   0.56
          90%      27.1%      19.6%      11    0.72   0.92

A percentile threshold fires on (1 - t) of days by construction, so over 3
sessions the chance rate is 1 - t^3. **The observed rate matches it at every
threshold.** The three sessions before an announcement are not unusual for the
name. Only ACVA and RKT fired at the 99th percentile.

**AND THIS EXPLAINS THE LR 4.36 ABOVE, WHICH WAS AN ARTIFACT.** `spike3`
compared sessions 1-3 against a 17-session baseline taken from inside the same
window. Against the real history that baseline is DEPRESSED:

    mean(sessions 4-20) / mean(sessions 20-130):  median 0.63
    38 of 55 windows had a quieter 17-session baseline than their long history

So the ratio was inflated by a small denominator in two thirds of windows. The
"confirm" step in the signal section above is withdrawn, and with it the only
tape metric that had looked better than chance.

### What still stands
- the payoff side, entirely: 2.55x median per name on midcaps under $25,
  nearest strike above spot, 82% of names paying 3x at the 1st strike out
- the 3-session exit economics: a miss costs median -11.4% mid-to-mid, ~-20%
  after spread, putting breakeven at ~4%
- the universe and exclusion rules
- the architecture conclusion: news has to GENERATE the candidates. The tape
  has now failed as a finder on volume level, volume timing, vol/OI, OI growth,
  net direction, strike widening, footprint size, persistence, and finally on
  a correctly-baselined percentile.

### What v1 therefore is
Not a scanner. The payoff, strike, tenor, sizing and exit rules are measured
and usable; the entry trigger is not. Entry has to come from the news layer
until something is found that beats its own baseline.

---

## WITHDRAWAL OF THE WITHDRAWAL: panel_hist.csv is BROKEN. Do not use it.

The section above withdrew the signal step on the strength of a percentile test
run against 110 sessions of history. That test is invalid - the data could not
support it.

`collect_hist.py` builds its expiry list with `monthlies_between(lo, hi)` where
`hi = anchor + 8 days`. That generates only expiries falling INSIDE the window,
so as sessions approach the event the surviving expiries are the ones about to
expire:

    session   median DTE   max DTE        panel_full.csv for comparison
        130           44       199            session 20: median 88
         90           45       191            session 10: median 80
         30           23        94            session  3: median 59
          5            7        58            session  1: median 56
          1            1        46
          0            0        22

So the test compared 1-DTE contracts near the event against 44-DTE contracts in
the baseline. The `DTE <= 45` filter gave no protection, because the fault is the
ABSENCE of the 30-45 day contracts - the ones the strategy actually buys - not
their inclusion.

WITHDRAWN as untested, not as disproved:
  - "UOA percentile is at chance" (the 99/98/95/90 table)
  - mean(1-3)/hist = 0.29 and the per-contract 0.61
  - the claim that spike3's LR 4.36 was a short-baseline artifact. That may
    still be true - the 17-session baseline IS depressed - but it cannot be
    concluded from this panel.

STILL VALID: everything measured on `panel_full.csv`, which used
`monthlies_after(anchor, 6)` and has median DTE 56 at session 1. That covers the
payoff table, the strike-rank table, the 3-session exit economics, the tail LR
numbers, and the failed pre-registered OI test.

FIX: `monthlies_between(lo, anchor + 200)`. Re-pull is about one hour.


---

## PRICE BAND CORRECTED: $5-$150, not $3-$25

The $3-25 band in the universe table above was over-fitted to a 5-name bucket.
Head to head on `panel_full.csv`, per-name median multiple, near-money calls
<= 45 DTE:

    band             names  med mult   mean   3x+  lost  breakeven*
    $3-25               16     2.55x  3.55x   44%   25%      7.3%
    $5-100              44     2.29x  5.34x   34%   27%      4.4%
    $5-150              53     2.25x  5.79x   36%   26%      4.0%
    no cap              60     1.90x  5.58x   33%   28%      4.2%
    * a miss costs -20%, the 3-session exit after spread

$3-25 wins on median by a quarter of a turn and loses on everything else: a
third of the sample, a worse mean, and nearly double the breakeven. For a
strategy that earns from a few large winners the MEAN is what you collect.

Finer buckets show only one cut the data supports:

    $5-10        5 names   5.79x   60% paid 3x   20% lost   cost $0.30
    $10-25      11         2.32x   36%           27%        $0.46
    $25-50      12         2.41x   25%           33%        $0.55
    $50-100     16         1.72x   31%           25%        $1.65
    $100-150     9         1.86x   44%           22%        $1.37
    > $150       7         1.32x   14%           43%        $5.36

Above $150 the loss rate doubles and the median contract costs $5.36, which
breaks the cheap-contract premise outright. Between $5 and $150 the buckets are
indistinguishable at 5-16 names each.

BAND: $5-$150. Floor keeps out penny stocks, ceiling keeps contracts cheap.
`digest.py` updated.

---

## SIGNAL STEP REINSTATED: sessions 1-3 against sessions 4-20. No re-pull needed.

Earlier this file withdrew the signal step and called for a re-pull with a
six-month baseline. Both were wrong, and the check cost nothing - it was
available on `panel_full.csv` all along.

The worry was that sessions 4-20 might be systematically quiet in
pre-announcement windows but not in control windows, which would inflate
`spike3` on one side only. Measured directly:

    baseline level, pre window / ctrl window (sessions 4-20)
      median 1.09    pre higher in 22/36    sign p = 0.24

    DTE sanity                     median DTE    max
      pre   sessions 1-3                  58    191
      pre   sessions 4-20                 77    218
      ctrl  sessions 1-3                  63    190
      ctrl  sessions 4-20                 67    217

Pre and control baselines sit at the same level, so the in-window baseline
treats both sides alike. DTE coverage is sound in both - nothing like the
collapse to 1 day that broke `panel_hist.csv`. The user: "I think 4-20 is ok to
test vs 1-3." Agreed, and it is now the design.

### The number, stated with its caveats attached
`spike3` = mean(sessions 1,2,3) / mean(sessions 4-20), cheap near-money calls,
all 92 windows pooled and ranked:

    top 5    4 pre / 1 ctrl    LR 4.36
    top 8    5 pre / 3 ctrl    LR 1.82
    top 12   8 pre / 4 ctrl    LR 2.18

Honest statement: **between 2 and 4 on 92 windows.** One extra control window in
the top five halves it. And the metric was chosen after seeing the data - it has
never been through a holdout, unlike the OI thesis, which was pre-registered and
failed at 8/14.

### One thing to separate before trusting it
Contract counts rise toward the window end in both windows, but more in pre
windows: 1.67 active contracts in sessions 1-3 against 0.65 in 4-20, versus 1.33
against 0.71 for controls. So part of what `spike3` measures may be MORE STRIKES
BECOMING ACTIVE rather than more volume per strike. Those are different claims
and both are computable on `panel_full.csv`.

### What v1 is, as of now
Universe: $5-$150, tradable cheap near-money calls, no pre-earnings.
Signal: `spike3` on sessions 1-3 vs 4-20, threshold set by fire rate.
Trade: nearest strike above spot, 30-45 DTE, <= $1 where possible, ~40 equal
positions, limit at mid.
Exit: 3 sessions, close if quiet. Miss costs ~-20% after spread; breakeven ~4%.
Entry trigger is usable but UNVALIDATED out of sample.

---

## FOOTPRINT, defined per strike

    footprint = (50,000 / ask / 100) / open interest of THAT strike

Computed at the close on the contract the trade would actually buy - the
nearest strike above spot. Needs no history. Above 1.0 means $50,000 would buy
more contracts than exist in that strike.

The earlier version summed open interest across the whole band (at-the-money to
30% out) and used the band's median contract price. That understates badly: a
real buyer concentrates in one strike. AXTA's control window scored 1.06x by the
band measure and 200x per strike - 1,108 contracts into a $33 strike whose open
interest was 5. It is the one window in the sample that genuinely looks like the
scenario, and the band measure nearly hid it.

Open interest is NOT a cap on volume - market makers create contracts on demand,
which is how 1,108 lots traded against an OI of 5. So footprint measures
CONSPICUOUSNESS, not capacity. That is the right thing to measure here: the
question is whether a $50k purchase would be visible to anyone watching.
