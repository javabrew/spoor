# FROZEN SPEC — THE SWEEP vs THE SPREAD, 2026-11-08

Frozen before further tuning. Scored once, later, on data it has not seen.

## WHY IT EXISTS

The venue was on all 125,841 prints across 20 exchanges and NO script had ever
counted venues per instant. The standard UOA literature lists "sweeps" as a
core indicator; it was the only item on that list we had never tested.

## THE DISTINCTION THAT CARRIES IT — and the standard framing collapses it

    SWEEP    ONE contract, ONE instant, prints on MANY venues. Someone taking
             every offer across the NBBO because they want size NOW.
    SPREAD   MANY contracts at one instant. Not urgency. This dominated every
             unusual-trade table (HAS's 3,000-lot virgin put, XYZ's three
             5,906-lot legs at one timestamp, ORCL's 560x560 straddle).

Both look like "a big simultaneous print". The measured difference:

    multi-venue, ONE contract, >=4 venues, >=$100k   16 cases  precision 44%  lift 1.99x
    multi-venue but FLAGGED multi-leg                32 cases  precision 25%  lift 1.14x
    multi-venue but MANY contracts at that instant   38 cases  precision 26%  lift 1.20x

The package control gives NOTHING. This is the first filter beyond clause a
that separates anything.

## THE RULE

    a  one CONTRACT only at that instant (ncon == 1)
    b  the OPRA code is NOT multi-leg {f,g,i,j,o,h,p}
    c  prints on >= 4 distinct exchanges
    d  order premium >= $100,000
    e  the session is before the anchor session

## WHAT WAS SEEN (training, not evidence)

155 cases, baseline P(gap>=+10%) = 22%, P(|gap|>=10%) = 25%.

MONOTONE ON BOTH AXES, which no previous candidate managed:

    venues>=2/3/4/5  at $100k, 1-contract:   37% -> 39% -> 44% -> 43%
    $5k/$25k/$100k   at venues>=4:            31% -> 35% -> 44%

and the 1-contract variant beat the unrestricted one in ALL TWELVE cells.

    MAX-STAT over the 8 rare definitions, labels shuffled by case, 2,000 draws
      null best precision  median 25%  95th 43%  max 64%
      real 44%                                       p = 0.047

## IT IS A MAGNITUDE DETECTOR, NOT A DIRECTION DETECTOR

    CALL sweeps  12 cases:  UP10 5  UP_SOME 1  FLAT 4  DN_SOME 2
    PUT  sweeps   7 cases:  UP10 3  UP_SOME 1  FLAT 2  DN_SOME 1

Put sweeps precede UP moves MORE often than down (3/7 vs 1/7). Names that sweep
sweep BOTH WINGS: KEYS had 9 put + 2 call sweeps before -8.8%; ORCL 3 call + 4
put before +10.6%; NKE one of each. The 44% is 7 of 16 big movers against a 25%
base rate - 1.76x on MAGNITUDE.

## WHY IT IS NOT A RESULT

1. p = 0.047 on ONE search. 44% against a 95th percentile of 43%.
2. 16 cases.
3. **DIRECTION CANNOT BE ASSESSED: the pool holds 4 DOWN10 cases.** This is the
   same wall as everything else today.
4. The pool is enriched (22% UP10 against a true earnings rate of 11.3%).
5. The 4-venue and $100k thresholds were chosen after looking. The two-axis
   dose-response is the defence, not the levels.

## THE TEST THAT WOULD SETTLE IT

Score unchanged on SCHED_PLAY80 when collection finishes, and on the still-
sealed SCHED_TEST156. For DIRECTION it needs the DOWN10 TICK ARM (R20) -
without a real down arm, a magnitude detector and a direction detector are
indistinguishable.

**DO NOT retune a-e on new data.**

## FALSIFIED BY

- fire rate above ~25%
- the two-axis dose-response flattening or inverting
- PKG+multi-venue performing as well as 1-contract+multi-venue, which would
  mean the sweep/spread distinction is doing nothing
- put sweeps continuing to precede UP moves once a real DOWN arm exists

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

---

## RE-RUN ON CLEANED DATA, 2026-11-08 — THE p-VALUE NO LONGER CLEARS

The derivation above ran on tapes carrying 7.9% duplicate prints from IB
`reqHistoricalTicks` paging, which inflated premium by $17.9M overall
(CLEANING.md). Both this spec's thresholds are premium-based, so it was re-run
on the deduped tapes with EXCLUDE.json's hard exclusions applied.

```
                    pool   fires/cases  precision   lift      p
  dirty              155        16          44%     1.99x   0.047
  clean              170        21          33%     1.67x   0.109
```

**IT NO LONGER CLEARS ITS CEILING.** Two changes pushed the same way and cannot
be separated: the dedupe, and the pool growing from 155 to 170 cases while the
collectors ran.

What SURVIVES is the mechanism, not the significance:

```
  sweep: one contract, >=4 venues, >=$100k      21 cases  1.67x
  multi-venue but FLAGGED multi-leg             35 cases  1.14x
  multi-venue but MANY contracts that instant   44 cases  1.14x
```

The sweep-versus-spread distinction still separates by the same margin. The
claim that it is distinguishable from chance does not stand.

**STATUS: still frozen, still unscored on clean out-of-sample data.** The
PLAY80 score (13-15% fire rate, 25% precision at UP>=3%, P(>=hits)=0.50) was
uninformative at 7-8 fires either way. Nothing here is falsified and nothing is
established; the power calculation in CLEANING.md's companion note stands -
~880 cases with tape to settle a 25.6% precision claim on UP10.

---

## PRICED SCORE ON SCHED_PLAY80, 2026-11-08 — LOSES MONEY

Every fire priced from a real option close (coverage now 171 of 172 cases).
PARTLY IN-SAMPLE: the derivation fired on HRI, which is a PLAY80 case.

```
  UP10     1/8 = 12%   base  9%   lift 1.38x   P(>=hits) 0.53
  UP>=3%   2/8 = 25%   base 20%   lift 1.25x   P(>=hits) 0.50
  NET  -$12,256 on $40,000 staked  = -31%   (8 of 8 fires priced)

  HRI  +22.7%  140C  +6%   2.26x   +6,289   <- the only winner, and in-sample
  BAND  +9.4%   50P  -1%   0.33x   -3,333
  FDX   +1.0%  280P  +7%   0.20x   -3,990
  IQV   -1.0%  280P  +0%   0.98x     -121
  TEL   -1.9%  210P  -2%   0.45x   -2,757
  NXT   -3.5%   80C  +1%   0.85x     -775
  FORM -11.9%   95C  -3%   0.45x   -2,754
  ENPH -15.9% 32.5C  +3%   0.04x   -4,814   <- a CALL fire before -15.9%
```

**The only winner is the case its own derivation fired on.** Remove HRI and the
remaining seven fires lose $18,545 on $35,000 - every one of them. ENPH returned
0.04x: a call bought before a 15.9% DOWN move.

Combined with the clean-data re-run (p 0.047 -> 0.109), the position is:
the sweep-vs-spread DISTINCTION is real and reproducible (1.67x for a
one-contract multi-venue sweep against 1.14x for the same print as a package),
but as a DIRECTIONAL TRADING RULE it fires on puts before flat events and on
calls before crashes, and it loses money.
