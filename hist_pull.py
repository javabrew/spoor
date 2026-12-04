"""Pull 2024 daily option candles for the FROZEN_daily_accum historical test.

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
only for cases whose coverage is poor, retrying scales 2,3,4,5,10,20 and keeping
the one with the MOST strike coverage - not the first that clears a floor, which
on a wide grid picks the wrong price region.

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
import asyncio, csv, json, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2024
SRC  = H / (("hist_cases_INSAMPLE.json") if "--insample" in sys.argv else ("hist_cases_SMOKE.json") if "--smoke" in sys.argv else ("hist_cases_%d.json" % YEAR))
OUT  = H / (("hist_candles_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_candles_%d.csv" % YEAR))
DONE = H / (("hist_done_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_done_%d.csv" % YEAR))
TRY  = H / (("hist_tries_INSAMPLE.csv") if "--insample" in sys.argv else ("hist_tries_%d.csv" % YEAR))
MAX_TRIES = 3
BAND, CHUNK, TIMEOUT, BUDGET = 0.20, 100, 5.0, 75.0
QUIET = 3        # consecutive silent TIMEOUTs that end a chunk EARLY, and
                # only once something has already arrived. Breaking on the
                # FIRST gap collected 5 cases of 104.
COLS = ["sym","anchor","contract","expiry","strike","side","date","volume",
        "open_interest","close","scale"]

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
    px = c["spot_prev"] * scale
    return ([(".%s%s%s%g" % (c["sym"], e.strftime("%y%m%d"), sd, k), e, k, sd)
             for k in strikes(px) for sd in ("C", "P")], e)

async def collect(sess, work, w, fh, done, scale):
    """work: list of (case, symlist, expiry). Symbols from many cases share one
    subscription - they are keyed back by event_symbol."""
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
                    d = datetime.fromtimestamp(cd.time / 1000, tz=timezone.utc).date()
                    got[key].append((d, float(cd.volume), cd.open_interest, float(cd.close)))
        except Exception as ex:
            print("    chunk error: %s" % str(ex)[:60], flush=True)
    n = 0
    for c, sl, e in work:
        key = (c["sym"], c["anchor"])
        keep = set(c["pre"]) | {c["anchor"]} | ({c["post"]} if c["post"] else set())
        for s in bycase[key]:
            cc, ex, k, sd = meta[s]
            for d, vol, oi, cl in sorted(got.get(s, [])):
                if d.isoformat() not in keep: continue
                oiv = float(oi) if oi is not None and float(oi) > 0 else ""
                w.writerow([c["sym"], c["anchor"], s, ex.isoformat(), k, sd,
                            d.isoformat(), vol, oiv, cl, scale]); n += 1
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
    # group cases into batches whose total symbol count is near CHUNK*4
    batch, nsym, total, t0 = [], 0, 0, time.time()
    for idx, c in enumerate(todo):
        sl, e = syms_for(c)
        if not sl: continue
        batch.append((c, sl, e)); nsym += len(sl)
        if nsym >= CHUNK * 4 or idx == len(todo) - 1:
            total += await collect(sess, batch, w, fh, done, 1.0)
            dh.flush(); th_.flush()
            el = time.time() - t0
            print("    %d/%d cases  %d rows  %.0fs elapsed  eta %.0f min"
                  % (idx + 1, len(todo), total, el,
                     (el / max(idx + 1, 1)) * (len(todo) - idx - 1) / 60), flush=True)
            batch, nsym = [], 0
    fh.close(); dh.close(); th_.close()
    print("  HIST PULL COMPLETE -> %s" % OUT.name, flush=True)

asyncio.run(main())
