"""DAILY quote sweep. Resolve the aggressor BEFORE the contract expires.

THE FAILURE THIS EXISTS TO STOP. An option order's aggressor can only be
resolved while its CONTRACT IS STILL LIVE: IB returns Error 200, no security
definition, for an expired option, so there is nothing to ask for
([[ib-tick-retention]]). Nothing was ever scheduled to do this, so on
2026-11-13 we found 2,401 orders in the sealed corpus whose 2026-11-13 expiry
had just passed - permanently unknowable - and 9,838 more with SEVEN DAYS left.
The user: "collect on schedule for god sake."

DO NOT SKIP ORDERS THAT dxFeed ALREADY QUOTES (decided 2026-11-17). A skip was
added and reverted the same night: on 78 prints checked against IB's full quote
sequence, 23 of the 43 that dxFeed signed BUY/SELL printed INSIDE the pre-trade
NBBO, dxFeed having moved its touched side to the trade price. dxFeed never
inverted a side, but its quote cannot be used for signing. Every order gets an
IB pre-trade quote. See the 2026-11-17 sections of study/themes/spoor.md.

dxFeed is not an alternative: TimeAndSale states the aggressor at 100% but
reaches only ~4 days, and bid/ask CANDLES bottom out at 1 minute and reproduce
the IB tick lean 61% of the time with a third of signs inverting
([[dxfeed-bidask-candles]]).

WHAT IT DOES. Scans every order tape for pre-anchor single-leg orders above
MINPREM with no resolved quote, drops those whose contract has expired, sorts
by DAYS TO EXPIRY ascending so the ones about to die go first, and writes a
worklist for fill_quotes_all.py.

CONTENTION AND STAGNATION GUARD. Two quote runs on the same IB connection
starve each other: measured 2026-11-13, a quote run got ZERO orders in 115s
while other collectors held IB, against 2.4s/order with IB to itself. They
share one resumable output file so there is no corruption risk, only waste.

But "another process is alive" is NOT the same as "work is happening". The same
day, fill_quotes_all.py connected and then blocked FOREVER on its first order
with no timeout - 0 quotes in 13 minutes, state SN. Three separate jobs failed
this way on 2026-11-13: the tape collector discarded its traceback,
com.local.spoor-parts had never once fired, and this script's own watchdog
(watch_fill.sh) was not running. **In every case the collection was fine and
the SUPERVISION was missing.** So the guard checks PROGRESS, not liveness:

  * competing run, output growing  -> SKIP, it is working
  * competing run, output STALLED  -> kill it and take over
  * nothing running                -> run

Usage: python3.12 quote_sweep.py [minprem] [--run]
       --run  also execute fill_quotes_all.py on the worklist
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, subprocess, sys
from collections import Counter
from datetime import date

H = pathlib.Path(SPOOR_HOME)
STALL_MIN = 15      # minutes of no new quotes before a live run counts as hung
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
MINPREM = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1][0].isdigit() else 5000.0
ORDER_TAPES = ["playground_orders.csv", "tns_orders.csv"]   # b1t2 REMOVED 2026-11-17 (user: forget B1/T2)
OUT = H / "QUOTE_SWEEP_worklist.csv"
COLS = ["sym","anchor","date","ts","expiry","strike","side","price","lots",
        "premium","n_prints","cond","leg_type","days_to_expiry"]

def nd(s):
    s = (s or "").strip()
    return "%s-%s-%s" % (s[:4], s[4:6], s[6:8]) if len(s) == 8 and s.isdigit() else s

def main():
    today = date.today()
    have = set()
    q = H / "IB_nbbo_perorder_oct26.csv"
    if q.exists():
        for r in csv.DictReader(q.open()):
            have.add((r["sym"], nd(r["date"]), r["ts"], nd(r["expiry"]),
                      r["strike"], r["side"]))
    B1T2_SCOPE = set()
    _ws = H / "CLEAN_SCHED_cases.csv"
    if _ws.exists():
        B1T2_SCOPE = {(r["sym"], r["anchor"]) for r in csv.DictReader(_ws.open())
                      if r.get("orders_file") == "playground_orders_b1t2.csv"}
    work, skipped = [], Counter()
    for tape in ORDER_TAPES:
        p = H / tape
        if not p.exists(): continue
        for r in csv.DictReader(p.open()):
            # the two tapes name the underlying differently: playground_orders
            # uses "sym", tns_orders uses "under". Same for the anchor, which
            # tns_orders does not have at all until its event is known.
            sym = r.get("sym") or r.get("under")
            if not sym: skipped["no underlying column"] += 1; continue
            anchor = r.get("anchor") or r.get("date")
            if "is_anchor" in r and r.get("is_anchor") not in ("0", "", None):
                skipped["anchor-day row"] += 1; continue
            # B1/T2 (2026-11-17): only the cases in the working set. All 247
            # B1/T2 cases is ~39k orders (~27h of IB); the 62 in
            # CLEAN_SCHED_cases.csv are the ones the user's files need.
            if tape == "playground_orders_b1t2.csv" and (sym, anchor) not in B1T2_SCOPE:
                skipped["b1t2 case outside working set"] += 1; continue
            # CALLS ONLY for B1/T2 (user: "do not spend many hours"). Scope is UP
            # and the frozen detector reads single-leg calls; the put veto is
            # withdrawn in FROZEN_dormant_long.md.
            if tape == "playground_orders_b1t2.csv" and r.get("side") != "C":
                skipped["b1t2 put (calls only)"] += 1; continue
            if r.get("leg_type") != "SINGLE": skipped["not single-leg"] += 1; continue
            try: pm = float(r.get("premium") or 0)
            except Exception: pm = 0
            if pm < MINPREM: skipped["below floor"] += 1; continue
            exp = nd(r.get("expiry"))
            try: ed = date.fromisoformat(exp)
            except Exception: skipped["bad expiry"] += 1; continue
            dte = (ed - today).days
            if dte < 1:
                skipped["CONTRACT EXPIRED - unresolvable forever"] += 1; continue
            k = (sym, nd(r["date"]), r["ts"], exp, r["strike"], r["side"])
            if k in have: skipped["already resolved"] += 1; continue
            work.append({"sym": sym, "anchor": anchor, "date": nd(r["date"]),
                         "ts": r["ts"], "expiry": exp, "strike": r["strike"],
                         "side": r["side"], "price": r.get("price",""),
                         "lots": r.get("lots",""), "premium": "%.0f" % pm,
                         "n_prints": r.get("n_prints","1"), "cond": r.get("code") or r.get("cond",""),
                         "leg_type": "SINGLE", "days_to_expiry": dte})
    # THE ORDERING IS THE WHOLE POINT: soonest to expire goes first. Within an
    # expiry, OLDEST ORDER FIRST (added 2026-11-17): IB keeps option quote ticks
    # just under 5 weeks, so the oldest orders fall off the retention wall first.
    work.sort(key=lambda r: (r["days_to_expiry"], r["date"], -float(r["premium"])))
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
        for r in work: w.writerow(r)
    print("  QUOTE SWEEP %s   floor $%.0f" % (today.isoformat(), MINPREM))
    print("  unresolved orders on LIVE contracts: %d" % len(work))
    if work:
        u = Counter(r["days_to_expiry"] for r in work)
        print("  by days to expiry (soonest first - these die first):")
        for d in sorted(u)[:8]:
            print("     %3d days  %6d orders%s" % (d, u[d], "   <-- URGENT" if d <= 7 else ""))
    print("  skipped: %s" % dict(skipped.most_common(6)))
    lost = skipped.get("CONTRACT EXPIRED - unresolvable forever", 0)
    if lost:
        print("  *** %d orders are PAST EXPIRY and can never be resolved. That is" % lost)
        print("  *** the cost of a missed sweep, and it is why this runs daily. ***")
    print("  wrote %s" % OUT.name)
    if "--run" not in sys.argv or not work:
        return
    # ---- guard: is another quote run alive, and is it PROGRESSING? --------
    import time
    pg = subprocess.run(["pgrep", "-f", "fill_quotes_all"],
                        capture_output=True, text=True)
    pids = [x for x in pg.stdout.split() if x.strip()]
    if pids:
        q = H / "IB_nbbo_perorder_oct26.csv"
        age_min = (time.time() - q.stat().st_mtime) / 60 if q.exists() else 1e9
        if age_min < STALL_MIN:
            print("  SKIPPING: fill_quotes_all already running (pid %s) and the"
                  % ",".join(pids))
            print("  output grew %.1f min ago. Two runs on one IB connection" % age_min)
            print("  starve each other - measured 0 orders in 115s. Nothing lost:")
            print("  the worklist above is written and the next sweep picks it up.")
            return
        print("  competing run (pid %s) is STALLED - no new quotes for %.0f min"
              % (",".join(pids), age_min))
        print("  (>= STALL_MIN %d). Killing it and taking over." % STALL_MIN)
        for x in pids:
            subprocess.run(["kill", x])
        time.sleep(5)
    print("  running fill_quotes_all.py on the worklist", flush=True)
    subprocess.run([PY, str(H/"fill_quotes_all.py"), str(MINPREM),
                    OUT.name, "worklist"], cwd=H)

main()
