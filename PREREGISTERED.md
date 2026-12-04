# Pre-registered test of the OI thesis
Written 2026-10-24, BEFORE panel_all.csv finished collecting. Nothing below may
change after the data is seen. If something has to change, it is a new test and
it says so, with this version kept.

## The thesis, as the user stated it
> Before an acquisition, near-money call open interest rises by a large multiple
> off a small base while the stock does nothing.

## What is already contaminated
The thesis was formed by reading four names by hand (OGN, ATKR, DV, MKTX) and
then tested on fifteen (ATKR PEN CZR LNTH SSTK ROKU KVUE CRC BHF NSC NG AES TASK
D DV). Those nineteen names CANNOT test it. They are the SEEN set.

## The unseen set
Every name in panel_all.csv that is not in the SEEN set. Expected ~70 of 90.
No name moves between sets for any reason.

## The measurement - frozen, identical to thesis.py as it stands now
- contract set fixed at session 20: calls with strike/spot in [1.00, 1.15],
  expiry surviving to the event
- each contract back-filled with its earliest observed open interest,
  forward-filled after
- metric = (summed OI at session 1 + 10) / (summed OI at session 20 + 10)
- control = the same window 364 calendar days earlier
- each name votes once, paired against its own control, two-sided sign test

## What counts as support
1. PRIMARY. Paired sign test on the metric, unseen names only. Support means
   p < 0.05 with pre > ctrl. That is the whole test.
2. The small-base clause. Split at the median base OI of the unseen pre windows.
   Support means the below-median group's pre/ctrl ratio exceeds the
   above-median group's.
3. The stock-flat clause. Split at a 5% absolute move. Support means the flat
   group's pre/ctrl ratio exceeds the moved group's. If fewer than 8 unseen
   names fall in either group this clause is REPORTED AS UNTESTED, not spun.

## Declared in advance
- No other metric will be computed on the unseen set. No thresholds will be
  tuned. No names excluded after the fact.
- If the primary test fails, the thesis is not supported. The small-base and
  stock-flat clauses cannot rescue it; they only describe where an effect sits
  if the primary test passes.
- One p-value governs the result. The session-by-session path is the same
  statistic drawn over time (median relative difference 0.1%) and carries no
  additional weight.
- The 2026 skew is a known weakness: 60 of 123 events are 2026 and
  disproportionately still pending. It is not grounds for reweighting.
