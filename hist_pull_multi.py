"""Pull daily option candles for the H21+H25 out-of-sample test. 2023+2025.

DIFFERS FROM hist_pull.py IN TWO WAYS THAT MATTER:
  - stores ALL NINE candle fields, not three. The first pull kept only
    volume/open_interest/close and threw away count, vwap, bid_volume,
    ask_volume and imp_volatility. bid/ask volume is the ONLY direction
    signal obtainable before 2026 (no OPRA codes exist historically, they
    are per-print and the tick window is six weeks) and imp_volatility is
    what lets a fire be judged against the implied move instead of the
    base rate.
  - window is 10 pre-anchor sessions + anchor + 2 after. H21 needs 5
    consecutive dormant sessions BEFORE the build, and the "it stuck"
    clause reads OI at d+2. Six sessions cannot express either clause.

Per case: the FRONT monthly expiry after the anchor, both sides, a strike grid
around the prior close, over the 6 pre-anchor sessions plus the anchor and one
session after (the dOI lag needs OI(d+1), see [[oi-lag-and-missing-data]]).

WHY THE FRONT MONTHLY ONLY. Measured on 9 events across 2023-2025
(probe_hist_oi.py): the front monthly carries positive open interest on 86-97%
of contract-days, the back month on as few as 9%. A second expiry triples the
request count to add mostly empty rows.

SPLITS. Historical option symbols carry the strikes quoted AT THE TIME, but
equity closes are retroactively split-adjusted for some names and raw for
others ([[daily-option-candles-reach-back]]). So a grid built off the adjusted
close can probe strikes that never existed. Handled by trying scale 1 first and,
only for cases that returned NOTHING, retrying other scales.

THE SCALE LIST IS THE FIX THIS FILE EXISTS FOR. hist_pull.py documented a
retry at scales 2,3,4,5,10,20 and never implemented one - main() only ever
called collect(scale=1.0) - so every split name returned zero rows in
silence. AAON 2023-02-28 is the worked example: adjusted spot 54.38, real
2023 strikes 80/85/90, i.e. a 3-for-2. 1.5 was not even on the documented
list. Reverse splits need scales below 1, so those are in too.

RESUMABLE. One completion marker per case in hist_done_YEAR.csv, written only
after that case's rows are flushed. Rows append; the file is never rewritten.
A chunk that errors leaves its cases unmarked and they are retried next run.

Usage:  python3.12 study/spoor/hist_pull.py [YEAR] [--scales]
        --scales  retry low-coverage cases at other split scales
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, os, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2024
SRC  = H / (("hist_cases_2023_2024_2025_2026.json") if "--four" in sys.argv else ("hist_cases_2023_2025.json") if "--multi" in sys.argv else ("hist_cases_INSAMPLE.json") if "--insample" in sys.argv else ("hist_cases_SMOKE.json") if "--smoke" in sys.argv else ("hist_cases_%d.json" % YEAR))
OUT  = H / (("sched_daily_33sess_2023-2026.csv") if "--four" in sys.argv else ("sched_daily_12sess_2023-2025.csv") if "--multi" in sys.argv else ("hist_candles_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_candles_%d.csv" % YEAR))
DONE = H / (("hist_done_four.csv") if "--four" in sys.argv else ("hist_done_multi.csv") if "--multi" in sys.argv else ("hist_done_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_done_%d.csv" % YEAR))
TRY  = H / (("hist_tries_four.csv") if "--four" in sys.argv else ("hist_tries_multi.csv") if "--multi" in sys.argv else ("hist_tries_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_tries_%d.csv" % YEAR))
MAX_TRIES = 3
NETFAIL, NETFAIL_MAX = 0, 25   # consecutive chunk failures that abort the run
# Tried in order, most common corporate action first. A case takes the FIRST
# scale that returns rows; a wrong scale returns nothing at all rather than
# the wrong price region, because strikes that never existed have no candle.
SCALES = [1.5, 2.0, 3.0, 2.5, 4.0, 1.25, 5.0, 10.0, 20.0, 0.5, 0.25, 0.1]
BAND, CHUNK, TIMEOUT, BUDGET = 0.20, 100, 5.0, 75.0
QUIET = 3        # consecutive silent TIMEOUTs that end a chunk EARLY, and
                # only once something has already arrived. Breaking on the
                # FIRST gap collected 5 cases of 104.
COLS = ["sym","anchor","contract","expiry","strike","side","date","volume",
        "open_interest","close","count","vwap","bid_volume","ask_volume",
        "imp_volatility","open","high","low","scale"]
# getattr, not attribute access: a dxFeed Candle may omit a field entirely
# rather than set it to None, and one AttributeError kills a whole chunk.
XTRA = ["count","vwap","bid_volume","ask_volume","imp_volatility",
        "open","high","low"]
def num(v):
    try: return "" if v is None else float(v)
    except Exception: return ""

def third_friday_after(d):
    y, m = d.year, d.month
    for _ in range(4):
        f = date(y, m, 1)
        f += timedelta(days=(4 - f.weekday()) % 7 + 14)
        if f > d: return f
        m += 1
        if m > 12: y, m = y + 1, 1
    return None

def strikes(px):
    step = (0.5 if px < 25 else 1.0 if px < 100 else 2.5 if px < 250
            else 5.0 if px < 600 else 10.0)
    lo, hi, out = px * (1 - BAND), px * (1 + BAND), []
    k = round(lo / step) * step
    while k <= hi:
        out.append(round(k, 2) if step < 1 else round(k)); k += step
    return out

def syms_for(c, scale=1.0):
    e = third_friday_after(date.fromisoformat(c["anchor"]))
    if not e: return [], None
    px = (c.get("spot_prev") or c["spot"]) * scale
    return ([(".%s%s%s%g" % (c["sym"], e.strftime("%y%m%d"), sd, k), e, k, sd)
             for k in strikes(px) for sd in ("C", "P")], e)

async def collect(sess, work, w, fh, done, scale):
    global NETFAIL
    """work: list of (case, symlist, expiry). Symbols from many cases share one
    subscription - they are keyed back by event_symbol."""
    # DEDUP ON KEY FIRST. bycase is keyed on (sym, anchor); two cases sharing
    # a key append their symbols twice and the write loop below then emits
    # each row len(dupes)**2 times. Seen in the smoke run: 50 real rows
    # written as 200. The case builder dedups, so this is belt and braces.
    _seen, _w = set(), []
    for c, sl, e in work:
        k = (c["sym"], c["anchor"])
        if k in _seen: continue
        _seen.add(k); _w.append((c, sl, e))
    work = _w
    meta, bycase = {}, defaultdict(list)
    for c, sl, e in work:
        for s, ex, k, sd in sl:
            meta[s] = (c, ex, k, sd); bycase[(c["sym"], c["anchor"])].append(s)
    allsyms = list(meta)
    earliest = min(date.fromisoformat(c["pre"][0]) for c, _, _ in work)
    got = defaultdict(list)
    for i in range(0, len(allsyms), CHUNK):
        chunk = allsyms[i:i + CHUNK]; t0 = time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle(chunk, "1d",
                    start_time=datetime.combine(earliest - timedelta(days=3),
                                                datetime.min.time(), tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                quiet, anyrow = 0, False
                while time.time() - t0 < BUDGET:
                    try:
                        cd = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                    except asyncio.TimeoutError:
                        quiet += 1
                        if anyrow and quiet >= QUIET: break
                        continue
                    except StopAsyncIteration:
                        break
                    quiet = 0
                    if cd.volume is None or cd.close is None: continue   # phantom
                    key = cd.event_symbol.split("{")[0]
                    if key not in meta: continue
                    anyrow = True
                    NETFAIL = 0
                    d = datetime.fromtimestamp(cd.time / 1000, tz=timezone.utc).date()
                    got[key].append((d, float(cd.volume), cd.open_interest,
                                     float(cd.close),
                                     [num(getattr(cd, f, None)) for f in XTRA]))
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:60], flush=True)
            # NETWORK GUARD, added 2026-11-13. A transient DNS outage killed a
            # 2,129-case run at case ~900: every later chunk raised "nodename
            # nor servname provided", the script ground through all 12 split
            # scales returning nothing, and 1,219 cases were reported as
            # "thin or delisted chain" when the real cause was the network.
            # Worse, MAX_TRIES would have marked them done after 3 attempts.
            NETFAIL += 1
            if NETFAIL >= NETFAIL_MAX:
                raise SystemExit(
                    "\n  ABORTING: %d consecutive chunk failures. This is a\n"
                    "  NETWORK outage, not thin data. Cases are left UNMARKED\n"
                    "  so a later run retries them. Re-run when DNS resolves."
                    % NETFAIL)
    n = 0
    for c, sl, e in work:
        key = (c["sym"], c["anchor"])
        po = c.get("post") or []
        keep = set(c["pre"]) | {c["anchor"]} | (set(po) if isinstance(po, list) else {po})
        for s in bycase[key]:
            cc, ex, k, sd = meta[s]
            for d, vol, oi, cl, xt in sorted(got.get(s, []), key=lambda r: r[0]):
                if d.isoformat() not in keep: continue
                # open_interest <= 0 is MISSING, not zero [[oi-zeros-are-missing]]
                oiv = float(oi) if oi is not None and float(oi) > 0 else ""
                w.writerow([c["sym"], c["anchor"], s, ex.isoformat(), k, sd,
                            d.isoformat(), vol, oiv, cl] + xt + [scale]); n += 1
    fh.flush()
    # A MARKER MEANS DATA ARRIVED. Marking a case whose chunk returned nothing
    # is the bug that cost yesterday's APPS case: 104 of these were marked on
    # 5 cases' worth of rows. A case with no rows is left unmarked and retried;
    # the attempt counter below stops it retrying for ever.
    for c, _, _ in work:
        key = (c["sym"], c["anchor"])
        rows = sum(1 for s in bycase[key] if got.get(s))
        tries = TRIES.get(key, 0) + 1
        if rows or tries >= MAX_TRIES:
            done.writerow([c["sym"], c["anchor"], scale, rows, tries])
        else:
            trh.writerow([c["sym"], c["anchor"], tries])
    return n

async def main():
    cases = json.loads(SRC.read_text())
    seen = set()
    if DONE.exists():
        for r in csv.reader(open(DONE)):
            if len(r) >= 2: seen.add((r[0], r[1]))
    global TRIES
    TRIES = {}
    if TRY.exists():
        for r in csv.reader(open(TRY)):
            if len(r) >= 3: TRIES[(r[0], r[1])] = max(TRIES.get((r[0], r[1]), 0), int(r[2]))
    todo = [c for c in cases if (c["sym"], c["anchor"]) not in seen]
    print("  %d cases, %d already done, %d to pull" % (len(cases), len(seen), len(todo)), flush=True)
    if not todo: return
    newf = not OUT.exists()
    fh = open(OUT, "a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    dh = open(DONE, "a", newline=""); done = csv.writer(dh)
    global trh
    th_ = open(TRY, "a", newline=""); trh = csv.writer(th_)
    sess = await fdj.get_session()

    async def pass_at(scale, work_cases, count_tries):
        """One sweep over work_cases at one strike scale. Returns the cases
        that produced no rows, so the caller can retry them at another scale."""
        global trh
        trh = csv.writer(th_) if count_tries else csv.writer(open(os.devnull, "w"))
        batch, nsym, total, t0, got_any = [], 0, 0, time.time(), set()
        marks_before = set()
        if DONE.exists():
            for r in csv.reader(open(DONE)):
                if len(r) >= 2: marks_before.add((r[0], r[1]))
        for idx, c in enumerate(work_cases):
            sl, e = syms_for(c, scale)
            if not sl: continue
            batch.append((c, sl, e)); nsym += len(sl)
            if nsym >= CHUNK * 4 or idx == len(work_cases) - 1:
                total += await collect(sess, batch, w, fh, done, scale)
                dh.flush(); th_.flush()
                el = time.time() - t0
                print("    scale %-5.2f %d/%d cases  %d rows  %.0fs  eta %.0f min"
                      % (scale, idx + 1, len(work_cases), total, el,
                         (el / max(idx + 1, 1)) * (len(work_cases) - idx - 1) / 60),
                      flush=True)
                batch, nsym = [], 0
        marks_after = set()
        for r in csv.reader(open(DONE)):
            if len(r) >= 2 and len(r) >= 4 and r[3] not in ("0", ""):
                marks_after.add((r[0], r[1]))
        return [c for c in work_cases if (c["sym"], c["anchor"]) not in marks_after], total

    rest, n1 = await pass_at(1.0, todo, True)
    print("  scale 1.0 done: %d rows, %d cases still empty" % (n1, len(rest)), flush=True)
    if "--scales" in sys.argv:
        for sc in SCALES:
            if not rest: break
            print("  retrying %d empty cases at scale %.2f" % (len(rest), sc), flush=True)
            rest, nr = await pass_at(sc, rest, False)
            print("    scale %.2f recovered rows: %d   still empty: %d"
                  % (sc, nr, len(rest)), flush=True)
        if rest:
            print("  %d cases EMPTY AT EVERY SCALE (not split: thin or delisted chain)"
                  % len(rest), flush=True)
            (H/("hist_empty_four.txt" if "--four" in sys.argv else "hist_empty_multi.txt")).write_text(
                "\n".join("%s,%s" % (c["sym"], c["anchor"]) for c in rest))
    fh.close(); dh.close(); th_.close()
    print("  HIST PULL COMPLETE -> %s" % OUT.name, flush=True)

asyncio.run(main())
