# SEALED HOLDOUT — do not open until the selector is frozen

Created 2026-11-07, BEFORE any of the 15 training cases had been read.

`HOLDOUT_sealed.json` holds every other case that passed the same screen as
the training 15 — |gap| >= 5%, spot >= $20, dormant baseline (no session >= 5%
in the prior 17, none >= 8% in the prior 60), optionable, not an ETF, one case
per company, anchor 2026-10-01..2026-11-05, and still inside the option tick
depth.

## The protocol the user set, 2026-11-07

> "Then we will go one by one and see why you guessed right or wrong. Then we
> will polish that selector. Then we will test it on unseen data."

  1. guess each of the 15 from its tape alone -> DOWN / UP / UNKNOWN
  2. review every right and wrong call one by one
  3. polish the selector
  4. FREEZE it in writing, then score this holdout ONCE

## Why it is sealed now and not later

Choosing a holdout after tuning lets the chooser pick cases that suit the rule,
which is the failure mode that produced every false result in this project.
Fixing the list before step 1 removes that freedom. The counts were printed
(how many cases, how many DOWN, the majority-class rate) because the test is
uninterpretable without them; no names, gaps or dates were.

## Rules

- Collect its ticks only AFTER the selector is frozen.
- Score ONCE. A second pass makes it training data.
- Report the majority-class rate beside any precision figure
  ([[feedback-baseline-adjust-hit-rates]]).
- Resample ANCHOR DATES, not cases, in any CI — these cases cluster on dates
  ([[sector-clusters-one-name]]).
