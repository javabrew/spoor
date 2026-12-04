# Pre-registered test: the EXPIRY ROLL
Written 2026-10-25 BEFORE any test. Nothing below changes after the data is seen.

## The hypothesis, from BRZE
Someone who learns early buys the front expiry. The deal does not arrive. As that
expiry approaches they ROLL into the next one rather than let it die. The
signature is near-expiry volume collapsing while the next expiry picks up, in the
same name and the same strike region.

BRZE, pre-announcement (deal 2026-10-20):

    date         Oct-16    Nov-20
    2026-10-07    8,252     1,282
    2026-10-09    3,875        88
    2026-10-12      249     4,407   <- the switch
    2026-10-14       42       870
    2026-10-16      185       749   October expires

The October buyers lost everything unless they rolled. The November holders made
12x on the identical thesis.

## The metric, frozen
Cheap near-money calls (strike/spot 1.00-1.30, close <= $2.00).
Split the 20-session window in half: sessions 20-11 (early) and 10-1 (late).

    front_share_early = volume in the NEAREST expiry / all volume, sessions 20-11
    front_share_late  = volume in the NEAREST expiry / all volume, sessions 10-1
    ROLL = front_share_early - front_share_late

Positive and large = activity moved OUT of the front expiry into a later one.
"Nearest expiry" is fixed as of session 20 and does not change mid-window.
Require >= 100 contracts in each half, and >= 2 expiries with volume.

## What counts as support
PRIMARY: paired sign test of ROLL, pre window vs the same name's control window,
UNSEEN names only (`seen.json`). Support means p < 0.05 with pre > ctrl.

SECONDARY, reported but not decisive:
  - the fire rate a ROLL >= 0.3 threshold would produce on live_panel
  - whether ROLL adds to spike3 and vol/OI or merely duplicates them

## Declared in advance
- One metric, one test. No threshold tuning, no variants.
- BRZE is excluded from the test set - it generated the hypothesis.
- A confound to report either way: expiry cycles are mechanical. Volume ALWAYS
  migrates to the next expiry as the front one dies, in every name, every month.
  So the control window must show the same migration. If pre and ctrl both show
  a large ROLL, the metric is measuring the calendar, not information.
- If the primary test fails, the hypothesis is not supported. BRZE being a vivid
  example does not change that - the OI-accumulation thesis was equally vivid in
  four names and failed at 8/14.
