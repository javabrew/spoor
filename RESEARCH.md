# Research pass — the lenses, fixed
One pass per name that fires. Same questions, same order, every time, with a
recorded verdict. Consistency is the point: a year of reading only becomes data
if the questions do not drift.

## Why this matters more than the signal
Measured 2026-10-25: at 9 fires/day the hit rate is 0.16% and breakeven paying
the spread needs 1.14%. Mechanical exclusions supply ~2x enrichment. **Research
has to supply the other 3-4x** by discarding ~86% of fires while keeping most of
the catches — and every 10 points of catches given up costs only ~1.5 points of
extra discard, so DISCARD AGGRESSIVELY.

## The lenses
1. **What do they do, and who would buy them.** Plausible acquirers by name, not
   "someone might". If no specific buyer comes to mind in 60 seconds, that is a
   discard.
2. **De-rated?** Price against its own 52-week and 3-year range, and against the
   sector. A company trading far below its own history is cheap for the buyer and
   its board is more willing to sell. Not a tell on its own — most de-rated
   companies never get bought — but it moves a name up.
3. **Press or filings on a process.** "Exploring strategic alternatives",
   "working with advisers", "has attracted interest", a prior rejected bid.
   MEASURED 2026-10-25: companies announcing a strategic review in an 8-K were
   acquired within 12 months **31% of the time** (n=249; 20% on the stricter
   merger-filing-only test). That is a 2.44% prior in a 20-session window against
   a 0.40% base rate — six times better.
   BUT only **9% of our 123 verified deals** had announced a review beforehand,
   median lead time 260 days. So this is a POWERFUL FLAG ON A RARE SUBSET, not a
   universe. Claude initially argued the architecture should invert and build the
   universe from this pool; the user pushed back and was right — prior x coverage
   is 0.22% for the pool against 0.40% for scanning everything. Scan generously,
   then filter.
   When a name fires AND has an open strategic review, that is the highest-
   conviction combination available.
4. **Employee forums.** Glassdoor, Blind. Hiring freezes, spending stopped,
   consultants on site, people told not to discuss something, sudden layoffs.
   This is the leak channel that predates every filing.
5. **Ownership.** A PE sponsor past its hold period, an activist, a founder or
   family holder of retirement age, a concentrated block.
6. **Sector consolidation.** Comparable deals in the last 12 months. Buyers move
   in waves and boards re-price after a neighbour sells.
7. **Short side only — customer concentration.** From the 10-K: a single customer
   above ~20% of revenue. The loss of that customer halves the stock, and the
   people who decide sit at the CUSTOMER, unsurveilled and unconnected to the
   ticker.

## What gets recorded, per name, per day
    sym, date, scan score (spike3, vol/OI, footprint), flags
    verdict:  BUY | WATCH | DISCARD
    lens that decided it (1-7)
    one line of reasoning
    plausible acquirer, if any

## The rule that makes it measurable
Record a verdict on EVERY name that fires, including the ones discarded in five
seconds. When a deal is announced, look up what we said about that name on each
of the prior ten days. Over a year this gives each lens a measured catch-cost —
the same way earnings is already measured at 20% and "deal already public" at 0%.

Without the discards recorded, the post-mortem is guesswork and the year is lost.

---

## Conventional wisdom, scored against what we measured

Popular "signs a company is about to be acquired" lists (Motley Fool, Camden
Kelly, Hacker News threads, Quora) converge on the same handful of claims.
Several are already settled here, so they should not be re-tested.

### DISPROVED on our data — do not use
- **"A well-documented run-up in the share price in the days and weeks before
  announcement."** Measured: AUC 0.514 on 123 verified deals. Chance. The stock
  does NOT run up. This is the single most repeated claim in the genre and it is
  wrong, at least for 2023-2026 midcaps.
- **Board and officer changes 6-12 months ahead.** Measured: 8-K item 5.02,
  124 filings in the 365 days before versus 124 in the same window a year
  earlier. Exactly null.
- **Layoffs as a warning.** Measured: 1 of 111 targets filed an item 2.05
  beforehand; six names hand-checked; Castlight's cuts FOLLOWED losing Walmart.
  Distress causes both the layoffs and the sale — common cause, not sequence.

### CONFIRMED and quantified
- **"Exploring financial options / strategic alternatives is corporatespeak for
  shopping the business."** Measured: 31% acquired within 12 months (n=249),
  20% on the stricter merger-filing test. A 2.44% prior in a 20-session window
  against a 0.40% base rate. But it precedes only 9% of deals, median lead time
  260 days — a strong flag on a rare subset, not a universe.

### UNTESTED and worth adding to lens 4 (employee forums)
These are the observations an employee makes that never reach a filing, and they
are the leak channel this project cares about:
- **hiring freeze** — buyers want low overhead, so hiring stops. Job-posting
  counts are public and countable, and this is the most promising untested
  signal in the genre.
- **projects killed, especially near launch** — managers stop advancing work
- **CEO suddenly less visible**, frequent closed-door and off-site meetings,
  unusual secrecy from a normally open management team
- ~~**assets being sold off** that would not fit a merged company~~ — TESTED
  2026-10-25 and DISPROVED. 8-K item 2.01 dispositions: 15 filings in the 365
  days before an announcement against 20 in the control windows, p=0.50.
  Item 1.01 looked strongly elevated (313 vs 191, p<0.0001) but that is the
  MERGER AGREEMENT ITSELF — excluding the final 60 days the ratio falls to 1.04,
  p=0.49. A clean artifact, now identified.

### Fundamental, for lens 1
- **dominance of a niche a larger rival cannot cheaply replicate** — the reason
  a specific buyer exists, which is what lens 1 is asking for.
