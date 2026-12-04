# FROZEN SPEC v2 — THE ORPHAN STRIKE IN A SPARSE CHAIN, 2026-11-08

*The user: "It's a good one, keep it"*

v1 is at FROZEN_orphan.md. v2 adds ONE condition, found in-sample on
2026-11-08, so **v2 has never been tested out of sample and this file exists to
make that test possible.**

## WHY v2 EXISTS

v1 scored 33% precision against a 20% base on the full 170-case cleaned pool
(lift 1.67x, p=0.07). Examining WHERE it fired showed it fires almost entirely
on names whose option chain barely trades:

```
  distinct (side,strike) pairs traded    cases  fires  fire rate  med |gap|
  0-14    (sparse)                         102     24       24%      2.6%
  15-39                                     56      3        5%      3.7%
  40-79                                     11      0        0%      5.3%
  80+                                        1      0        0%     10.6%
```

AXGN's whole session had THREE call strikes (30, 35, 40) at 13% spacing, so all
three qualify as orphans. ORCL had THIRTY-NINE within 1-4% of each other, so
none can. **Sparsity is a PRECONDITION of the mechanism, not a confound** - a
strike cannot be isolated in a dense chain.

Critically, sparse names in this pool MOVE LESS (median |gap| 2.6% vs 5.3%), so
selecting them should HURT precision. It does not, which is why the stratum is
worth separating rather than matching away.

## THE RULE (v1 clauses a-f, plus g)

    a  LEG TYPE     OPRA code NOT multi-leg {f,g,i,j,o,h,p} and NOT {a,c};
                    blank (UNKNOWN) allowed
    b  ORPHAN       no OTHER strike on the same side traded that session within
                    8% of spot AT THAT TRADE
    c  SIZE         order premium >= $5,000
    d  PRE-ANCHOR   session before the anchor session
    e  CALL         the contract is a call
    f  OTM          moneyness > 0 against spot AT THAT TRADE
    g  SPARSE CHAIN the case traded FEWER THAN 15 distinct (side,strike) pairs
                    across its whole pre-anchor span                  [NEW in v2]

A CASE fires if any one of its trades fires. Direction called is UP.

## WHAT WAS SEEN (in-sample - this is the claim to be tested, not evidence)

Cleaned pool, 170 cases, hard exclusions applied (CLEANING.md).

```
  stratum                    cases  fires  precision  base   lift   P(>=hits)
  target UP10
    ALL cases                  170     27       33%    20%  1.67x     0.07
    SPARSE (<15 strikes)       102     24       38%    19%  2.01x     0.02
    DENSE  (>=15)               68      3        0%    22%  0.00x     1.00
  target UP10+UP_SOME
    SPARSE                     102     24       54%    35%  1.53x     0.05
    DENSE                       68      3        0%    37%  0.00x     1.00
```

Direct permutation inside the sparse group, target UP10: random 24-case draws
give a median of 4 hits and a 95th percentile of 7; the rule got 9. **p = 0.010**

ROBUSTNESS - it survives removing the cases that generated it:

```
  as scored                        24 fires,  9 hits, null median 4,  p = 0.010
  minus AXGN (seal-breached)       23 fires,  8 hits,                 p = 0.020
  minus AXGN and KNSA              23 fires,  8 hits,                 p = 0.017
  minus AXGN, BRZE and LEU         22 fires,  7 hits,                 p = 0.043
```

## WHY THIS IS NOT YET A RESULT

1. **IN-SAMPLE.** Clause g was found by looking at where v1 fired.
2. **MULTIPLICITY.** Six cells were examined - (all, sparse, dense) x (UP10,
   UP10+UP_SOME). The sparse-dense split was PREDICTED by the mechanism rather
   than searched, which is a defence but not a proof. Crudely corrected the
   honest range is **p = 0.04 to 0.26**.
3. 22-24 fires, 7-9 hits. Small.
4. The pool is ENRICHED - 20% UP10 against a true earnings rate of 11.3%, so
   precision will fall on a live universe.
5. The 15-strike and 8% thresholds were both chosen after looking. The
   dose-response (24% / 5% / 0% / 0% fire rate across sparsity bands, and the
   premium-floor gradient in v1) is the defence, not the levels.

## THE TEST THAT WOULD SETTLE IT

Score unchanged on **SCHED_TEST156 \ {AXGN, KNSA} = 154 cases**, which have
NO TAPE and are therefore genuinely unseen. Report fire rate, precision, the
pool's own base rate beside it, and the sparse/dense split.

**DO NOT retune a-g on new data.**

## FALSIFIED BY

- fire rate above ~25% within the sparse stratum
- precision at or below the sparse stratum's own base rate
- the sparsity dose-response flattening, or the DENSE stratum performing as
  well as the sparse one (which would mean sparsity is doing the work and the
  orphan test is just a thinness proxy, like Vol/OI turned out to be)

---

## PRICED SCORE ON SCHED_PLAY80, 2026-11-08 — OUT OF SAMPLE

The OI/close pull raised coverage from 16 of 55 cases to 171 of 172, so every
fire is priceable from a REAL option close. PLAY80 is OUT OF SAMPLE for this
spec: its derivation cases were AXGN (TEST156), BRZE and LEU (neither pool), so
none of PLAY80's five UP10 cases were ever seen.

```
  UP10     0/6 =  0%   base  9%   lift 0.00x   P(>=hits) 1.00
  UP>=3%   2/6 = 33%   base 20%   lift 1.67x   P(>=hits) 0.34
  NET  +$9,133 on $30,000 staked  = +30%   (6 of 6 fires priced)

  BAND +9.4%   55C +10%   paid 4.90  0.73x   -1,357
  COLB +3.3%   30C  +1%   paid 1.00  1.47x   +2,350
  SLGN +2.5%   40C  +1%   paid 1.20  2.32x   +6,583
  NTRS +0.8%  185C +12%   paid 0.65  1.15x     +769
  COHU +0.1%   55C  +8%   paid 3.30  1.12x     +606
  PSN  -0.3%   50C  +2%   paid 2.75  1.04x     +182
```

**POSITIVE P&L THAT DOES NOT SUPPORT THE MECHANISM.** The spec exists to detect
someone positioning before a LARGE move. It hit ZERO of the five UP10 cases and
made its money on SMALL ones - SLGN returned 2.32x on a **+2.5%** gap, and alone
is 72% of the gross gain. What that looks like is "cheap near-money calls in
sparse chains pay on any upward drift", which is a different and far more
ordinary claim than informed positioning.

Note also the moneyness: four of six fires are within +2% of spot. The orphan
condition is selecting NEAR-money calls in thin chains, not the far-OTM
conviction bets the AXGN derivation suggested.

**STATUS: still not established, and now for a new reason.** The in-sample
evidence was p=0.043 on UP10 after removing the derivation cases. The
out-of-sample score hits 0 of 5 UP10. Those point in opposite directions on a
handful of fires each, which is what n=6 buys. The TEST156 score on 154 unseen
cases remains the test that matters - and it should be read on UP10, where the
mechanism lives, not on the P&L.
