# FROZEN — takeover call filter, historical daily test (written 2026-11-23, BEFORE any data is pulled)

User: "our rule is very crude" -> "Sure" (write a frozen spec, run once).

## Question
Can a takeover-specific call filter fire on few innocent weeks while catching a useful share of deals?
Pool context: whole-company "strategic alternatives" announcers sell within 12 months ~27% of the time
(ma_classified.json). At ~25%/yr a ~15x call payoff needs a hit/false-alarm ratio of ~13x.

## Samples
DEALS (hits). events_verified.json (52 verified takeover announcements, 2023-2026), announcement day T as
recorded. Spot = events_all.json px where present (pre-announcement close); cases without px are dropped and
counted. Secondary only: events_final.json 'auto' events with gap >= +10%.
INNOCENT (false alarms). ma_candidates.json companies with float $0.25-10B and NO sale filing within 365 days
of their announcement. Windows: 3 per company, ending 40, 120 and 200 sessions after the announcement, dated
2023-01-03 or later. Spot = dxFeed daily stock close on the window's last day (survivors; companies with no
price are dropped and counted). Earnings weeks are NOT removed - a live filter meets them too.
Window = the 5 sessions ending the day before T (deals) or ending the window date (innocent).

## Clauses (daily dxFeed option candles; OI stamp dated d = end of d-1)
A call contract in the window fires if on some day d in the window:
  a. DTE <= 60 at d
  b. strike 10-40% above spot
  c. dormant: OI on the stamp dated d AND on up to 5 earlier stamps all <= 50 (at least 1 stamp required)
  d. volume(d) >= 100 contracts AND volume x vwap x 100 >= $25,000
  e. opened: OI(next stamp after d) - OI(stamp d) >= 0.5 x volume(d)
FIRE (primary) = any contract meets a-e.  SECONDARY (description only) = a-e on 2+ different days.

## Contract grid
Expiries: every Friday from d to d+60 days that is a monthly (3rd Friday) or within 21 days of the window end.
Strikes: union of 1.0 / 2.5 / 5.0 grids in spot x [1.08, 1.45] (non-listed symbols simply return nothing).

## Score (decided now)
TPR = deal fires / deals; FPR = innocent fires / innocent windows; ratio = TPR / FPR.
  PASS if FPR <= 2% AND ratio >= 13.   Report 95% bootstrap intervals (by company) for both.
  FAIL -> report it as a result of this filter, not a verdict on the idea. Run once.
Code: takeover_calls.py.

## SCORED ONCE 2026-11-23
Coverage: 34 deals (all with option data), 213 innocent windows (9 of 75 companies have no option data at all).
dxFeed returns daily candles only on traded days, so clause e's "next stamp" is missing when a contract does
not trade again; reported beside the frozen score as a conservative variant (missing = opened).
  FROZEN        deals 3/34 = TPR 8.8% [0, 20.6]   innocent 3/213 = FPR 1.4% [0, 3.8]   ratio 6.3x  -> FAIL
  CONSERVATIVE  deals 3/34 = 8.8%                 innocent 4/213 = 1.9%                ratio 4.7x  -> FAIL
  Deal fires: AES (Mar 2026), ROKU (Jun 2026), BKV (Dec 2025). Secondary (2+ days): deals 0, innocent 2.
Reading: the QUIET half works (1.4% vs 11.4% for the crude rule); the CATCH half does not - 31 of 34 deals left
no qualifying call build in the 5 sessions before.
