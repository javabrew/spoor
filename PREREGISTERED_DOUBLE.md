# Pre-registered: THE DOUBLE FIRE
Written 2026-10-25 before testing.

## The hypothesis (the user's)
Several deals fire early, go quiet, then fire AGAIN in the last sessions:
SSTK 8,7,2,1 - CNXC 8,7,3,2,1 - VAL 8,7,3,2,1 - HZO 8,7,6,1.
If a late second fire following an earlier one is more common before deals than
in control windows, then: first fire = add to watchlist, SECOND fire = buy.
That shortens the hold to a few sessions and cuts the capital per name.

## Frozen definitions
v1 fire at session s: spike3 (sessions s..s+2 vs s+3..s+19) >= 3 AND
vol/OI (sessions s..s+2 over peak OI) >= 0.5, on the cheap near-money call band.
  EARLY fire  = a fire at any session 5-8
  LATE fire   = a fire at any session 1-3
  DOUBLE      = an EARLY fire AND a LATE fire in the same window

## What is tested
PRIMARY: share of windows showing a DOUBLE, pre vs control, paired, UNSEEN names.
Support = pre materially higher, p < 0.05.
SECONDARY, reported: the LATE fire alone - does it separate without the early
one? If the late fire alone is as good, the "double" adds nothing and the rule
is simply "buy on a late fire".

## Declared
- One definition, no tuning of the 5-8 / 1-3 boundaries.
- Reported either way. Four pre-registered tests have failed today.
- Confound to report: a window with more fires of ANY kind is more likely to
  show a double by chance. So also report the plain count of firing sessions,
  pre vs ctrl - if that differs, the double is just "more activity" again.
