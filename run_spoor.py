"""Daily Spoor runner. Scheduled by com.local.spoor, Mon-Fri after the US close.

The freeze agreed on 2026-10-26 only works if the forward record actually
accumulates. 97 names x one window x a 1-in-110 base rate is 0.9 expected
events, so the discard rule needs months of unbroken daily scans. Running it
by hand was the single thing blocking the whole theme.

ORDER MATTERS:
  1. collect_equity.py --refresh 5   today's daily bar, so resolve.py can see
                                     gaps. HANGS DURING MARKET HOURS - skipped
                                     before 16:05 ET, measured 2026-10-26.
  2. collect_live.py                 today's option tape for the universe
  3. scan2.py                        the production screen; rewrites same-date
                                     rows in snapshots/fires.csv
  4. resolve.py --refresh            FRIDAYS ONLY. Re-pulls EDGAR and scores
                                     fires whose windows have closed.

EVERY STEP IS TIMEOUT-BOXED. The DXLink streamer hangs rather than erroring:
collect_mine.py stalled at 800/1365 on 2026-10-25 and collect_equity.py hangs
outright if it runs while the market is open. A scheduled job that blocks for
ever is worse than no job, so a step that overruns is killed and the next one
still runs. All four write incrementally, so a killed step keeps its progress.

Usage:  python3.12 study/spoor/run_spoor.py [--dry-run]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

H = Path(SPOOR_HOME)
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
LOG = H / "spoor_daily.log"
ET = ZoneInfo("America/New_York")
DRY = "--dry-run" in sys.argv

# (script, args, timeout seconds, needs the market closed, blocks the rest,
#  how many stdout lines to copy into the log)
#
# collect_live.py BLOCKS the steps after it. On the first run, 2026-10-26, it
# was given 1500s, covered 516 of 1067 names - the universe is walked in sorted
# order, so that is A through K - and was killed. scan2.py then scanned the half
# panel and wrote a 33-fire day, all of them A-K, over the real record. A
# partial panel must never reach the scan: the scan REPLACES that date's rows.
# 516 names in 1500s is 20.6/min, so the full universe needs ~52 min; 4800s
# leaves margin for a slow session without running past the next morning.
STEPS = [
    ("collect_equity.py", ["--refresh", "5"], 1200, True,  False, 3),
    # 4800 -> 7200 on 2026-12-02: Nov 30 took 4581s with no retries, and
    # collect_live.py now re-tries failed names at the end (see RETRY there).
    ("collect_live.py",   [],                7200, False, True,  3),
    ("scan2.py",          [],                 900, False, False, 3),
    # The funnel: every EDGAR event in the forward window, attributed to the
    # stage that lost it - GATE, PHASE1, PHASE2, NOT_SCANNED - or CAUGHT.
    # --refresh re-pulls EDGAR for the whole scanned universe at 0.25s a name,
    # so budget 5-10 min. Running it on fires only would be fast and useless:
    # a miss by definition never fired, and misses are the point.
    ("attribute.py",      ["--refresh"],     2400, False, False, 22),
    # Did the events PAY, and could we have traded them? attribute.py says
    # where each one was lost; this says whether losing it mattered. Most
    # misses do not: of 14 events on 2026-10-26, three rose and two of those
    # had zero option volume. Prints the denominator too - how many sub-floor
    # names had no event - because "lower the floor" is only cheap if you
    # forget what the floor is keeping out.
    ("daily_report.py",   [],                 300, False, False, 30),
    # Phase-2 discriminator 6, the only one that reads the UNDERLYING rather
    # than the option tape - and therefore the only one that can genuinely
    # multiply with phase 1. Discriminators 1, 3 and 4 are all functions of the
    # same tape mb34 already sees, so their evidence does not compound.
    ("sector_check.py",   [],                 600, False, False, 40),
    # THE PUT SIDE, added 2026-10-30. Everything above is calls only - the live
    # panel holds 120,604 calls and ZERO puts - so a down-move footprint is
    # invisible to the rest of this job by construction.
    #
    # Snapshots the out-of-the-money PUT ladder on every name whose next 8-K
    # 2.02 is estimated within four days, while the chains are still live.
    # Retrospective measurement is impossible: expired contracts are not
    # served, and the weeklies carrying the action around any past earnings
    # date are gone. Forward is the only direction this can be collected.
    #
    # Why it earns a slot. GOOG and INTC both crashed after reporting, and both
    # showed the same thing in the session BEFORE the release - a range of
    # dormant far-OTM put strikes going from no volume to heavy volume. Bought
    # across the whole ladder those sessions returned 8.5x and 12.7x.
    # First live denominator, 2026-10-30: of 228 names reporting within four
    # days, 37 had any measurable ladder and the MEDIAN had ONE active strike.
    # Nine or more strikes - GOOG's level - appeared in 8% of them.
    # The RATIO does not discriminate (49% reach GOOG's max vol/OI, 14% reach
    # INTC's 43x); the BREADTH does. That is the opposite of what ACC and
    # otm_share measure, which is why this is worth its own collection.
    #
    # It writes ladder_YYYY-MM-DD.csv and reads nothing the rest of the job
    # writes, so a failure here cannot corrupt the scan or the funnel.
    ("ladder.py",         ["4"],             1800, False, False, 12),
]
FRIDAY_STEPS = [("resolve.py", ["--refresh"], 1200, False, False, 3)]


def log(msg):
    line = f"{datetime.now(ET):%Y-%m-%d %H:%M:%S ET}  {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def main():
    now = datetime.now(ET)
    log(f"=== run_spoor start  {now:%A}  (local {datetime.now():%H:%M %Z})")

    if now.weekday() >= 5:
        log("  weekend - nothing to do")
        return

    # 16:05 ET. Daily candles are not final at the bell and the equity refresh
    # hangs if the session is still open.
    closed = (now.hour, now.minute) >= (16, 5)
    if not closed:
        log(f"  market not closed yet ({now:%H:%M} ET) - skipping the equity refresh")

    steps = list(STEPS)
    if now.weekday() == 4:
        steps += FRIDAY_STEPS
        log("  Friday - resolve.py --refresh appended")

    blocked = None
    for script, args, timeout, needs_closed, blocks, tail_n in steps:
        if blocked:
            log(f"  SKIP  {script}  ({blocked} did not finish)")
            continue
        if needs_closed and not closed:
            log(f"  SKIP  {script}  (needs the market closed)")
            continue
        cmd = [PY, str(H / script)] + args
        if DRY:
            log(f"  DRY   {' '.join(cmd[1:])}  (timeout {timeout}s"
                f"{', BLOCKING' if blocks else ''})")
            continue
        t0 = datetime.now(ET)
        log(f"  RUN   {script} {' '.join(args)}")
        try:
            r = subprocess.run(cmd, cwd=H, capture_output=True, text=True,
                               timeout=timeout)
            dt = (datetime.now(ET) - t0).total_seconds()
            tail = [x for x in (r.stdout or "").splitlines()
                    if x.strip() and "Warning" not in x][-tail_n:]
            log(f"  DONE  {script}  exit {r.returncode}  {dt:.0f}s")
            for x in tail:
                log(f"        {x.strip()}")
            if r.returncode != 0:
                err = [x for x in (r.stderr or "").splitlines() if x.strip()][-3:]
                for x in err:
                    log(f"    ERR {x.strip()}")
                if blocks:
                    blocked = script
        except subprocess.TimeoutExpired:
            log(f"  TIMEOUT {script} after {timeout}s - killed. Its partial "
                f"output is kept on disk but is NOT a complete day.")
            if blocks:
                blocked = script
                log(f"  -> blocking the remaining steps: a partial panel must "
                    f"not be scanned, the scan replaces the day's record")
        except Exception as e:
            log(f"  FAILED  {script}: {type(e).__name__}: {e}")
            if blocks:
                blocked = script

    fires = H / "snapshots" / "fires.csv"
    if fires.exists():
        n = sum(1 for _ in fires.open()) - 1
        log(f"=== run_spoor done.  fires.csv {n} rows")
    else:
        log("=== run_spoor done.  fires.csv MISSING")


if __name__ == "__main__":
    main()
