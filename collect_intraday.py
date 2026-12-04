"""Intraday 1h bars for the contracts that carried the signal. Item 7.

The highest-information source left. A daily option candle is a LAST TRADE,
possibly struck hours before the bell, which is why the implied-vol direction
test could not resolve a 0.06 vol-point effect while it detected earnings at
10.7% cleanly. Intraday gives what daily cannot:

  aggression    did the heavy volume arrive with the price closing at the
                day's HIGH (lifting offers) or its LOW (hitting bids)? Someone
                expecting 4x does not work an order; a gambler bids under the
                mid and waits.
  timing        volume concentrated in one hour versus spread across the
                session. A single decision looks different from a programme.
  single print  one bar carrying most of a day's volume.

RETENTION IS THE BINDING LIMIT, measured 2026-10-28. The note here used to say
"1h/30m/5m candles DO return bars with volume for EXPIRED option symbols",
verified 2026-10-25. True, but only for RECENTLY expired ones. Replayed across
115 windows in anchor order:

    anchors 2026-02 and later   25 of 25 produced bars   100%
    anchors 2025-12 and earlier  0 of 90 produced bars     0%

A clean step, with the earliest producing anchor 2026-02-04 and the latest empty
one 2025-12-03. DXFeed keeps roughly NINE MONTHS of hourly option candles. The
old panel's 318 windows span 2026-01..2026-10 and nothing earlier, which is the
same boundary - the collection had not "stopped early" as first assumed, it had
attempted 1,931 windows and 1,613 of them silently returned nothing, because the
chunk loop's bare `except Exception: continue` could not tell an empty symbol
from a failed one.

ANCHOR_MIN therefore bounds the pull. Attempting older windows costs ~6s each
and returns zero rows: 1,937 windows is 3.5 hours to collect 494 windows' worth.

CONSEQUENCE FOR SAMPLE SIZE, and it is severe:
    all anchors        POS 603 FAKE 1283  -> liq-controlled 401 / 607 / 211 names
    anchors >= 2026-01 POS 183 FAKE  282  -> liq-controlled  49 /  52 /  44 names
The name-level liquidity control is what crushes it. 49 vs 52 is about 2x the
24 vs 24 that could not settle anything, not the 17x this was launched for.

TimeAndSale does NOT return history at all - there is no historical quote
stream, so proper Lee-Ready trade classification is impossible and candle
direction is the best available substitute.

SCOPE. Only the contracts a scan would have flagged: the cheap near-money band
in sessions 1-5 of each window, restricted to those that actually traded. One
subscription per window, batched, so the cost is one pass over panel_mine.csv.

Writes panel_intraday.csv.

Usage:  python3.12 study/spoor/collect_intraday.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio
import csv
import json
import pathlib
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
OUT = H / "panel_intraday.csv"
PERIOD, CHUNK, TIMEOUT = "1h", 100, 2.0
MNY_LO, MNY_HI, PX_MAX, DTE_MIN = 1.12, None, None, 7
SESS_MAX = 15
ANCHOR_MIN = "2026-01-01"   # DXFeed hourly candle retention. See the header.
# WIDENED 2026-10-28. Was 1.00, 1.30, 5.00, 21 / SESS_MAX 5. Three of those
# made the collected panel unfit for the question it was built to answer:
#   PX_MAX 5.00  the same phase-3-constraint-sitting-in-phase-1 bug that was
#                removed from the scanner's band on 2026-10-27. It decided what
#                we could SEE based on what we would be willing to BUY.
#   DTE_MIN 21   against the scanner's 7.
#   SESS_MAX 5   the reason lead 10 was untestable: the panel held
#                sessions_before 0-7 only, and the trade needs 5-10 of lead.
# MNY_LO is raised to SIG_MNY because the 1.12 floor is load-bearing (below it
# ACC's LR runs 0.72). MNY_HI and PX_MAX are removed entirely: COLLECTION MUST
# NOT FILTER. Anything we might want to test has to be in the file.
# Scope under the new constants: 1,937 windows, 23,276 contracts -> after the
# liquidity control, POS 401 / FAKE 607 over 211 names, against 24/24/21 before.
FIELDS = ["group", "sym", "anchor", "contract", "ts", "date",
          "open", "high", "low", "close", "volume"]


async def main():
    src = H / "panel_mine.csv"
    want = defaultdict(set)      # (group,sym,anchor) -> contracts
    first = {}                   # earliest date needed per window
    with src.open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0)
            except (TypeError, ValueError):
                continue
            if not (1 <= s <= SESS_MAX) or d < DTE_MIN or v <= 0:
                continue
            if m < MNY_LO or px <= 0:
                continue
            if MNY_HI is not None and m >= MNY_HI:
                continue
            if PX_MAX is not None and px > PX_MAX:
                continue
            if r["anchor"] < ANCHOR_MIN:
                continue
            k = (r["group"], r["sym"], r["anchor"])
            want[k].add(r["contract"])
            if k not in first or r["date"] < first[k]:
                first[k] = r["date"]

    done = set()
    if OUT.exists():
        with OUT.open() as f:
            for r in csv.DictReader(f):
                done.add((r["group"], r["sym"], r["anchor"]))
    todo = [k for k in want if k not in done]
    print(f"{len(want)} windows with flagged contracts, {len(todo)} to collect")
    print(f"  {sum(len(want[k]) for k in todo):,} contract subscriptions, "
          f"{PERIOD} bars\n", flush=True)

    s = await fdj.get_session()
    new = not OUT.exists()
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()
    tot = 0
    fails = []
    for i, k in enumerate(todo, 1):
        grp, sym, anchor = k
        cons = sorted(want[k])
        start = datetime.combine(
            date.fromisoformat(first[k]) - timedelta(days=2),
            datetime.min.time(), tzinfo=timezone.utc)
        rows = []
        for j in range(0, len(cons), CHUNK):
            try:
                async with DXLinkStreamer(s) as st:
                    await st.subscribe_candle(cons[j:j + CHUNK], PERIOD,
                                              start_time=start)
                    it = st.listen(Candle).__aiter__()
                    try:
                        while True:
                            c = await asyncio.wait_for(it.__anext__(),
                                                       timeout=TIMEOUT)
                            if c.volume is None or c.close is None:
                                continue
                            if float(c.volume) <= 0:
                                continue
                            t = datetime.fromtimestamp(c.time / 1000,
                                                       tz=timezone.utc)
                            if t.date() > date.fromisoformat(anchor):
                                continue
                            rows.append({
                                "group": grp, "sym": sym, "anchor": anchor,
                                "contract": c.event_symbol.split("{")[0],
                                "ts": t.isoformat(), "date": t.date().isoformat(),
                                "open": c.open, "high": c.high, "low": c.low,
                                "close": c.close, "volume": float(c.volume)})
                    except Exception:
                        pass
            except Exception as e:
                # A swallowed failure here is indistinguishable from "no bars".
                # Counted so the run cannot report success over a broken stream.
                fails.append(f"{sym} {anchor} chunk{j}: {type(e).__name__}")
                continue
        w.writerows(rows)
        fh.flush()
        tot += len(rows)
        if i % 50 == 0 or i == len(todo):
            print(f"  [{i}/{len(todo)}] {grp} {sym} {anchor}  "
                  f"bars so far {tot:,}", flush=True)
    fh.close()
    print(f"\n  appended {tot:,} intraday bars to {OUT.name}")
    if fails:
        print(f"  !! {len(fails)} chunk failures - those windows are INCOMPLETE,")
        print(f"  !! not empty. Re-run to resume. First few: {fails[:5]}")


if __name__ == "__main__":
    asyncio.run(main())
