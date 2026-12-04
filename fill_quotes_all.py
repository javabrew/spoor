"""REAL prevailing NBBO for every large option print. NOTHING IS EVER INVENTED.

reqHistoricalTicks returns the LAST N ticks before endDateTime. Asking for
BID_ASK ending at 16:00 covers only the final minutes of a session, which is
why 966 of 967 FFIV prints came back empty. The only correct way is one request
per trade, ending AT that trade's timestamp.

THE RULE THIS FILE ENFORCES: a missing quote is written as EMPTY with a reason
in `quote_src`. It is never filled with a midpoint, a neighbouring quote, the
trade price, or an interpolation. Downstream must treat empty as UNKNOWN and
never as a number. Generalised from fill_quotes.py, which was hardcoded to FFIV.

  quote_src   REAL              a quote at or before the trade was returned
              NO_CONTRACT       IB could not qualify the option (expired)
              NO_QUOTE          request returned nothing at or before the trade
              ERROR:<type>      request raised

  aggr        LONG / SHORT      see aggr_rule.py (at/through a side, else within 1c,
                                nearer side when both are within 1c)
              INSIDE            strictly between bid and ask - UNCLASSIFIABLE
              OUTSIDE           outside the spread, e.g. a negotiated block
              ""                no quote, so no classification

Only orders >= $25k premium are backfilled: the small ones are not the question
and 31k requests would be a pacing violation.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio as _aio, csv, datetime as _dt, os, pathlib, sys
from collections import defaultdict
from ib_insync import IB, Option
sys.path.insert(0, SPOOR_HOME)
from aggr_rule import aggr as _aggr

H = pathlib.Path(SPOOR_HOME)
TAPES = ["ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
         "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"]
DST = H/"IB_nbbo_perorder_oct26.csv"
# RAISED 25k -> 100k and restricted to UP10/FLAT cases 2026-11-08 06:40.
# With four collectors holding IB connections the quote run was STARVED: 4
# orders in 31 minutes (~7.8 min each) against ~10.6s when it ran alone. At
# that rate 1,086 orders never finish. $100k on UP10+FLAT cases is 170 orders -
# the largest and most informative, and the only cases analyze114.py scores.
# Rows already written below the new threshold are KEPT; this narrows new work.
# FLOOR IS AN ARGUMENT. The user 2026-11-08: "Don't rely, COLLECT."
# Staged so tuning is not blocked: $5k first (384 orders, ~1.2h), then $0
# (4,800 orders, ~14.7h). The file is resumable, so stage 2 only fetches what
# stage 1 did not. One request per ORDER - every print in an order shares the
# instant and contract, so the quote is identical.
TICK_TIMEOUT = 20          # seconds for ONE BID_ASK request
MINPREM = float(sys.argv[1]) if len(sys.argv) > 1 else 5000.0
POOL_ARG = sys.argv[2] if len(sys.argv) > 2 else None
MODE     = sys.argv[3] if len(sys.argv) > 3 else "prem"      # "prem" | "lots"
COLS = ["sym","anchor","date","ts","expiry","strike","side","price","size",
        "n_prints","exch","cond","order_prem","bid","ask","aggr","lean","quote_src"]

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

if MODE == "worklist":
    import json as _j0
    _BANDOF = {(c["sym"],c["anchor"]): c.get("segment","?")
               for c in _j0.load(open(H/"TARGET_fires_up10.json"))}
    WL = list(csv.DictReader(open(H/POOL_ARG)))
    work = []
    for r in WL:
        rep = dict(r)
        rep["order_prem"] = "%.0f" % f(r.get("premium"))
        rep["size"] = "%.0f" % f(r.get("lots"))
        rep["n_prints"] = r.get("n_prints","1")
        rep["exch"] = ""; rep["cond"] = ""
        rep["_band"] = _BANDOF.get((r["sym"],r["anchor"]),"?")
        rep["date"] = r["date"].replace("-","")
        rep["expiry"] = r["expiry"].replace("-","")
        work.append(rep)
    print("  worklist: %s — %d orders, %d cases"
          % (POOL_ARG, len(work), len({(r["sym"],r["anchor"]) for r in work})), flush=True)
else:
    work = None

rows = []
for t in TAPES:
    try:
        for r in csv.DictReader(open(H/t)): rows.append(r)
    except FileNotFoundError: pass
# order = every print sharing (date, ts, expiry, strike, side) within a case
grp = defaultdict(list)
for r in rows:
    grp[(r["sym"],r["anchor"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"])].append(r)
# ONE REQUEST PER ORDER, not per print. Every print in an order shares
# (date, ts, expiry, strike, side) by definition, so the prevailing quote is
# identical for all of them. Per-print was 1,784 requests at ~25s each = 12h;
# per-order is 199. The quote is not approximated - it is the same quote.
import json as _json
POOLF = (POOL_ARG if MODE != "worklist" else "MIXED_tick_pre4_allbands_open.json") \
        or "MIXED_tick_pre4_allbands_open.json"
if MODE == "worklist":
    _SKIP_BUILD = True
_S = {(c["sym"],c["anchor"]): c for c in _json.load(open(H/POOLF))}
print("  pool: %s (%d cases)" % (POOLF, len(_S)), flush=True)
# UP10 first, then UP_SOME, then the big-move controls, then FLAT. A 13-hour
# run that resolves the target band in the first third is worth more than one
# that finishes FLAT first.
BAND_ORDER = {"UP10":0,"UP_SOME":1,"DOWN10":2,"DN_SOME":3,"FLAT":4}
def _keep(sym, anch):
    return (sym,anch) in _S
def _anchor_iso(d):
    return "%s-%s-%s" % (d[:4],d[4:6],d[6:8]) if len(d)==8 and "-" not in d else d[:10]
if MODE != "worklist":
    work = []
    for k, g in grp.items():
        if not _keep(k[0], k[1]): continue
        # PRE-ANCHOR ONLY. The anchor session is the outcome, never an input.
        if _anchor_iso(k[2]) >= k[1]: continue
        prem = sum(f(x["prem"]) for x in g)
        lots = sum(f(x["size"]) for x in g)
        if MODE == "lots":
            if lots < MINPREM: continue
        elif prem < MINPREM: continue
        rep = dict(max(g, key=lambda x: f(x["size"])))   # largest print represents it
        rep["order_prem"] = "%.0f" % prem
        rep["size"] = "%.0f" % sum(f(x["size"]) for x in g)   # ORDER size, not print
        rep["n_prints"] = str(len(g))
        rep["_band"] = _S[(k[0],k[1])].get("segment","FLAT")
        work.append(rep)
    _PRI={ (c["sym"],c["anchor"]): i for i,c in enumerate(_json.load(open(H/POOLF))) }
    # the pool file's own order is the priority order when it carries one
    # ORDERING: OLDEST TRADE DATE FIRST. Changed 2026-11-13.
# It was (BAND_ORDER, -premium), i.e. UP10 cases first, which made quote
# coverage DEPEND ON THE OUTCOME: UP10 reached 11.5% coverage against DOWN10's
# 6.0%, and a detector that needs a quote to fire could then only fire on the
# better-covered arm. That turned a real 1.29x into a reported 2.30x
# ([[quote-coverage-selected-on-outcome]]). Any outcome-aware sort has the same
# effect at partial completion, which is the only state this job is ever in.
# Trade date is outcome-neutral AND matches the binding deadline: IB serves
# ~6 weeks of option ticks measured from the TRADE date, so the 2026-10-06 rows
# expire around 2026-11-17 while the 2026-10-29 rows survive to ~2026-12-10.
# Oldest-first spends the window on the rows about to become unrecoverable.
# ORDERING: EXPIRY FIRST, then trade date. Changed 2026-11-14.
#
# Two deadlines govern this job and only one binds:
#   TRADE-DATE RETENTION - IB serves option ticks ~6 weeks from the TRADE.
#       The oldest rows here are 2026-10-06, 39 days old against ~42, and they
#       are already DONE at ~100%.
#   CONTRACT EXPIRY - IB cannot resolve a contract once it has expired and aged
#       out, roughly a week after expiry. THIS IS THE REAL DEADLINE.
#
# Measured 2026-11-14: 49,156 of the 52,571 remaining orders (94%) sit on the
# 2026-11-20 expiry, which dies around 2026-11-27. The other 3,415 are on
# 2026-12-18 and have until mid-January. Sorting by trade date interleaved them
# and spent time on December rows in no danger while November rows aged.
#
# Still OUTCOME-NEUTRAL, which the previous comment explains at length: the
# original sort was (BAND_ORDER, -premium) i.e. UP10 cases first, and that made
# quote coverage depend on the outcome - 11.5% on UP10 against 6.0% on DOWN10 -
# which turned a real 1.29x into a reported 2.30x
# ([[quote-coverage-selected-on-outcome]]). Expiry and trade date are both
# properties of the contract, not of what happened afterwards.
work.sort(key=lambda r: (r["expiry"], r["date"], r["sym"], -f(r["order_prem"])))
from collections import Counter as _C
print("  %d pre-anchor ORDERS >= $%s premium (one request each, not per print)"
      % (len(work), f"{MINPREM:,}"), flush=True)
print("  by band, in run order: %s"
      % dict(_C(r["_band"] for r in work)), flush=True)

done = {}
if DST.exists():
    for r in csv.DictReader(open(DST)):
        if r.get("quote_src"):
            done[(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"],r["price"])] = r
print("  %d prints already have a resolved quote" % len(done), flush=True)

# A single connect attempt killed pass 1 on 2026-11-08 07:3x: with four
# collectors already holding IB connections the connect timed out and the whole
# run died with asyncio.CancelledError. Retry instead - the run is resumable so
# a late start costs nothing.
ib = IB()
for _try in range(1, 13):
    try:
        ib.connect("127.0.0.1", 7497, clientId=180+_try, readonly=True, timeout=45)
        print("  connected on attempt %d (clientId %d)" % (_try, 180+_try), flush=True)
        break
    except Exception as _e:
        print("  connect attempt %d failed (%s) - retrying in 30s"
              % (_try, type(_e).__name__), flush=True)
        ib.sleep(30) if hasattr(ib, "sleep") else __import__("time").sleep(30)
else:
    raise SystemExit("  could not connect to IB after 12 attempts - giving up cleanly")
cache = {}
def contract(sym, exp, k, right):
    key = (sym, exp, k, right)
    if key in cache:
        return cache[key]          # only SUCCESSES are ever cached
    for _a in range(2):
        try:
            q = ib.qualifyContracts(Option(sym, exp, float(k), right, "SMART",
                                           currency="USD", multiplier="100"))
            if q:
                cache[key] = q[0]; return q[0]
        except Exception:
            pass
        ib.sleep(1.0)
    return None                    # NOT cached - retried on the next order

# PRESERVE ALREADY-RESOLVED QUOTES OUTSIDE THIS RUN'S SCOPE.
# DST is opened with "w" and only rows in `work` are written, so running with a
# premium floor used to DISCARD every quote resolved below it. On 2026-11-08 that
# would have destroyed 4,679 rows. Rows in `done` whose key is not in this run's
# work set are written back first.
# WRITE BACK **EVERY** ALREADY-RESOLVED QUOTE FIRST, then only append NEW ones.
# The previous version preserved rows OUTSIDE the run's scope and left in-scope
# rows to the main loop - so killing the job before the loop reached them LOST
# them. Two restarts on 2026-11-08 shed quotes 4,915 -> 4,649 and dropped PLAY80
# coverage from 37/103 to 11/103 before it was noticed. A kill must never be
# able to destroy a resolved quote.
fh = open(DST, "w", newline="")
w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader()
for _k, _r in done.items():
    w.writerow({c: _r.get(c,"") for c in COLS})
fh.flush()
print("  wrote back ALL %d already-resolved quotes before starting" % len(done), flush=True)
stat = defaultdict(int)
BAD_RUN_LIMIT = 25        # consecutive hard failures tolerated before aborting
_bad = 0
for i, r in enumerate(work):
    if not ib.isConnected():
        print("\n  IB DISCONNECTED after %d orders - stopping so the queue is not\n"
              "  burned against a dead socket. Resolved rows are already written;\n"
              "  rerun when IB is back and it resumes where it left off." % i,
              flush=True)
        break
    key = (r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"],r["price"])
    if key in done:
        continue        # already written back above; re-writing would duplicate
        stat[done[key]["quote_src"]] += 1; continue
    out = {c: r.get(c,"") for c in COLS}
    out["bid"] = out["ask"] = out["aggr"] = ""
    c = contract(r["sym"], r["expiry"], r["strike"], r["side"])
    if c is None:
        out["quote_src"] = "NO_CONTRACT"
    else:
        try:
            # IB rejects a dashed DATE: Error 10314 wants yyyymmdd-hh:mm:ss
            # (UTC) or "yyyymmdd hh:mm:ss TZ". Sending "2026-10-07 14:22:25 UTC"
            # returns ZERO ticks on every request, which would have looked like
            # a universal NO_QUOTE rather than a format bug. Verified 2026-11-08.
            end = _dt.datetime.fromisoformat(r["ts"]).astimezone(
                      _dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
            # HARD TIMEOUT, added 2026-11-13. The old comment here said "NO
            # in-process timeout" because a ThreadPoolExecutor made every
            # request fail - true, but the wrong conclusion. ib.run(wait_for(
            # ...Async())) stays on the thread owning the event loop AND bounds
            # the call; collect_b1.py has used exactly this since 2026-11-11.
            #
            # WITHOUT IT THE RUN DIES SILENTLY. On 2026-11-13 the sealed
            # backfill connected, logged "wrote back ALL 8483", and then blocked
            # FOREVER on its first order - 0 quotes in 13 minutes, process state
            # SN (sleeping). It flushes per order, so zero rows meant zero
            # orders, not slow progress. The fallback was watch_fill.sh
            # restarting on log stagnation, and watch_fill.sh was not running.
            # A bounded request turns a fatal hang into one NO_QUOTE.
            try:
                ba = ib.run(_aio.wait_for(
                        ib.reqHistoricalTicksAsync(c, "", end, 10, "BID_ASK",
                                                   useRth=True),
                        timeout=TICK_TIMEOUT)) or []
            except (_aio.TimeoutError, TimeoutError):
                print("    tick timeout %s %s" % (getattr(c,"localSymbol",""), end), flush=True)
                # ABORT ON A DEAD FEED - added 2026-11-13.
                # TWS stays CONNECTED through its nightly reset: the account and
                # server time still answer while reqHistoricalTicks serves
                # NOTHING. A timeout then writes quote_src=NO_QUOTE, and rows
                # already written are SKIPPED on later runs - so a dead feed
                # silently retires orders for good. Verified 2026-11-13 02:10 ET:
                # 7 of 7 probes timed out, including a contract we already hold
                # REAL quotes for. Consecutive timeouts mean the FEED, not the
                # contract. Same failure class as NETFAIL_MAX in hist_pull_multi.
                globals()["_CONSEC_TO"] = globals().get("_CONSEC_TO", 0) + 1
                if globals()["_CONSEC_TO"] >= 8:
                    raise SystemExit(
                        "ABORTING: %d consecutive tick timeouts - the IB feed is "
                        "not serving historical ticks (TWS nightly reset, or a "
                        "logged-out session). NOTHING was marked NO_QUOTE, so "
                        "every order stays retryable. Restart TWS and re-run."
                        % globals()["_CONSEC_TO"])
                ba = []
            if ba: globals()["_CONSEC_TO"] = 0
            ba = [x for x in ba if x.time.isoformat() <= r["ts"]]
            if not ba:
                out["quote_src"] = "NO_QUOTE"
            else:
                q = ba[-1]; b, a = q.priceBid, q.priceAsk
                if not (b and a and a >= b):
                    out["quote_src"] = "NO_QUOTE"
                else:
                    px = f(r["price"])
                    out["bid"], out["ask"], out["quote_src"] = b, a, "REAL"
                    # AGGRESSOR DIRECTION = whether the INITIATOR went LONG or
                    # SHORT the option. At the ask the aggressor BOUGHT (long);
                    # at the bid the aggressor SOLD (short). For a call that is
                    # bullish conviction vs someone writing with urgency - the
                    # distinction the whole detector turns on.
                    # ONE shared rule, aggr_rule.py (fixed 2026-11-17: the old
                    # inline version tested the ask first and called at-bid
                    # prints in 1c markets, and mid prints in 2c markets, LONG).
                    out["aggr"] = _aggr(px, b, a)
                    # CONTINUOUS LEAN, -1 at the bid to +1 at the ask. A binary
                    # at-ask/at-bid test signs only ~18% of large orders because
                    # 82% print inside the spread; the lean signs every quoted
                    # order and keeps a genuine mass near 0 for midpoint fills.
                    # Price-improvement auctions (code 'a') print inside BY
                    # DESIGN, so expect those to cluster near zero.
                    mid = (a + b) / 2.0
                    half = (a - b) / 2.0
                    out["lean"] = round((px - mid)/half, 4) if half > 0 else ""
        except Exception as e:
            out["quote_src"] = "ERROR:%s" % type(e).__name__
    if out["quote_src"] in ("NO_CONTRACT",) or out["quote_src"].startswith("ERROR:"):
        _bad += 1
        if _bad >= BAD_RUN_LIMIT:
            print("\n  %d CONSECUTIVE failures - the feed is not healthy. Stopping\n"
                  "  rather than recording thousands of artifacts. NOT writing this\n"
                  "  run's failures." % _bad, flush=True)
            break
    else:
        _bad = 0
    # ONLY RESOLVED QUOTES ARE PERSISTED. A failure row is not a measurement,
    # and writing it makes `done` skip the order forever.
    if out["quote_src"] != "REAL":
        stat[out["quote_src"]] += 1
        continue
    stat[out["quote_src"]] += 1
    w.writerow(out); fh.flush()
    if (i+1) % 50 == 0:
        print("    %d/%d  %s" % (i+1, len(work), dict(stat)), flush=True)
fh.close(); ib.disconnect()
print("\n  wrote %s" % DST)
for k, v in sorted(stat.items(), key=lambda t:-t[1]):
    print("    %-16s %5d  (%4.1f%%)" % (k, v, 100*v/max(len(work),1)))
print("\n  EMPTY bid/ask means NO QUOTE WAS RETURNED. It is not a zero and not a")
print("  midpoint. Treat those prints as UNKNOWN side, never as a value.")
