# FROZEN SPEC — THE ORPHAN STRIKE, 2026-11-08

Frozen BEFORE any further tuning. Freezing is the only control that has ever
caught a false positive in this project (it killed the 1.92 combo). Written
first, scored later, scored ONCE.

## MECHANISM (stated before the test, so it can be wrong)

An ORPHAN STRIKE is one where no other strike is being traded anywhere near it
that session. A spread leg sits beside its partner. A hedge sits near the money
where the liquidity is. A covered call sits in the crowd. **Someone who has
picked a specific price level, alone, is not doing any of those things.**

This is a claim about SELECTION OF LEVEL, not about size, activity or
volatility — the three things that have turned out to be the same confound
eight times (R19, iv-gap-is-static).

## THE RULE  (as amended 2026-11-08 - see the amendment log below)

A trade fires if ALL of:

    a  LEG TYPE     the OPRA condition code is NOT multi-leg {f,g,i,j,o,h,p}
                    and NOT a cross/auction {a,c}; blank (UNKNOWN) IS allowed,
                    because blank is 52% of the tape and UNKNOWN+orphan scored
                    2.45x against PKG+orphan's 1.33x
    b  ORPHAN       no OTHER strike on the same side traded that session within
                    8% of spot AT THAT TRADE
    c  SIZE         order premium >= $5,000
    d  PRE-ANCHOR   the session is before the anchor session
    e  CALL         the contract is a CALL                     [amended in]
    f  OTM          moneyness > 0 against spot AT THAT TRADE   [amended in]

A CASE fires if any one of its trades fires. Direction called is UP.

## AMENDMENT LOG — 2026-11-08

**Clauses e and f were in the DERIVATION but omitted when I wrote this file.**
Every table above is headed "OTM call 3-20%" and every trade in the roster is an
OTM call; the four-clause rule I transcribed silently admitted puts and ITM
strikes. Scored as written on SCHED_PLAY80 it fired on 33% of cases - above the
25% falsification threshold stated below - and the fires included BLDR 65P at
-14%, ENTG 130C at -13% and CHRD 125C at -17%, none of which the derivation
could have produced.

This is a TRANSCRIPTION DEFECT CORRECTED, not a retune on new data: no threshold
was moved and no parameter was chosen by looking at an outcome. Clauses a-d are
untouched.

Authorised by the user, 2026-11-08: *"Yes, we don't test short (DOWN) now"* -
which also matches the standing design choice to work the UP10 long-call wing
only, because the call wing's pollutant (covered selling) is flagged while the
put wing's (collars, 87% of large put buys) is not.

## WHAT WAS SEEN (training, not evidence)

Pool: 141 cases with a known gap and any pre-anchor order >= $1,000.
Baseline P(UP10) = 24% (34 of 141).

    floor      fires   UP10   FLAT   precision
    $1,000       15      9      4       60%
    $5,000        6      5      1       83%
    $10,000       4      4      0      100%
    $20,000       3      3      0      100%

    variant                 cases   mult
    orphan>=8%, ANY leg       28    1.93x
    UNKNOWN + orphan          17    2.45x
    sgl + orphan               3    2.56x
    PKG + orphan              13    1.33x
    sgl, ANY strike           32    1.52x

## WHY THIS IS NOT YET A RESULT

1. **99% of the staked dollars are ONE NAME** (AXGN 2026-10-28, $2.98M of
   $3.02M). The dollar multiple is one observation.
2. **n = 15 at the loose floor, 3 at the tight one.** The monotone precision is
   computed on 15, 6, 4, 3 cases.
3. **It came from a SEARCH** over four unusual-trade tables (vs contract volume,
   vs OI, virgin contracts, orphan strikes). No max-stat correction was applied,
   so the nominal precision is optimistic.
4. **The pool is enriched for movers** - 34 UP10 in 141 cases is 24% against a
   true earnings rate of 11.3%, so precision will fall on a live universe.
5. **The 8% orphan threshold and the $5,000 floor were both chosen after
   looking.** The dose-response is the defence, not the level.

## THE TEST THAT WOULD SETTLE IT

Score this rule, unchanged, on cases it has never seen:
  - SCHED_PLAY80 once collection finishes (28 of 80 now) and SCHED_TEST156,
    which remains SEALED and has never been scored
  - or forward, on the next earnings cycle
Report: fire rate, precision, the pool's own base rate beside it, and the
per-case dollar multiple with AXGN excluded.

**DO NOT retune a,b,c on new data.** If it fails, it failed.

## WHAT WOULD FALSIFY IT

- a fire rate above ~25% (it must stay a minority; frozen-combo-failed died on
  a leg firing on 83%)
- precision at or below the pool's base rate
- the dose-response in the premium floor flattening or inverting
- PKG+orphan performing as well as non-PKG+orphan, which would mean the
  leg-type flag is doing nothing and the orphan criterion is just size

---

## SEAL BREACH NOTICE, 2026-11-08

`TEST328_sealed.json` is set-identical to `SCHED_PLAY80 | SCHED_TEST156`, and
every script loaded it for gaps. Two TEST156 cases had tape and entered the
measured rows: **AXGN 2026-10-28** and **KNSA 2026-10-27**.

AXGN is 99% of the staked dollars behind the orphan-strike spec, so this spec's
derivation touched the sealed set.

**SCORING CONSTRAINT: this spec may NOT be scored on AXGN or KNSA.** Score on
TEST156 \ {AXGN, KNSA} = 154 cases, or on SCHED_PLAY80 (clean, disjoint,
verified overlap 0), and state the exclusion in the result.
