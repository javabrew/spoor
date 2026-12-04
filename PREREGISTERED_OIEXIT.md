# Pre-registered test: OPEN-INTEREST EXIT RULE
Written 2026-10-25 BEFORE any test. Nothing below changes after the data is seen.

## The hypothesis
Volume drying up means nobody traded - common in thin books, and already tested
as uninformative. Open interest FALLING means positions were CLOSED. If whoever
built the position unwinds it, the thesis is gone and you should leave.

BRZE's open interest went 460 -> 6,073 and never fell before the announcement.

## The rule, frozen
On a name that has fired, holding from the fire onward:
  peak_oi  = highest summed open interest in the cheap near-money band
             (strike/spot 1.00-1.30, close <= $2.00) since entry
  EXIT when today's band OI < 0.60 x peak_oi
Measured over the 10 sessions after the fire, or until the event.

## What is measured
  CATCH RETENTION  of pre-announcement windows that fired, what share would
                   still be held at the event rather than exited early
  FALSE EXIT RATE  of control windows that fired, what share would be exited
                   before the 10 sessions are up (a saved loss - good)
  VERDICT          support means catch retention is HIGH and false-exit rate is
                   also high. The rule must leave the losers and keep the winners.
                   If it exits both at the same rate it is a coin flip and adds
                   nothing over a fixed 10-session hold.

## Declared in advance
- BRZE is excluded - it generated the hypothesis.
- One threshold, 0.60. No tuning. If 0.60 fails I do not try 0.5 or 0.7 and
  report the best one.
- Reported either way. The previous two pre-registered tests (OI accumulation,
  expiry roll) both failed, and both looked compelling in the names that
  generated them.
- A confound to report: open interest is published with a lag and is noisy in
  thin books. A drop may be a market maker flattening rather than the buyer
  leaving. If pre and ctrl windows exit at the same rate, that is the likely
  reason.
