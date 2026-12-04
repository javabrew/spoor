"""Daily closes for the BROAD optionable universe, then the gap scan.

The user: expand beyond our universe, and "work in those not is_illiquid".

So the universe is now every active equity the broker lists as optionable, not
illiquid and not closing-only: 3,449 names, 3.2x the EDGAR-derived 1,067, and
it finally contains TSLA, DASH, HOOD, ARM, RDDT, CART, COIN, PLTR, NVDA, AMD.
The EDGAR filter measured an enrichment of 1.20 with a CI through 1.0, so it
was costing two-thirds of the opportunity for nothing demonstrable.

Pulls daily closes from 2026-07-01 (enough for a gap scan with context), then
lists gaps >= GAP% either way since 2026-08-15 - the window where a two-week
lookback still sits inside the ~3-month 5-minute retention horizon.

SPLIT GUARD retained: equity closes carry raw split jumps for some names, so a
ratio sitting on 1/n is rejected and the scan is bounded at +/-120%.

Writes broad_daily.json and broad_gaps.json.

Usage:  python3.12 study/spoor/broad_gaps.py [gap_pct]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
SP = pathlib.Path("/private$SPOOR_SCRATCH/"
                  "5621a97d-6922-4809-b6f7-5703a54a4d47/scratchpad")
GAPP = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
START = date(2026, 7, 1)
CUT = "2026-08-15"
PX_MIN = 5.0
# CHUNK 150 THROWS - the streamer has a subscription cap between 100 and 150,
# and a bare `except Exception: pass` swallowed the ExceptionGroup so all 23
# chunks failed silently while the run reported success with 0 names. The
# project already had this rule written down and it was rebuilt anyway:
# ANY COLLECTOR THAT SWALLOWS PER-CHUNK ERRORS MUST COUNT THEM AND SAY SO.
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 60.0
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)


def is_split(r):
    return (any(abs(r - 1.0 / n) <= 0.02 * (1.0 / n) for n in SPLIT_N)
            or any(abs(r - n) <= 0.02 * n for n in SPLIT_N))


async def main():
    syms = json.loads((SP / "universe_broad.json").read_text())
    print(f"  {len(syms)} names, daily closes from {START}", flush=True)
    s = await fdj.get_session()
    px = defaultdict(dict)
    errs = 0
    tod = date.today()
    t0 = time.time()
    for i in range(0, len(syms), CHUNK):
        c0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(START, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - c0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.close is None or float(c.close) <= 0:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        px[c.event_symbol.split("{")[0]][d] = float(c.close)
                except Exception:
                    pass
        except Exception as e:
            errs += 1
            print(f"    chunk at {i} FAILED: {type(e).__name__}", flush=True)
        if (i // CHUNK) % 6 == 0:
            print(f"    {i+CHUNK}/{len(syms)}  {len(px)} names priced  "
                  f"{time.time()-t0:.0f}s", flush=True)
    print(f"  priced {len(px)} of {len(syms)} in {time.time()-t0:.0f}s"
          f"   CHUNK FAILURES: {errs}")
    if errs:
        print("  WARNING: failed chunks mean missing names, not absent events.")
    if not px:
        print("  nothing priced - aborting rather than reporting zero events")
        return
    (H / "broad_daily.json").write_text(json.dumps(
        {k: {str(d): v for d, v in ser.items()} for k, ser in px.items()}))

    ev = []
    for sym, ser in px.items():
        ds = sorted(ser)
        for a, b in zip(ds, ds[1:]):
            if ser[a] < PX_MIN or ser[a] <= 0 or str(b) < CUT:
                continue
            g = (ser[b] / ser[a] - 1) * 100
            if abs(g) < GAPP or abs(g) > 120 or is_split(ser[b] / ser[a]):
                continue
            ev.append(dict(sym=sym, anchor=str(b), gap=round(g, 1),
                           px=round(ser[a], 2)))
    (H / "broad_gaps.json").write_text(json.dumps(ev, indent=0))
    dn = [x for x in ev if x["gap"] < 0]
    print(f"\n  GAPS >= {GAPP:.0f}% either way since {CUT}:  {len(ev)}")
    print(f"    {len(dn)} DOWN, {len(ev)-len(dn)} UP")
    print(f"    {len({x['sym'] for x in ev})} distinct names, "
          f"{len({x['anchor'] for x in ev})} distinct days")
    import statistics as st
    if not ev:
        print("  no gaps found")
        return
    p = sorted(x["px"] for x in ev)
    print(f"    price  q1 ${p[len(p)//4]:.2f}  med ${st.median(p):.2f}  "
          f"q3 ${p[3*len(p)//4]:.2f}  max ${p[-1]:.2f}")
    big = [x for x in ev if x["px"] >= 50]
    print(f"    at >= $50 (real option markets): {len(big)}  "
          f"({sum(1 for x in big if x['gap']<0)} down, "
          f"{sum(1 for x in big if x['gap']>0)} up)")
    print(f"  wrote broad_gaps.json")


asyncio.run(main())
