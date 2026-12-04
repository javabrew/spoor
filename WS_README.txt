WORKING SET - THREE FILES
Built 2026-11-18 01:35 PT by clean_sched_set.py -> export_working_set.py
Folder: $SPOOR_HOME/

  WS_trades.csv      option trades (time & sales, grouped into orders)
  WS_oi.csv          option open interest and daily volume, per contract per day
  WS_spot_1min.csv   stock price, 1-minute bars

WHICH CASES
60 cases. A case = one stock and one earnings announcement.
  - Playground cases only (playground_orders.csv). No B1/T2, no FRESHNOV.
  - Scheduled earnings only, from SEC 8-K item 2.02. The anchor is the
    first session the release could move.
  - Earnings already past (anchors 2026-10-15 to 2026-10-30).
  - Clean and complete: 1-minute stock bars and OI on at least 4 of the
    6 sessions before the anchor.
  - Outcome bands (the "segment" column):
      UP10     move >= +10%        10 cases
      UP_SOME  +3% to +10%         14 cases
      FLAT     -3% to +3%          20 cases
      DN_SOME  -3% to -10%         11 cases
      DOWN10   move <= -10%         5 cases
MIXED OUTCOMES. To work on UP10 only, filter segment == UP10.

Join the files on:
  trades <-> spot   sym + anchor
  trades <-> OI     sym + expiry + strike + side + date
Times are UTC. Dates are YYYY-MM-DD. EMPTY cell = no data. It is never
a zero.


=====================================================================
1. WS_trades.csv     31,504 rows, one row per ORDER
=====================================================================
An order = all prints on one contract at the same instant. All rows are
BEFORE the anchor (trade dates 2026-10-07 to 2026-10-29).

orders_file      Source file. Always playground_orders.csv.
sym              Stock ticker.
anchor           Earnings session: the first session the release could
                 move.
gap              Outcome, %: anchor close vs previous close. 4.6 = +4.6%.
segment          Outcome band from gap (see above).
draw             Sample the case came from: SCHED_PLAY80, earn5m_draw,
                 PLAY148. Bookkeeping only.
date             Trade date.
ts               Trade time, UTC, to the second (IB stamps whole seconds).
is_anchor        0 on every row (all rows are pre-anchor).
sessions_before  Trading sessions from this trade to the anchor.
                 1 = the session just before earnings.
expiry           Option expiry.
strike           Option strike.
side             C = call, P = put.
lots             Contracts in the order.
price            Option price per share, from the order's LAST print.
                 In 845 orders the prints had different prices, so
                 price x lots x 100 differs a little from premium.
premium          Dollars paid: sum over the prints of price x size x 100.
n_prints         Number of prints in the order.
cond             OPRA condition codes of the prints, comma-separated.
                 Blank = regular single-leg trade.
leg_type         From cond: SINGLE, MULTI (part of a spread or combo),
                 UNKNOWN.
n_venues         Exchanges the order printed on.
spot_at_trade    Stock price at the moment of the trade.
otm_at_trade     How far out of the money, % of spot. POSITIVE = OUT of
                 the money, negative = in the money, for calls AND puts.
                 Call: (strike/spot - 1) x 100. Put: (1 - strike/spot) x 100.
dte              Calendar days from the ANCHOR to expiry. Not from the
                 trade date.
bid              Option bid, IB's last quote BEFORE the trade second.
ask              Option ask, same quote.
                 Empty bid/ask = never quoted. IB keeps option quotes just
                 under 5 weeks and none for expired contracts; orders under
                 $1,000 were not requested. 58.6% of orders have a quote;
                 single-leg orders of $1,000+ are nearly all quoted.
lean             Where the trade printed in the quote:
                 (price - mid) / (half the spread).
                 +1 = at the ask, -1 = at the bid, 0 = mid.
aggr             Side from the quote (aggr_rule.py):
                   LONG    at or through the ask (within 1 cent)
                   SHORT   at or through the bid (within 1 cent)
                   INSIDE  between bid and ask, or a locked market
                   empty   no quote
quote_src        REAL = IB quote found. Empty = no quote.
oi_prior         Open interest stamped on the trade date. That is the
                 open position BEFORE the day's trading (OI lags one
                 session).
oi_next          Open interest on the next date that has one.
doi              oi_next - oi_prior: net contracts opened (+) or
                 closed (-) on the trade day, by ALL traders, not just
                 this order.
contract_day_vol Total volume of this contract on the trade date.
bought_sold      Plain reading of aggr:
                   BOUGHT  = LONG    (3,474)
                   SOLD    = SHORT   (2,878)
                   MID     = INSIDE  (12,122; side unknowable)
                   UNKNOWN = no quote (13,030)
legs             Plain reading of leg_type: SINGLE (20,578),
                 SPREAD (10,925), UNKNOWN (1).
cday_ask_share   FALLBACK side evidence when there is no quote. It is
                 ask volume / (ask + bid volume) for the WHOLE contract-day,
                 from the dxFeed daily candle. It is a day-level number,
                 not this order's side.

=====================================================================
2. WS_oi.csv     31,241 rows, one row per contract per date
=====================================================================
Covers 1,673 of the 1,726 contracts traded in WS_trades (96.9%). Dates
run 2026-08-18 to 2026-11-13.

sym              Stock ticker.
expiry           Option expiry.
strike           Option strike.
side             C = call, P = put.
date             Session date.
open_interest    Open interest stamped on this date: positions open at
                 the START of the session. Empty when missing; zeros and
                 negatives in the source were blanked as missing.
                 Populated on 90.4% of rows.
volume           Contracts traded that day.
close            Option closing price that day.
bid_volume       dxFeed: volume that traded at the bid.
ask_volume       dxFeed: volume that traded at the ask.
source           Where the row came from, in priority order:
                   DX_optcandle_perday_oct26.signed.csv  dxFeed daily
                                                          candle (28,259)
                   oi_exact.csv                           IB, fills gaps
                                                          (2,982)
                 The two agree on OI in 99.7% of shared cells.

=====================================================================
3. WS_spot_1min.csv     327,600 rows, one row per case per minute
=====================================================================
All 60 cases. Regular session only, 390 bars a day.

sym              Stock ticker.
anchor           The case's anchor (same as WS_trades).
minute_utc       Bar start time, UTC.
open, high,
low, close       Stock price in the minute.
volume           Shares traded in the minute.
source           IB_eqbar_1min_oct26.csv (IB 1-minute bars).

WARNING: this file INCLUDES THE ANCHOR SESSION (390 bars per case,
23,400 in total), so you can see the earnings move. For any test of what
happened BEFORE earnings, drop rows where the date of minute_utc is on
or after the anchor. Otherwise the outcome leaks in.
