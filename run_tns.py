"""Forward tick collection runner. Scheduled by com.local.spoor-tns, Mon-Fri.

THE PROBLEM THIS SOLVES. collect_tns.py is a LIVE dxFeed stream. It cannot
reach back, so a session nobody subscribed to is lost permanently. Power is the
binding constraint on this theme - roughly 880 cases with tape are needed and
126 are clean - so the expensive thing is not a wrong rule, it is a day that was
never recorded. Run by hand it had captured exactly one session.

ORDER MATTERS, and all three morning steps must finish before the open:
  1. cal_sweep.py    earnings dates go stale silently. On 2026-11-10 the
                     calendar was unstamped for 2,665 of 2,788 names and RIOT
                     projected to a date it had already passed. The watchlist is
                     only as good as this file.
  2. daily_patch.py  collect_tns builds its strike band from the last close in
                     broad_daily.json. That file was 10 days stale, and a name
                     that moved 15% would have been bracketed around the wrong
                     price. MERGES, so it cannot lose history.
  3. roll_watch.py   rebuild the subscription list for today.

Then it waits for 09:30 ET and streams until 16:05 ET. The collector itself has
no stop - `async for` exits only on interrupt - so the kill belongs here.

EVERY STEP IS TIMEOUT-BOXED, for the reason given in run_spoor.py: the DXLink
streamer hangs rather than erroring. A step that overruns is killed and the next
one still runs. cal_sweep and daily_patch both merge incrementally, so a killed
step keeps its progress.

NOT HANDLED: market holidays. On a holiday the stream simply sees no trades and
is killed at 16:05 as usual. It costs a subscription, not data.

Usage:  python3.12 study/spoor/run_tns.py [--dry-run] [--now]
          --now  skip the wait and start streaming immediately
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import signal, subprocess, sys, time
from datetime import datetime, time as dtime
from pathlib import Path
from zoneinfo import ZoneInfo

H   = Path(SPOOR_HOME)
PY  = "/opt/homebrew/opt/python@3.12/bin/python3.12"
LOG = H / "tns_daily.log"
TAPE = H / "DX_optprint_pertrade_fwd.csv"
ET  = ZoneInfo("America/New_York")
DRY = "--dry-run" in sys.argv

OPEN_ET  = dtime(9, 30)
CLOSE_ET = dtime(16, 5)          # a few minutes past the bell for late prints
MAXSYM   = "6000"                # RAISED 2026-11-14 from 3000. Measured ceiling 6,936.
# The old comment estimated 3,000 as ~60 names. MEASURED on the 2026-11-13 run it
# is 1,530 symbols for 19 names = ~80 each (both sides, 3 expiries), so 3,000 was
# ~37 names. 21 new names enter the window in the week of 11-16 against 17 still
# held = 38, so 3,000 would have BOUND ON MONDAY and the collector drops whatever
# does not fit - and dxFeed TimeAndSale keeps only ~4 days, so a dropped name is
# gone permanently. 6,000 is ~75 names with 13% headroom under the measured
# ceiling; the January wave projects ~320 events on 30 dates and will want ~86.
#
# BOTH SIDES ARE KEPT DELIBERATELY. Trimming to calls would have carried ~2.7x
# more names, and was rejected. The user, 2026-11-14: "We will also need puts."
# Three things need put flow and none can be backfilled later:
#   the DOWN arm (FROZEN_conflict.md), which does not exist yet
#   the conflict veto, which detects a signal resolving in two directions at once
#   V2 in FROZEN_dormant_long.md, the short put as a bullish leg
# A month collected calls-only is a month in which none of the three is testable.

# (script, args, timeout seconds, stdout lines to copy into the log)
STEPS = [
    # earn_forward.py FIRST: it supplies the CONFIRMED anchor dates that
    # roll_watch.py now selects on. Added 2026-11-14 after projected anchors were
    # measured wrong for 14 of 17 names (-14 to +8 days). A stale file means
    # roll_watch skips names for want of a date, so this must run before it and
    # every day - confirmed dates move as companies announce.
    # occ_daily.py FIRST and unconditionally. OCC series-search is a CURRENT
    # SNAPSHOT - every date parameter is silently ignored - so a day not collected
    # is lost permanently, exactly like the tape. It is also the only UNAMBIGUOUS
    # open interest available: we choose the read time and record it, where the
    # dxFeed candle's OI field carries no sample time at all (AMENDMENT 11).
    # Free, unauthenticated, ~0.4s per underlying; 17 names took 13 seconds.
    ("occ_daily.py",     [],                                  300, 3),
    ("earn_forward.py", [],                                  420, 5),
    ("cal_sweep.py",   ["--budget", "420", "--max", "400"], 600, 4),
    ("daily_patch.py", [],                                  900, 4),
    ("roll_watch.py",  [],                                  120, 6),
]

def log(msg):
    line = f"{datetime.now(ET):%Y-%m-%d %H:%M:%S ET}  {msg}"
    print(line, flush=True)
    with open(LOG, "a") as fh:
        fh.write(line + "\n")

def rows():
    try:
        with open(TAPE) as fh:
            return sum(1 for _ in fh) - 1
    except FileNotFoundError:
        return 0

def run_steps(steps):
    """Shared by the pre-open steps and the post-close OI/clean steps."""
    for script, args, timeout, keep in steps:
        cmd = [PY, str(H / script)] + args
        log(f"RUN   {script} {' '.join(args)}")
        if DRY:
            continue
        t0 = datetime.now(ET)
        try:
            r = subprocess.run(cmd, cwd=H, capture_output=True, text=True, timeout=timeout)
            dt = (datetime.now(ET) - t0).total_seconds()
            log(f"DONE  {script}  exit {r.returncode}  {dt:.0f}s")
            for ln in [x for x in r.stdout.splitlines() if x.strip()][-keep:]:
                log("      " + ln)
            if r.returncode != 0:
                for ln in r.stderr.splitlines()[-3:]:
                    log("      ERR " + ln)
        except subprocess.TimeoutExpired:
            log(f"  TIMEOUT {script} after {timeout}s - killed. Partial work is kept.")


def post_close():
    """OI then CLEAN. Runs on EVERY path, including the one where the collector
    never started or died. The user, 2026-11-13: "Collect and clean
    TimesAndSales only, with daily OI and OPRA codes."

    TimeAndSale carries codes, aggressor_side, spread_leg and NBBO at 100% but
    has NO open_interest - an end-of-day published figure that lives only on the
    daily Candle - so the tape alone cannot say whether a print OPENED or
    CLOSED a position.
      tns_backfill.py  top up the tape from dxFeed's ~4-day TimeAndSale
                       history, so a crashed collector is not a lost session
      tns_under.py     1-MINUTE underlying bars - needed for spot AT THE TIME
                       and to tell an informed buy from a reaction to a stock
                       move that already happened
      tns_oi.py        daily OI/volume/IV for every contract in the tape
      tns_clean.py     prints -> ORDERS, leg type from the OPRA code, dOI joined
      tns_cases.py     ANCHORS and OUTCOMES. Most rows read PENDING on any
                       given day - the anchor is still ahead. That is the
                       normal state of a FORWARD corpus, not a failure; the
                       outcome arrives when the event does, and this step
                       running DAILY is what makes it arrive by itself.
    These MUST run even when nothing was collected: on 2026-11-13 the collector
    died at 09:33 and the tape still held 5h of prints from a hand restart that
    needed OI attached. An early return that skipped them would have left the
    product half built on exactly the day it mattered.
    """
    if DRY:
        log("DRY RUN - tns_oi.py / tns_clean.py not started"); return
    # 2026-12-02 CORRECTION: dxFeed TimeAndSale history now reaches ONLY THE CURRENT SESSION (probed on SPY/QQQ/AEO options; the Dec 1 backfill returned 1 print). A missed day must come from IB: ib_tns_day.py. The "4 days" below is history.
    # 4 DAYS, not 3 - changed 2026-11-13. dxFeed TimeAndSale history runs ~4 days
    # and the collector has been dying minutes after the open (code 1 at 09:33 on
    # 2026-11-13, 57 trades of a 6.6h session). The backfill recovered that day
    # ENTIRELY - 16,201 prints, 09:00-16:00 ET - so a crash costs nothing PROVIDED
    # this step reaches back far enough. 3 days left no margin for a weekend plus
    # one failed run; 4 uses the whole window.
    # pdufa_cal.py - WEEKLY, Mondays, and POST-CLOSE. Added 2026-11-16.
    # It feeds roll_watch.py's DOCKET pass the NEXT morning, so it does not need
    # to be in the pre-open chain - and must not be. A full EDGAR sweep measured
    # ~100s for 30 days / 60 docs on 2026-11-16, so the standing 180/400 sweep is
    # 8-12 minutes against a pre-open window with roughly 6 minutes of slack.
    # Post-close has no deadline.
    # WEEKLY because PDUFA dates are set once by the FDA and disclosed months
    # ahead. Earnings dates move as companies announce and are swept daily;
    # these do not. NEVER SHRINK inside pdufa_cal.py means a failed Monday costs
    # a week of new filings, not the existing calendar.
    if datetime.now(ET).weekday() == 0:
        run_steps([("pdufa_cal.py", ["180", "400"], 900, 8)])
    else:
        log("SKIP  pdufa_cal.py (weekly, Mondays only)")
    run_steps([("tns_backfill.py", ["4"],  900,  4),
               ("tns_under.py",    ["30"], 900,  4),
               ("tns_oi.py",       [],     900,  4),
               # oi_refetch.py RE-READS and OVERWRITES, which tns_oi.py cannot:
               # it is append-only and skips any (contract,date) already on file.
               # Measured 2026-11-14: that left 25.8% of provably-traded sessions
               # with NO row at all, plus 278 values simply wrong on the first read.
               # Neither failure is detectable without a second read. It writes
               # tns_oi.refetch.csv and changes nothing in place - review and swap.
               ("oi_refetch.py",   ["tns_oi.csv", "20"], 900, 6),
               ("tns_clean.py",    [],     300, 14),
               ("tns_cases.py",    [],     900, 10)])
    log("=== run_tns done (collect + OI + clean) ===")


def main():
    log("=== run_tns start ===")
    run_steps(STEPS)

    now = datetime.now(ET)
    if "--now" not in sys.argv and now.time() < OPEN_ET:
        wait = (datetime.combine(now.date(), OPEN_ET, ET) - now).total_seconds()
        log(f"waiting {wait/60:.0f} min for the open")
        if not DRY:
            time.sleep(wait)
    if datetime.now(ET).time() >= CLOSE_ET:
        log("past the close already - nothing to collect")
        post_close(); return

    before = rows()
    secs = (datetime.combine(datetime.now(ET).date(), CLOSE_ET, ET)
            - datetime.now(ET)).total_seconds()
    log(f"RUN   collect_tns.py WATCH_forward.txt  for {secs/3600:.1f}h "
        f"(tape has {before} rows)")
    if DRY:
        log("DRY RUN - collector not started")
        post_close(); return
    # NEVER PIPE WITHOUT READING - fixed 2026-11-13. stdout=PIPE with no
    # reader meant that when the collector exited on its own, only the return
    # code was logged and the TRACEBACK WAS DISCARDED. On 2026-11-13 it died
    # at 09:33 ET with "code 1" and no explanation, losing ~5h of the session
    # INCLUDING the 09:30-10:00 half-hour, which is the busiest of the day.
    # CORRECTION, same day: that session is RECOVERABLE. dxFeed TimeAndSale is
    # live-only, but IB reqHistoricalTicks serves option ticks ~4.9 weeks back
    # (verified on ZM 261127 C100: 21 ticks, 09:30-14:30 ET, same afternoon).
    # The deadline is the CONTRACT, not the vendor - an expiry dies about a
    # week after it passes and then resolves to nothing, so a dxFeed gap must
    # be backfilled from IB within days. What IB gives up is the uppercase I
    # code, which after the 2026-11-13 leg_type fix costs nothing.
    # A file also removes the 64KB pipe-fill deadlock risk on a 6.6h run.
    clog = H / ("tns_collector_%s.log" % datetime.now(ET).date().isoformat())
    cfh = open(clog, "a")
    # RESTART ON EARLY EXIT - added 2026-11-19. The DXLink websocket dropped
    # (WebSocketNetworkError) at 14:23 ET on 11-17 and 14:56 ET on 11-18, and
    # this script used to treat ANY exit as the end of the day: it ran the
    # post-close steps an hour before the bell, so the last hour was only
    # recovered by the NEXT day's 4-day backfill (11-18 15:00-16:00 ET: 313
    # prints vs ~1,400 normal). Now an exit before CLOSE_ET restarts the
    # collector, up to MAX_RESTARTS times, 30 s apart.
    MAX_RESTARTS = 10
    restarts = 0
    while True:
        secs = (datetime.combine(datetime.now(ET).date(), CLOSE_ET, ET)
                - datetime.now(ET)).total_seconds()
        if secs <= 0:
            log("collector stopped at the close"); break
        p = subprocess.Popen([PY, str(H / "collect_tns.py"), "WATCH_forward.txt", MAXSYM],
                             cwd=H, stdout=cfh, stderr=subprocess.STDOUT, text=True)
        try:
            p.wait(timeout=secs)
            log(f"collector exited on its own, code {p.returncode}  -> {clog.name}")
            if p.returncode:
                cfh.flush()
                tailn = [x for x in clog.read_text().splitlines() if x.strip()][-15:]
                log("  --- collector output, last 15 lines ---")
                for ln in tailn: log("    " + ln)
            if restarts >= MAX_RESTARTS:
                log(f"  {restarts} restarts used - giving up, running post-close now"); break
            restarts += 1
            log(f"  RESTARTING collector in 30 s (restart {restarts} of {MAX_RESTARTS})")
            time.sleep(30)
        except subprocess.TimeoutExpired:
            # SIGINT, not SIGTERM. Python's default SIGTERM handler exits without
            # running finally blocks, so collect_tns would lose whatever is in its
            # buffer since the last 200-trade flush. SIGINT raises KeyboardInterrupt,
            # which it already catches, and its finally: flushes and closes the file.
            p.send_signal(signal.SIGINT)
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                p.kill()
                log("  collector ignored SIGTERM and was killed")
            log("collector stopped at the close")
            break
    after = rows()
    log(f"collected +{after - before} trades, tape now {after} rows")

    # ---- POST-CLOSE: OI, then CLEAN ------------------------------------
    # The user, 2026-11-13: "Collect and clean TimesAndSales only, with daily
    # OI and OPRA codes." TimeAndSale carries codes, aggressor_side,
    # spread_leg and NBBO at 100% but has NO open_interest - that is an
    # end-of-day published figure living only on the daily Candle - so the tape
    # alone cannot say whether a print OPENED or CLOSED a position. These two
    # steps complete the product:
    #   tns_oi.py     daily OI/volume/IV for every contract seen in the tape
    #   tns_clean.py  prints -> ORDERS, leg type from the OPRA code, dOI joined
    # Run AFTER the close so the session's candle is final; tns_oi.py discards
    # the live candle for that reason.
    post_close()

if __name__ == "__main__":
    main()
