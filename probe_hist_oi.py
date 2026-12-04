"""FEASIBILITY PROBE: do daily option candles carry volume AND open interest
for contracts that have already EXPIRED, and how far back?

This gates the whole historical out-of-sample plan. The daily proxy of
FROZEN_accum needs three fields per contract-day - volume, close and open
interest - and the dOI > 0 clause is load-bearing (dropping it takes the rule
from 2.79x to 1.26x). Daily candle retention is documented as years
([[daily-option-candles-reach-back]]), but that was measured on LIVE contracts.
An expired option is a different question: IB cannot resolve one at all
([[ib-tick-retention]]).

Three names x one event in 2023, 2024 and 2025. For each, the monthly expiry
after the earnings date and a strike band around the spot ten sessions before.
Reports, per event: contracts queried, candle rows returned, and what share of
those rows carry a usable volume and a positive open interest.

Guards from [[dxfeed-phantom-candles]] and [[oi-zeros-are-missing]]:
volume None or close None = phantom, discard. open_interest <= 0 = MISSING,
counted separately and never read as zero.

Usage:  python3.12 study/spoor/probe_hist_oi.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
CHUNK, TIMEOUT, BUDGET = 60, 3.0, 40.0
BAND = 0.20

TESTS = [("HAS", "2023-10-26"), ("TXT", "2023-07-27"), ("PNR", "2023-04-27"),
         ("HAS", "2024-07-25"), ("TXT", "2024-07-18"), ("PNR", "2024-07-23"),
         ("HAS", "2025-07-23"), ("TXT", "2025-07-24"), ("PNR", "2025-07-22")]

def third_friday_after(d):
    """The monthly expiry an earnings buyer would use: the next 3rd Friday
    strictly after the event, plus the one after it."""
    out = []
    y, m = d.year, d.month
    for _ in range(4):
        f = date(y, m, 1)
        f += timedelta(days=(4 - f.weekday()) % 7 + 14)
        if f > d: out.append(f)
        m += 1
        if m > 12: y, m = y + 1, 1
        if len(out) == 2: break
    return out

def strikes(px):
    step = 0.5 if px < 25 else 1.0 if px < 100 else 2.5 if px < 250 else 5.0
    lo, hi = px * (1 - BAND), px * (1 + BAND)
    k, out = round(lo / step) * step, []
    while k <= hi:
        out.append(round(k, 2) if step < 1 else round(k)); k += step
    return out

async def main():
    eq = json.load(open(H / "data" / "equity_daily.json"))
    sess = await fdj.get_session()
    print("  %-6s %-11s %-9s %7s %7s %7s %7s %7s" %
          ("sym", "event", "expiry", "contr", "rows", "vol>0", "OI>0", "span"))
    for sym, ev in TESTS:
        evd = date.fromisoformat(ev)
        ser = eq.get(sym, {})
        pre = sorted(d for d in ser if d < ev)
        if not pre:
            print("  %-6s %-11s  NO EQUITY HISTORY" % (sym, ev)); continue
        anchor_px = ser[pre[-1]][0]
        start = evd - timedelta(days=25)
        exps = third_friday_after(evd)
        syms = [".%s%s%s%g" % (sym, e.strftime("%y%m%d"), sd, k)
                for e in exps for k in strikes(anchor_px) for sd in ("C", "P")]
        got = defaultdict(list)
        for i in range(0, len(syms), CHUNK):
            chunk = syms[i:i + CHUNK]; t0 = time.time()
            try:
                async with DXLinkStreamer(sess) as st:
                    await st.subscribe_candle(chunk, "1d",
                        start_time=datetime.combine(start, datetime.min.time(),
                                                    tzinfo=timezone.utc))
                    it = st.listen(Candle).__aiter__()
                    try:
                        while time.time() - t0 < BUDGET:
                            c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                            if c.volume is None or c.close is None: continue
                            d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()
                            if d > evd + timedelta(days=2): continue
                            got[c.event_symbol.split("{")[0]].append(
                                (d, float(c.volume), c.open_interest))
                    except Exception: pass
            except Exception as e:
                print("    stream error: %s" % str(e)[:70])
        for e in exps:
            tag = e.strftime("%y%m%d")
            rows = [(k, r) for k, v in got.items() if tag in k for r in v]
            nv = sum(1 for _, r in rows if r[1] > 0)
            noi = sum(1 for _, r in rows if r[2] is not None and float(r[2]) > 0)
            ds = sorted({r[0] for _, r in rows})
            print("  %-6s %-11s %-9s %7d %7d %7d %7d %7s" %
                  (sym, ev, e.isoformat(), len(strikes(anchor_px)) * 2, len(rows),
                   nv, noi, "%s..%s" % (ds[0], ds[-1]) if ds else "-"))

asyncio.run(main())
