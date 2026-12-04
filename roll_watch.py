"""Rebuild WATCH_forward.txt - the names the tick collector subscribes to today.

WHY A ROLLING LIST. collect_tns.py is a LIVE stream: it cannot reach back, so a
session not subscribed is gone. R10 says the forward record looks 10 sessions
back from the anchor, which means a name must already be subscribed 10 sessions
BEFORE its event. The list therefore has to be rebuilt every morning, not once.

WHO GETS IN - the user, 2026-11-10: "We need 6-10 days before ANCHOR. If
unable, DO NOT COLLECT."
  1. ENTRY: the projected anchor is between MIN_SESS and LEAD trading sessions
     ahead. A name first seen at +2 sessions can only ever yield 2 sessions of
     pre-anchor tape, which cannot support clause b's baseline, so it is not
     worth a subscription slot at all. Admitting it would also crowd out a name
     that could yield a full window.
     RETENTION is separate but obeys the same floor: a name stays only if the
     sessions ALREADY on disk plus the sessions still to come reach MIN_SESS.
     Re-applying the raw entry test daily would evict every name at +5 sessions,
     dropping it exactly when the event-day positioning it was collected for is
     most likely to appear. But retaining on "has tape" alone is just as wrong:
     on 2026-11-10 that kept LUNR, EYE, ABSI, VSTS, IMUX and SGMT, each holding
     ONE session with 0-2 to go. They can never reach 6, so collecting them
     further spends slots on cases that are already unusable.
  2. A TRADABLE CHAIN: vol20 >= 2,000 contracts/day from today's scan_log,
     with market cap $1-100B as a sanity bound rather than the filter.
     This REPLACED the $3-30 price band outright on 2026-11-12. The user:
     "3-30 useless. drop it, collect 5-100B market cap".
     No tradeoff is being made here, and an earlier draft of this comment was
     wrong to frame it as one. The cheap band's only argument was a higher event
     rate - cheap names gap 10%+ at 18.4% against 7.4% for the dearest quintile
     ([[cheap-names-higher-event-rate]]) - and an event rate is worthless on
     names where the event cannot be DETECTED or the option cannot be TRADED.
     Both failed here: a $2B chain is too thin to price (63% of legs had no real
     bars, [[otm-strangle-unpriceable]]) and too quiet to separate one actor
     from the crowd. $5-100B is where the premise can operate at all - few
     enough participants for one to be visible, deep enough chains to fill.
  3. a close on file in broad_daily.json, or collect_tns cannot build strikes.

PROJECTION, and the distinction that matters. earn_cal.json holds 8-K item 2.02
acceptance dates. Two cases, and conflating them wastes subscription slots:

  ALREADY FILED - the last 8-K is within RECENT days, so the company has just
      reported. Its next event is a quarter away. Drop it. We do not need the
      anchor session itself: span 0 contains the event and is excluded from
      measurement, and the gap is read from daily closes, not from the tape.
  NOT YET FILED - the last 8-K is old, so the date is a projection. Roll it
      forward in 91-day steps. Projections DRIFT, so a BACK-day grace keeps a
      name a little past its projected date rather than jumping a whole quarter
      the moment the estimate passes.

Without the split, a name that filed yesterday still reads "-1d" and holds a
slot: HIMS, USAR, DJT and SBET all did on 2026-11-10.

ORDERING MATTERS. collect_tns drops whole NAMES from the tail when the symbol
budget is exceeded, so the list is written most-liquid-first: a name that is
cut should be one whose chain barely trades. Liquidity is vol20 from today's
scan_log.csv where the name is in the spoor universe, else 0.

Usage:  python3.12 study/spoor/roll_watch.py [--lead 10] [--dry-run]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, sys
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
DST = H / "WATCH_forward.txt"
CYCLE = 91                      # one quarter, in calendar days
MCAP_LO, MCAP_HI = 3e9, 10e9    # 2026-11-22 USER: "We no longer care large cap." 100B -> 10B. Then "OK, 3-10": 1B -> 3B (option liquidity).
                                # Small-to-mid only: the original Spoor premise. Large caps fired on
                                # noise in busy chains (STX, MPWR in the blind rehearsal).

# STOCK PRICE FLOOR, added 2026-11-14. The user: "even $20 is questionable. For
# under $10 just buying 100 contracts I would pay commissions for each 1" and
# "I thought $20-30 should be the floor".
#
# THIS IS A TRADEABILITY RULE, not a scope rule, and unlike the $3-30 band it
# replaced it is grounded in measured cost. Commission is PER CONTRACT, so a
# cheap option forces many contracts for the same stake. At a $2,000 position,
# taking the option at ~4% of spot and using the MEASURED median relative
# spread from 42,573 real NBBO quotes:
#
#   spot   opt px  contracts  comm%   spread%   total drag   net E (gross +50%)
#   $5      0.20      100     6.50%    13.7%      20.2%        +29%
#   $10     0.40       50     3.25%    13.7%      17.0%        +33%
#   $20     0.80       25     1.62%    10.0%      11.6%        +38%
#   $30     1.20       17     1.10%     8.5%       9.6%        +40%
#   $150    6.00        3     0.20%     6.6%       6.8%        +43%
#
# The knee is COMMISSION, not spread: spread improves smoothly 13.7% -> 5.1%
# across the whole range, while commission goes 0.20% -> 6.50% purely because
# of contract count. Below $20 the drag roughly doubles.
#
# COST OF THE FLOOR, measured on the 71-case sealed pool: $20 drops ZERO cases
# and zero UP10 (the cheapest case is HCSG at $21.52). $30 would drop 10 cases
# for no winners; $40 drops 19 and costs one UP10. $20 is therefore free here
# and is set as a HARD floor - it is about what we can trade, so WATCH_keep
# does NOT bypass it.
MIN_SPOT = 20.0
VOL20_MIN = 250                 # floor: a chain with fewer options than this
VOL20_MAX = 50000               # CEILING: do not collect HUGE-VOLUME names. 25000 -> 50000 on 2026-12-02, USER: "Raise the ceiling" after S (25,116) was dropped 2 sessions before its anchor. Inside $3-10B this admits 9 more names (MOD..CELH); MP 117k and BRZE 135k stay out.
# 2026-11-13, user: "Cross out when detecting, not when collecting of course"
# and "mcap is approximate guidance, just do not collect huge volume names."
#
# FLOOR 2000 -> 250. The old floor was a DETECTION judgment ("thin options are
# untradeable") baked into COLLECTION, and it deleted the universe
# FROZEN_thinband.md needs - that spec's band IS vol20 < 2,000, where naked
# bought calls read 45.5% precision at 3.43x, max-stat p=0.0013. The
# tradeability objection failed on measurement too: the median thin-band print
# lands at mid + 0.06 of the half-spread, so a round trip costs ~1.4% of the
# multiple, not the ~21% an ask-to-bid assumption implies.
#
# CEILING, new. Market cap was a PROXY for what matters: how much coincidental
# flow a chain carries. A huge chain holds hundreds of naked call orders in any
# week, so a fire there is diluted 1-in-many and measures busyness
# ([[dilution-arithmetic]]). Of 804 names with both a vol20 and an earnings
# date, ZERO lack a market cap - so the cap gate never admitted or excluded
# anyone on its own. It stays a sanity bound, not a filter.
# 25,000 drops ZM (75,730) and S (43,607) and removes 120 of 683 eligible
# names; BLOCK already handles the true mega-caps.
# The user, 2026-11-12: "maybe 5B is too high of a limit. Maybe lower to 1B?
# We jsut need tradable chains."
#
# MEASURED, on the 1,258 scored 2024 cases: market cap predicts chain liquidity
# only loosely. Median pre-anchor option dollars by adjusted cap -
#     $5-10B  $310k   30% of cases under $100k over SIX sessions
#     $10-20B $695k   15%
#     $20-40B $1.36M   5%
#     $40-100B $1.41M  4%
# So a $5B floor still admits 30% untradeable chains, and 19 cases ABOVE $20B
# were under $100k. Cap is a loose proxy for the thing we actually need.
#
# The case that settles it: LUNR, $1.7B, traded $1.08M of options in TWO
# pre-anchor sessions - more than the MEDIAN of the entire $5-100B set over
# six - and fired the rule into a +17.8% earnings gap on 2026-11-12. WWW, a
# similar cap, managed $40,357 across three sessions and 95 prints. vol20
# separates them (16,036 against 0); market cap does not.
#
# NOT fitted to LUNR. The 2024 liquidity table above is the argument; LUNR is
# the illustration. A gate chosen on one case is how FROZEN_accum got fragile.
#
# vol20 >= 2,000 contracts/day: below roughly this level a single $2,500 order
# IS the day's volume in that contract, which is the thinness confound that
# killed chain-share and vol/OI as markers ([[chain-share-is-thinness]],
# [[vol-oi-is-thinness]]). It is a judgment call on where that begins, not a
# derived constant, and it can be tightened once forward fires accumulate.
# A KNOWN cap inside the band is REQUIRED. Not "exclude caps above 100B" -
# GOOG, GOOGL, AMZN, AAPL and TSLA are absent from mcap.json entirely, so an
# exclusion test would have let every one of them through. Unknown cap =
# not collected.
BLOCK = {"GOOG","GOOGL","AMZN","AAPL","MSFT","NVDA","META","TSLA","AVGO","BRK.B",
         "LLY","JPM","V","MA","XOM","WMT","UNH","ORCL","COST","HD","NFLX","AMD",
         "CSCO","INTC","QCOM","CRM","ADBE","PEP","KO","BAC","TMO","ABBV","MRK",
         "PG","JNJ","CVX","LIN","ACN","MCD","ABT","PM","IBM","GE","TXN","NOW",
         "ISRG","CAT","VZ","T","DIS","INTU","UBER","RTX","SPGI","LOW","AXP",
         "BKNG","GS","HON","UNP","SYK","PFE","BA","TJX","ADP","MS","BLK","C",
         "PANW","MU","ANET","DELL","LMT","UPS","SNPS","REGN","SO","MRSH","FISV"}
# An ABSOLUTE block, checked before everything including WATCH_keep overrides -
# the user said "Do not collect GOOG, AMZN, AAPL, etc". Belt and braces against
# a stale or wrong mcap entry; most of these already fail the cap test.
BACK = 2                        # keep a name this many days past its PROJECTION
RECENT = 10                     # an 8-K this recent means it has already reported
MIN_SESS = 3                    # fewest pre-anchor sessions worth collecting at all
LEAD_DAYS = 14                  # ENTRY CAP IN CALENDAR DAYS.
# 10 -> 14 on 2026-11-16. The user, after INSM's 73-day PDUFA was held out of the
# window: "We don't need 73 days out" / "Only 10-14 days".
# This is the fix for the fragility the 2026-11-14 note below already described:
# at 10 calendar days the entry band was 6-8 trading sessions, so against
# MIN_SESS a name qualified for roughly two days and a date off by a few days
# missed it entirely. 14 gives 9-10 sessions and roughly doubles that margin.
# MEASURED on 2026-11-16, names on the watchlist: 10 -> 17, 12 -> 17, 14 -> 18,
# 16 -> 27. 14 is the last value before the list jumps; 16 would add 9 names and
# ~720 option symbols at once. At 18 names the subscription load is ~1,440
# symbols of the 6,000 budget.
# ORIGINAL NOTE (user, 2026-11-14), kept because the reasoning still holds:
# 10 calendar days is 6-8 trading sessions depending on where the weekend falls,
# so with MIN_SESS = 6 the entry band is narrow: a name qualifies for roughly two
# days. If the projected date is off by a few days the name is missed entirely.
# That is the accepted cost of the tighter window; the alternative is collecting
# a week and a half out, which the spec's 10-session fire window cannot use.
POST = 2                        # sessions collected AFTER the anchor. RAISED from
                                # 1 to 2 on 2026-11-14: the user, "collect also
                                # 1 - 2 days past earnings, then exclude". A name
                                # is dropped once it is more than POST sessions
                                # past its anchor, so the tail is bounded and the
                                # slot is released. The earlier user note, 2026-11-10,
                                # 2026-11-10: "Everything fully collected should go
                                # INCLUDING anchor + 1. This way will see better if
                                # spoor was likely there albeit with hindsight."
                                # The anchor session and the one after carry the
                                # REACTION, which is what makes the pre-anchor flow
                                # readable. Label-only by [[feedback-post-event-is-
                                # label-only]] - it may never become a feature.
TAPE = "DX_optprint_pertrade_fwd.csv"           # names already under collection - see RETENTION
KEEP = "WATCH_keep.txt"         # manual overrides - admitted whatever the rule says

def anchor_from_tod(report_date, tod):
    """The REACTION session for a CONFIRMED FORWARD date, from the feed's
    time-of-day flag. Added 2026-11-14 - the forward path previously used the
    report date itself as the anchor for everyone, which dates every after-close
    reporter one session EARLY.

        BTO  before the open  -> the market reacts the SAME session
        AMC  after the close  -> it reacts the NEXT session, and the report
                                 date's own session is still PRE-release and
                                 therefore usable signal
        None unknown (297 of 620 names) -> assume AMC, which is both the
                                 commoner case (175 AMC vs 148 BTO) and the
                                 SAFE one: it keeps one extra session in the
                                 pre-anchor window rather than discarding it,
                                 and the true anchor is resolved later from the
                                 8-K acceptance time ([[earnings-calendar-sec]]).

    This mirrors anchor_from(), which does the same job for FILED events using
    the acceptance timestamp rather than a flag.
    """
    a = report_date if (tod or "").upper() == "BTO" else report_date + timedelta(days=1)
    while a.weekday() >= 5: a += timedelta(days=1)
    return a

def anchor_from(ev_date, acc):
    """The session the market reacts in. ONLY a release at or after the 16:00 ET
    close gaps the next session. Anything earlier - including pre-market, which
    CCCC used at 07:15 ET on 2026-11-05 - is already public when that day opens,
    so it gaps the SAME session. The acceptance TIME decides it, not the filing
    date ([[earnings-calendar-sec]]). An earlier version here also pushed
    pre-open filings to the next day, which dated those anchors one session
    late."""
    a = ev_date
    if acc:
        try:
            tt = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(
                 timezone(timedelta(hours=-5)))
            a = tt.date() + timedelta(days=1) if tt.hour >= 16 else tt.date()
        except Exception:
            a = ev_date + timedelta(days=1)
    else:
        a = ev_date + timedelta(days=1)
    while a.weekday() >= 5: a += timedelta(days=1)
    return a

def sessions_between(a, b):
    """Trading sessions from a to b, weekends out. HOLIDAYS ARE NOT HANDLED, so
    this overstates by one per holiday in the span - which errs toward admitting
    a name with slightly less history than asked, never toward dropping one."""
    if b < a:                       # SIGNED: negative once the anchor has passed
        return -sessions_between(b, a)
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5: n += 1
    return n

def sessions_held():
    """Session DATES of tape on disk, per name. Dates, not a count: a session
    only counts toward a case if it falls between the previous filing and the
    anchor being targeted. CAPR filed 2026-11-10 after the close, so its single
    session belongs to the 11-11 anchor; counting it toward the February
    projection would retain a name for an event 65 sessions out on the strength
    of tape collected for a different one."""
    p = H / TAPE
    if not p.exists(): return {}
    out = {}
    with open(p) as fh:
        for r in csv.DictReader(fh):
            u = r.get("under"); ts = (r.get("trade_utc") or "")[:10]
            if u and ts: out.setdefault(u, set()).add(ts)
    return out

def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

def main():
    lead = arg("--lead", 10)
    # --today lets the session arithmetic be exercised on dates that have not
    # happened yet. The +POST tail is otherwise untestable on the day it is written.
    today = (date.fromisoformat(sys.argv[sys.argv.index("--today") + 1])
             if "--today" in sys.argv else date.today())

    cal = json.load(open(H / "data" / "earn_cal.json"))
    daily = json.load(open(H / "broad_daily.json"))
    try:
        mcap = json.load(open(H / "mcap.json"))
    except FileNotFoundError:
        mcap = {}
    print("  mcap.json: %d names, %d inside $%.0f-%.0fB"
          % (len(mcap), sum(1 for v in mcap.values() if MCAP_LO <= v <= MCAP_HI),
             MCAP_LO / 1e9, MCAP_HI / 1e9))

    # freshest spot and option liquidity we have: today's scan row per name
    spot, vol20 = {}, {}
    scan = H / "scan_log.csv"
    if scan.exists():
        newest = ""
        for r in csv.DictReader(open(scan)):
            d = r.get("date", "")
            if d > newest: newest = d
        for r in csv.DictReader(open(scan)):
            if r.get("date") != newest: continue
            try: spot[r["sym"]] = float(r["spot"])
            except (ValueError, KeyError): pass
            try: vol20[r["sym"]] = float(r["vol20"] or 0)
            except (ValueError, KeyError): pass
        print("  scan_log %s: %d names with a spot" % (newest, len(spot)))

    keep = set()
    kp = H / KEEP
    if kp.exists():
        keep = {l.split("#")[0].strip().upper() for l in open(kp)} - {""}
        if keep: print("  manual overrides: %s" % ", ".join(sorted(keep)))
    live = sessions_held()
    print("  %d names already have tape" % len(live))
    rows, no_close, no_price, too_late, too_early = [], 0, 0, 0, 0
    evicted = []
    no_cap, out_cap, blocked, thin, fat, cheap, oob = 0, 0, 0, 0, 0, 0, []
    # CONFIRMED FORWARD DATES - added 2026-11-14. earn_cal.json holds only FILED
    # 8-Ks, all historical, so the next anchor used to be PROJECTED at +91 days.
    # Measured against tastytrade's confirmed dates that projection was right for
    # 3 of 17 names and wrong by -14 to +8 days for the rest - FLO was on this
    # very watchlist dated 11-19 having actually reported 11-12. A wrong anchor
    # does not drop a case, it CORRUPTS it: pre-anchor flow becomes post-anchor
    # flow and the outcome attaches to the wrong session.
    # NO CONFIRMED DATE -> NOT COLLECTED. Projecting is worse than waiting.
    try:
        fwd = json.load(open(H / "data" / "earn_forward.json"))
    except Exception:
        fwd = {}
    print("  earn_forward.json: %d confirmed dates" % len(fwd))
    no_conf = 0

    for sym, rec in cal.items():
        if sym in BLOCK:
            blocked += 1; continue            # ABSOLUTE - not even KEEP overrides it
        # PRICE FLOOR is ABSOLUTE too, and sits ABOVE the keep bypass: a cheap
        # chain is not a scope choice, it is a trade we cannot execute without
        # giving the edge back in commission. See MIN_SPOT.
        _px = spot.get(sym)
        # 2026-12-03: WATCH_keep now bypasses the floor too. USER on CHWY at
        # $19.80 (anchor 12-09, already 6 sessions held): "19.8 is ok".
        if _px is not None and _px < MIN_SPOT and sym not in keep:
            cheap += 1; continue
        cap = mcap.get(sym)
        # WATCH_keep BYPASSES THE CAP BAND, as it already bypassed the price band
        # it replaced. The band is the standing scope; the keep file is the
        # user's own explicit exception to it, and silently voiding it would
        # change behaviour nobody asked to change. Out-of-band overrides are
        # printed loudly instead, so the choice stays visible.
        if sym in keep:
            if cap is None or not (MCAP_LO <= cap <= MCAP_HI):
                oob.append((sym, cap))
        else:
            if cap is None:
                no_cap += 1; continue
            if not (MCAP_LO <= cap <= MCAP_HI):
                out_cap += 1; continue
            if vol20.get(sym, 0.0) > VOL20_MAX:
                fat += 1; continue
            if vol20.get(sym, 0.0) < VOL20_MIN:
                thin += 1; continue
        ev = rec.get("ev") or []
        if not ev: continue
        try: d = date.fromisoformat(ev[-1][0])
        except Exception: continue
        ev_last = d
        # THE CONFIRMED DATE WINS. ev_last stays the last FILED event, which the
        # `held` count below needs to bound the current quarter's sessions.
        conf = fwd.get(sym, {}).get("date")
        if conf:
            try:
                rep_ = date.fromisoformat(conf)
                cd_  = anchor_from_tod(rep_, fwd.get(sym, {}).get("tod"))
                if cd_ > ev_last:
                    days = (cd_ - today).days
                    sess = sessions_between(today, cd_)
                    if sess < -POST:
                        continue
                    if sym not in keep and days > LEAD_DAYS:
                        too_early += 1; continue
                    held = sum(1 for s in live.get(sym, ())
                               if ev_last.isoformat() < s <= cd_.isoformat())
                    started = held > 0
                    if sym not in keep and held + max(sess, 0) < MIN_SESS:
                        too_late += 1
                        if started: evicted.append((sym, held, sess))
                        continue
                    ser = daily.get(sym)
                    if not ser: no_close += 1; continue
                    px = spot.get(sym)
                    if px is None:
                        try: px = float(ser[max(ser)])
                        except Exception: px = None
                    if px is None: no_px += 1; continue
                    rows.append((sym, cd_, days, px, vol20.get(sym, 0.0),
                                 sym in spot, sess, started or sym in keep, held,
                                 cap or 0.0))
                    continue
            except Exception:
                pass
        else:
            no_conf += 1
            if sym not in keep:
                continue
        # TWO anchors matter. If the name filed recently, the anchor it just
        # printed may still be inside the +POST tail we want; only once that tail
        # has passed does the NEXT (projected) anchor become the target. Rolling
        # straight to the next quarter on sight of a filing drops the name on the
        # very session its gap prints.
        past_anchor = anchor_from(d, ev[-1][1] if len(ev[-1]) > 1 else "")
        in_tail = sessions_between(today, past_anchor) >= -POST and \
                  past_anchor <= today + timedelta(days=4)
        if in_tail:
            d = past_anchor
        else:
            if d >= today - timedelta(days=RECENT):
                d += timedelta(days=CYCLE)   # reported and past its tail - next is a quarter out
            else:
                while d < today - timedelta(days=BACK):
                    d += timedelta(days=CYCLE)
        days = (d - today).days
        sess = sessions_between(today, d)
        if sess < -POST: continue
        # only sessions after the previous filing and up to the anchor belong here
        held = sum(1 for s in live.get(sym, ())
                   if ev_last.isoformat() < s <= d.isoformat()) if not in_tail else \
               sum(1 for s in live.get(sym, ()) if s < d.isoformat())
        started = held > 0
        # the window this case can ever reach: what is on disk plus what is left
        # NOTE overrides are applied further down, AFTER px is resolved. Testing
        # them here read px from the PREVIOUS loop iteration and printed LUNR at
        # $209.22 against a true $11.82.
        if sym not in keep and not (in_tail and started) and held + max(sess, 0) < MIN_SESS:
            too_late += 1
            if started: evicted.append((sym, held, sess))
            continue
        # The lead cap applies to RETAINED names too, not just new ones - the
        # user, 2026-11-10: "don't collect those yet with earnings > 10 days
        # away". A name further out than LEAD is not dropped, it is simply not
        # collected yet; it enters on the day it comes inside the window.
        # 10 CALENDAR DAYS, not 10 sessions - the user, 2026-11-14: "10 calendar
        # days". Previously this compared SESSIONS, so a 10-session cap was ~14
        # calendar days and a name entered a week and a half out.
        if sym not in keep and not in_tail and days > LEAD_DAYS:
            too_early += 1
            continue

        ser = daily.get(sym)
        if not ser:
            no_close += 1
            continue
        px = spot.get(sym)
        if px is None:
            try: px = float(ser[max(ser)])
            except Exception: px = None
        if px is None:
            no_price += 1
            continue
        rows.append((sym, d, days, px, vol20.get(sym, 0.0), sym in spot, sess,
                     started or sym in keep, held, cap or 0.0))

    # ---- DOCKET: PDUFA decision dates -----------------------------------
    # Added 2026-11-16 (user: "wire pdufa_cal.py into the pre-open chain").
    # data/pdufa_cal.json is built WEEKLY in run_tns.py's post_close block, not
    # here: a full EDGAR sweep is 8-12 minutes and the pre-open window has ~6
    # minutes of slack. PDUFA dates are set once by the FDA and disclosed months
    # ahead, so a daily rebuild buys nothing - unlike earnings, which move.
    #
    # NEVER POOLED WITH EARNINGS. DOCKET is a separate segment with its own pass
    # line ([[spoor-segments]]). The watchlist marks these names DOCKET and
    # tns_cases.py carries an event_type column so nothing downstream can mix
    # them by accident.
    #
    # THE ANCHOR IS APPROXIMATE, and that is the segment's definition - "awaiting
    # a decision, date approximate". The FDA does not publish a time of day, so
    # the date is treated as AMC (reaction the NEXT session), the same safe
    # default the earnings path uses for an unknown time-of-day. POST=2 sessions
    # of tail then covers an announcement that lands early or late.
    #
    # GATES ARE IDENTICAL to the earnings path on purpose. They were not relaxed
    # to make this admit names. Most PDUFA names are small biotechs absent from
    # today's scan_log, so vol20 reads 0 and they fail the thinness floor - that
    # is reported below as `dk_thin` rather than quietly bypassed, because
    # whether the floor is right for DOCKET is a scope question, not a bug.
    # DOCKET OVERRIDES ARE A SEPARATE FILE from WATCH_keep.txt, and must be.
    # WATCH_keep bypasses the EARNINGS entry window too, so putting a DOCKET name
    # there admits it on the EARNINGS path with its projected quarterly anchor -
    # measured 2026-11-16: CAPR entered with anchor 2027-02-09, 61 sessions out,
    # the wrong event entirely, and the confound check below then dropped its own
    # DOCKET row. This file is read ONLY here.
    dkeep = set()
    dkp = H / "WATCH_docket_keep.txt"
    if dkp.exists():
        dkeep = {l.split("#")[0].strip().upper() for l in open(dkp)} - {""}
        if dkeep: print("  DOCKET overrides: %s" % ", ".join(sorted(dkeep)))
    docket = {}
    dk_block = dk_cheap = dk_cap = dk_fat = dk_close = dk_window = 0
    dk_nodata = 0            # admitted WITHOUT a vol20 - tradeability unmeasured
    dk_collide = []
    try:
        pdufa = json.load(open(H / "data" / "pdufa_cal.json"))
    except Exception:
        pdufa = {}
    if pdufa:
        # earliest FUTURE date per name - the next decision is the one to collect
        nxt = {}
        for v in pdufa.values():
            sym, d0 = v.get("sym"), v.get("date")
            if not sym or not d0:
                continue
            # skip a date whose anchor tail is over, so a passed PDUFA kept in
            # the calendar (pdufa_cal.py keeps 14 days) does not mask the next one
            try:
                if sessions_between(today, anchor_from_tod(date.fromisoformat(d0), None)) < -POST:
                    continue
            except Exception:
                continue
            if sym not in nxt or d0 < nxt[sym]:
                nxt[sym] = d0
        already = {r[0] for r in rows}
        for sym, d0 in sorted(nxt.items()):
            if sym in BLOCK:
                dk_block += 1; continue
            if sym in already:
                # a name with BOTH an earnings date and a PDUFA inside the window
                # is a CONFOUND, not a bonus: the two events cannot be told apart
                # in the tape. It keeps its earnings slot and is reported.
                dk_collide.append(sym); continue
            _px = spot.get(sym)
            if _px is not None and _px < MIN_SPOT:
                dk_cheap += 1; continue
            cap = mcap.get(sym)
            if sym not in dkeep:
                # THE CAP BAND IS THE DOCKET GATE. A KNOWN cap inside $1-100B is
                # required, exactly as for earnings - unknown cap is still not
                # collected, which is what keeps VRTX ($138B), BMY ($129B) and
                # the names missing from mcap.json out.
                if cap is None or not (MCAP_LO <= cap <= MCAP_HI):
                    dk_cap += 1; continue
                if vol20.get(sym, 0.0) > VOL20_MAX:
                    dk_fat += 1; continue
                # VOL20_MIN IS EXEMPTED FOR DOCKET - the user, 2026-11-16:
                # "exclude DOCKET", resolved to "exempt, but only inside the cap
                # band". NOT a relaxation of a liquidity judgment: these names
                # are ABSENT from scan_log, so vol20 reads 0 whatever their chain
                # actually trades, and the floor was rejecting them for MISSING
                # DATA rather than for being thin. Lowering 250 would have
                # admitted none of them; only 0 would, and that turns the gate
                # off for earnings too.
                # WHAT THIS COSTS, stated plainly: we now collect DOCKET chains
                # whose tradeability is UNMEASURED. A decision that lands on a
                # chain we cannot price is a case we can detect in and never
                # trade. That is accepted for DOCKET because the tape cannot be
                # backfilled and the segment has no corpus at all; it is NOT
                # evidence the chains are tradeable, and the DOCKET pass line
                # must be set on cases where a fill was actually available.
                if vol20.get(sym, 0.0) < VOL20_MIN:
                    dk_nodata += 1
            try:
                ev_d = date.fromisoformat(d0)
            except Exception:
                continue
            cd_ = anchor_from_tod(ev_d, None)          # unknown time -> AMC
            days = (cd_ - today).days
            sess = sessions_between(today, cd_)
            if sess < -POST:
                continue
            # THE ENTRY WINDOW IS UNCONDITIONAL FOR DOCKET - `keep` does NOT
            # bypass it here, and that is a DELIBERATE DIVERGENCE from the
            # earnings path above (where it does). Added 2026-11-16 with the
            # CAPR/INSM overrides.
            # WHY: a PDUFA can be eight months out. INSM's is 2027-01-28, 73
            # days from the day it was added, and a keep entry that bypassed the
            # window would have held a subscription slot - and ~80 option symbols
            # of a 6,000 budget - from November to late January for one name.
            # The cap band and the volume bounds are SCOPE questions, which an
            # override should settle. The window is a DATA-SUFFICIENCY rule
            # ("can this case ever yield MIN_SESS pre-anchor sessions, and is it
            # near enough to be worth a slot yet"), which an override should not.
            # An overridden name therefore enters on its own schedule, exactly
            # like every other DOCKET name; the override only decides WHETHER it
            # is eligible at all, not WHEN.
            if days > LEAD_DAYS:
                dk_window += 1; continue
            held = sum(1 for s in live.get(sym, ()) if s <= cd_.isoformat())
            started = held > 0
            if held + max(sess, 0) < MIN_SESS:
                dk_window += 1; continue
            ser = daily.get(sym)
            if not ser:
                dk_close += 1; continue
            px = spot.get(sym)
            if px is None:
                try: px = float(ser[max(ser)])
                except Exception: px = None
            if px is None:
                dk_close += 1; continue
            docket[sym] = cd_.isoformat()
            rows.append((sym, cd_, days, px, vol20.get(sym, 0.0), sym in spot,
                         sess, started or sym in keep, held, cap or 0.0))
        print("  pdufa_cal.json: %d names with a future decision, %d admitted"
              % (len(nxt), len(docket)))
        print("    DOCKET excluded: %d cap unknown or outside $%.0f-%.0fB, %d too fat,"
              " %d outside the window, %d under $%.0f, %d no close, %d blocked"
              % (dk_cap, MCAP_LO / 1e9, MCAP_HI / 1e9, dk_fat, dk_window,
                 dk_cheap, MIN_SPOT, dk_close, dk_block))
        if dk_nodata:
            print("    DOCKET admitted with NO vol20 on file (tradeability UNMEASURED): %d"
                  % dk_nodata)
        if dk_collide:
            print("    DOCKET dropped as an EARNINGS CONFOUND (both events in window): %s"
                  % ", ".join(dk_collide))

    rows.sort(key=lambda r: (-r[4], r[2]))

    out = ["# forward spoor collection - REBUILT %s by roll_watch.py" % today,
           "# TRADABLE CHAIN: vol20 >= %d, cap $%.0f-%.0fB as a sanity bound."
           " ENTRY: %d-%d trading sessions before the"
           % (VOL20_MIN, MCAP_LO / 1e9, MCAP_HI / 1e9, MIN_SESS, lead),
           "# projected anchor. A name further out is not collected YET.",
           "# RETENTION: inside the window, a name stays while held+remaining >= %d." % MIN_SESS,
           "# ordered most-liquid-first: collect_tns drops whole names from the tail.",
           "# price source: 'scan' = today's scan_log, 'stale' = last broad_daily close.",
           ""]
    for sym, d, days, px, v, fresh, sess, started, held, cap in rows:
        out.append("%-6s # %s  %2ds to anchor  $%.2f %-5s $%3.0fB optvol20 %-8.0f %s"
                   % (sym, d, sess, px, "scan" if fresh else "stale", cap / 1e9, v,
                      ("DOCKET " if sym in docket else "") +
                      ("OVERRIDE" if sym in keep else
                       ("RETAINED %d held" % held) if started else "new")))

    print("  %d names qualify (%d new, %d retained)"
          % (len(rows), sum(1 for r in rows if not r[7]), sum(1 for r in rows if r[7])))
    print("  excluded: %d cannot reach %d sessions, %d too early (>%d days)"
          % (too_late, MIN_SESS, too_early, LEAD_DAYS))
    print("  %d skipped: NO CONFIRMED DATE (projection is not trusted)" % no_conf)
    for s, h, n in evicted:
        print("    dropped %-5s - %d session(s) on disk, %d to go, cannot reach %d"
              % (s, h, n, MIN_SESS))
    print("  skipped: %d no close on file, %d no price" % (no_close, no_price))
    print("  filter: %d blocked by name, %d no cap on file, %d outside $%.0f-%.0fB,"
          " %d chain too thin (vol20 < %d)"
          % (blocked, no_cap, out_cap, MCAP_LO / 1e9, MCAP_HI / 1e9, thin, VOL20_MIN))
    print("    also: %d chain TOO FAT (vol20 > %d) - a huge chain dilutes a rare"
          " order into busyness" % (fat, VOL20_MAX))
    print("    also: %d under the $%.0f STOCK PRICE FLOOR - commission per contract"
          " gives the edge back on a cheap option" % (cheap, MIN_SPOT))
    for s, c in oob:
        print("    !! OVERRIDE OUTSIDE THE $%.0f-%.0fB BAND: %s %s - in WATCH_keep.txt,"
              " remove it there to drop it"
              % (MCAP_LO / 1e9, MCAP_HI / 1e9, s,
                 ("$%.1fB" % (c / 1e9)) if c else "no cap on file"))
    for line in out[5:15]: print("   ", line)
    if len(rows) > 10: print("    ... and %d more" % (len(rows) - 10))

    if "--dry-run" in sys.argv:
        print("  DRY RUN - %s not written" % DST.name); return
    DST.write_text("\n".join(out) + "\n")
    print("  wrote %s: %d names" % (DST.name, len(rows)))

if __name__ == "__main__":
    main()
