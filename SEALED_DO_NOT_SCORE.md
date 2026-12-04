# SCHED_TEST156 IS SEALED — DO NOT SCORE IT

`SCHED_TEST156_sealed.json` — 156 earnings cases, 10 UP10 / 13 DOWN10 / 75 FLAT.

It is the out-of-sample half of TEST328, split stratified-random (seed 80808)
on 2026-11-08 at the user's instruction: *"we will have to randomly pick say 80
from 328, and tune the detector there. Then see on the remaining"* and *"Yes, we
DONT want to spend it."*

## The rule

Tune on **`SCHED_PLAY80_sealed.json`** (80 cases, 5 UP10 / 7 DOWN10 / 39 FLAT).
Score `SCHED_TEST156` **once**, after the detector is frozen in writing in
`RULES_v2.md` with a dated entry. There are only 15 scheduled UP10 cases in the
entire IB tick-retention window; 10 of them are in here. Scoring it twice, or
scoring it before freezing, destroys the only clean scheduled test available
and no redraw can replace it — the calendar window is exhausted
(`draw_scheduled.py` returns 0 fresh UP10).

## Collecting its tape is fine; scoring is not

`SCHED_TEST156_blind.json` carries no `gap` field. Collecting the tape does not
break the seal. Only reading the outcomes does.

## Why the playground is only 80

Every scheduled FLAT control we own is inside TEST328 — the other sealed sets
were gap-drawn and have no FLAT arm. A date split was tried first and rejected:
UP10 cases cluster on Oct 27-30 (peak reporting week), so an early-date
playground held 1-2 UP10. Stratified random was the only split that puts UP10
cases in both halves.

---

## SEAL BREACH, 2026-11-08 — TWO CASES, RECORDED

**`TEST328_sealed.json` IS `SCHED_PLAY80 | SCHED_TEST156`** — 80 + 156 = 236,
verified set-identical. Every analysis script on 2026-11-08/09 loaded TEST328 to
resolve gaps, so any TEST156 case with tape on disk entered the measured rows.

Two did:

```
  AXGN  2026-10-28  +31.3%   in TEST156, not in PLAY80, tape present
  KNSA  2026-10-27  +22.1%   in TEST156, not in PLAY80, tape present
```

**AXGN IS THE ORPHAN-STRIKE DISCOVERY** - 13 of the 15 qualifying trades and 99%
of the staked dollars in `FROZEN_orphan.md`. That spec was derived from a sealed
case. It also contributes 2 call sweeps to `FROZEN_sweep.md`.

### CONSEQUENCES, BINDING

1. **Neither frozen spec may be scored on AXGN or KNSA.** Score on
   TEST156 \ {AXGN, KNSA} = 154 cases, and report that exclusion in the result.
2. **154 of 156 TEST156 cases have NO TAPE and are untouched.** The seal holds
   for them. That is the real test set.
3. **PLAY80 is clean** - it is the designated playground and is disjoint from
   TEST156 (overlap verified 0).
4. **STOP LOADING TEST328 FOR GAPS.** Use `broad_gaps.json` plus
   `SCHED_PLAY80_sealed.json`. TEST328 is not a pool, it is the union of a
   playground and a sealed test, and loading it silently unseals the test.

### THE ROOT CAUSE, SO IT IS NOT REPEATED

A file named `*_sealed.json` was treated as a data source rather than as a
boundary. The name said "sealed" and I read it as "this is the sealed copy of a
pool" instead of "do not open". Any future split must give the test half a name
that cannot be loaded by habit, and the union must not exist as a file at all.
