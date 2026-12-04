# DATA CLEANING, 2026-11-08

*The user: "Clean the data first, throw away bad data"*

## 1. DUPLICATE PRINTS — 11,135 removed (7.9%)

```
  file                  rows in  rows out  dropped     premium in    premium out
  ticks_set.csv            8216      7411      805     35,950,660     33,866,822
  batch1_ticks.csv         1536      1479       57      1,934,052      1,899,903
  p1_ticks.csv            57982     52788     5194    147,855,515    139,559,265
  p2_ticks.csv            44660     41706     2954     54,307,850     51,631,851
  p3_ticks.csv            11717     10835      882     30,699,933     29,184,949
  p4_ticks.csv            17572     16329     1243     46,198,971     42,885,534
                                             11135    $316.9M  ->  $299.0M
```

Key: (sym, anchor, ts, expiry, strike, side, price, size, exch, cond).
**ALL duplicates are WITHIN a single file** - zero across files, and no case
appears in two tape files, which rules out double-collection. The cause is IB
`reqHistoricalTicks` paging, which returns overlapping batches between
successive requests. One key appeared 35 times.

**WHY IT MATTERED.** Both frozen specs threshold on PREMIUM ($5,000 and
$100,000) and premium is SUMMED per order, so a duplicated print inflates the
order and can manufacture a fire. BAND's 55C went from $67,410 to **$23,030** -
a 66% cut. HRI's 140C from $140,649 to $134,829. **Every premium-threshold
result produced before this cleaning was computed on inflated inputs.**

Conservative by choice: two genuinely distinct trades could share all ten
fields. Collapsing them understates volume slightly; keeping paging artifacts
overstates it by 7.9%. Understating is the safer error for a threshold rule.

Outputs `*_clean.csv`. Originals preserved in the scratchpad `preclean/`.
**All analysis must now read the _clean files.**

## 2. EXCLUDE.json — 42 cases flagged, 5 of them HARD

HARD (bad data, discard everywhere):
```
  AAT  2026-10-23  NO_TICKS   chain probed 2 expiries, zero trades
  RNST 2026-10-28  NO_TICKS   same
  SUPN 2026-10-30  NO_TICKS   same
  WMG  2026-10-15  TRUNCATED  clean tape holds 6 of 14 chain ticks (43%)
  ZTS  2026-10-16  TRUNCATED  clean tape holds 2,664 of 5,638 ticks (47%)
```
ZTS appeared in this session's marks analysis on half a tape.

SOFT (usable, but not for the measure named):
```
  THIN_SPAN      36 cases, <4 pre-anchor printing sessions. Fine for a
                 single-order test; CANNOT support a late/early ramp.
  SEAL_BREACHED   2 cases, AXGN and KNSA - in SCHED_TEST156 but collected and
                 measured. May not be used to SCORE a frozen spec.
```

## 3. CHECKED AND CLEAN

- **impossible values: essentially none.** 1 row of 141,631 with a missing spot,
  zero with price<=0, size<=0 or prem<=0.
- **zero anchor leaks.** No row sits on or after its anchor session; the
  collectors respect the span.
- **OI<=0 on 8.0% of oi_exact and 11.4% of oi15** - already treated as MISSING
  in every script, never as zero (oi-zeros-are-missing).
- **22 cases "missing an expiry" are BENIGN** - their tick ratios are 0.90-1.00,
  so the absent expiry simply had no trades. Not excluded.

## 4. A COLLECTOR DEFECT FOUND, NOT YET FIXED

`collect_f*.py` builds its resume set from ANY row bearing a (sym, anchor):

```python
    for r in csv.DictReader(open(OUT)): done.add((r["sym"], r["anchor"]))
    if (sym, anch) in done: print("skip"); continue
```

So a case the watchdog kills mid-collection is marked DONE and is never
completed. That is how WMG and ZTS ended at 43% and 47%. The fix is to compare
against the chain's expiry count before skipping, but changing the collector
mid-run would disturb the 4 live processes, so it is recorded rather than done.

## 5. WHAT IS NOT CLEANED

`oi_exact.csv` covers only 16 of 55 PLAY80 cases with tape, so 39 cases have a
tape and no closes and CANNOT BE PRICED. That is missing data, not bad data -
it needs the dxFeed OI/close pull, which is a separate job from tick collection.

---

# A SECOND DESTRUCTIVE-WRITE BUG, 2026-11-08 — `fill_quotes_all.py`

The script opened `quotes_large.csv` with `"w"` and wrote only the rows in the
current run's work set. Two consequences, the second found the hard way.

**1. Running with a premium floor discarded every quote below it.** Patched to
write back out-of-scope rows first. 4,679 rows were at risk.

**2. That patch was ALSO wrong, and killing the job lost quotes.** It preserved
rows OUTSIDE the scope and left IN-SCOPE rows to the main loop - so a kill
before the loop reached them destroyed them. Two restarts while lowering the
floor from 25K to 15K to 10K shed the file from 4,915 to 4,649 rows and dropped
PLAY80 candidate coverage from 37/103 to 11/103 before it was noticed.

**The fix: write back EVERY already-resolved row before starting, and have the
main loop skip anything already written.** A kill can then only lose work in
progress, never work completed.

Recovered by merging five backup copies, preferring resolved rows on key
collision: **5,006 rows restored - 1,604 RESOLVED and 3,402 NO_QUOTE records.**
Keeping the NO_QUOTE rows matters: they stop the next run refetching thousands
of known failures.

## AND THE NUMBER THAT CAME OUT OF THE RECOVERY

Of 5,006 attempted orders, only **1,604 (32%) returned a quote at all** - IB has
nothing for the other 68%. Live confirmation on the 10K run: 30 real quotes in
the first 200 attempts.

That compounds with the other exclusion: **32% of large call candidates are
auctions or crosses with NO AGGRESSOR**, which the lean can never sign
(measured: auction prints sign cleanly 9% of the time against 42% for ordinary
prints, median lean exactly 0.000).

So clause i, as a hard gate, can only ever adjudicate roughly a third of a
third of the candidates. **That is a structural limit on the detector, not a
collection backlog**, and it is the strongest case yet for Cboe Open-Close,
which reports side from clearing records regardless of execution mechanism.

## THE PATTERN WORTH REMEMBERING

Both of today's data-loss bugs were the same shape: a file opened for
truncation, repopulated from a partial in-memory view. The tape dedupe wrote to
new `*_clean.csv` files and was safe. The quote filler rewrote in place and was
not. **Never truncate a cumulative data file; write a new one and swap, or
append.**
