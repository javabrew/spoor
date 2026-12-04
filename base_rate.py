"""How often does the tight anomaly filter fire when NO deal follows?

This is the denominator in P(deal | anomaly).  The lookback established the
numerator: 6 of 33 takeovers (18%) were preceded by OTM call volume >= 100x
open interest on >= $50K of notional, with a quiet control window.  That number
is worthless on its own - if the same filter fires ten thousand times a year on
ordinary names, 18% of a few hundred deals disappears into it.

Method: take mid-cap optionable names that were NOT acquired, pull a year of
daily option candles, apply the identical filter, and count firings per
name-year.  Scale to the investable universe and compare against the number of
takeovers a year.

The filter, identical to the one the six deals cleared:
    volume >= 100 x open interest   AND   volume x price x 100 >= $50,000

Strike grids come from each name's live chain, because guessing the spacing
from price level produced symbols that do not exist and silently returned zero
for a third of the earlier sample.

Usage:  python3.12 study/spoor/base_rate.py [n_names]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio
import json
import pathlib
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.instruments import get_option_chain
from tastytrade.streamer import DXLinkStreamer

SCRATCH = pathlib.Path(_os.path.join(SPOOR_HOME, "data"))
START, END = date(2025, 10, 1), date(2026, 10, 1)
MIN_RATIO, MIN_NOTIONAL = 100.0, 50_000
CHUNK = 35

# Mid-cap optionable names NOT acquired in the window - the population a
# takeover target is drawn from.  Deliberately not mega-caps: no one buys NVDA.
NAMES = ("ALGM AMBA ASAN AVAV AXON BCO BOX CALX CARG CFLT CRUS CWAN DIOD DOCN "
         "ENOV ESTC EXPO FIVN FORM FROG HELE IPGP JAMF KFRC LASR LITE MANH "
         "MTSI NSIT NTCT OMCL PCTY PLXS POWI PRGS QLYS RMBS SANM SITM SMTC "
         "SPSC SWI TTMI VECO VIAV WK XPER YELP ZD").split()


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies(a, b):
    out, y, m = [], a.year, a.month
    while True:
        e = third_friday(y, m)
        if e > b:
            return out
        if e >= a:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1


async def chain_step(session, sym):
    """Strike spacing and the price level, from the live chain."""
    ch = await get_option_chain(session, sym)
    ks = sorted({float(o.strike_price) for v in ch.values() for o in v})
    if len(ks) < 3:
        return None, None
    return float(np.median(np.diff(ks))), ks


async def candles(session, syms, start):
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while True:
                        c = await asyncio.wait_for(it.__anext__(), timeout=4)
                        if c.volume and c.close:
                            d = datetime.fromtimestamp(c.time / 1000,
                                                       tz=timezone.utc).date()
                            got[c.event_symbol.split("{")[0]].append(
                                (d, float(c.close), float(c.volume),
                                 float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    names = NAMES[:n]
    s = await fdj.get_session()
    px = await fdj.fetch_quotes(s, equities=names)
    exps = monthlies(START, END + timedelta(days=60))
    total_fires, total_years, detail = 0, 0.0, []

    for sym in names:
        q = px.get(sym)
        if not (q and q.bid and q.ask):
            continue
        spot = (float(q.bid) + float(q.ask)) / 2
        step, _ = await chain_step(s, sym)
        if not step:
            continue
        ks = []
        k = (int(spot / step) + 1) * step
        while k <= spot * 1.55:
            ks.append(round(k, 2))
            k += step
        syms = [f".{sym}{e:%y%m%d}C{k:g}" for e in exps for k in ks]
        data = await candles(s, syms, START)

        fires = set()
        for con, rows in data.items():
            for d, close, vol, oi in rows:
                if (START <= d <= END and vol >= MIN_RATIO * max(oi, 1.0)
                        and vol * close * 100 >= MIN_NOTIONAL):
                    fires.add((d, con))
        days = {d for rows in data.values() for d, *_ in rows if START <= d <= END}
        total_fires += len(fires)
        total_years += 1.0
        detail.append((sym, len(fires), len(data), len(days)))
        print(f"  {sym:<6}{len(fires):>4} firings   {len(data):>4} contracts "
              f"with data   {len(days):>4} active days", flush=True)

    print(f"\n  {total_fires} firings across {total_years:.0f} name-years")
    rate = total_fires / max(total_years, 1)
    print(f"  = {rate:.1f} firings per name per year")
    for universe in (500, 1000, 2000):
        print(f"  across {universe:,} optionable names: {rate*universe:,.0f} firings/yr")
    print(f"\n  takeovers a year among optionable names: ~200-400")
    print(f"  of which ~18% show the anomaly: ~{0.18*200:.0f}-{0.18*400:.0f} informative")
    for universe in (500, 1000):
        tot = rate * universe
        if tot > 0:
            print(f"  P(deal | anomaly) at {universe:,} names: "
                  f"{0.18*200/tot:.2%} to {0.18*400/tot:.2%}")
    print(f"\n  the 30-Oct MRNA 260 call needed 2.5% to break even.")


if __name__ == "__main__":
    asyncio.run(main())
