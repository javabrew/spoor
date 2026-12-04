#!/usr/bin/env python3.12
"""LIVE TICK CAPTURE. The first look at data this project has never had.

The question: is informed trading detectable in live tick data? Everything
before this was bars, and bars cannot represent three of the four markers the
hypothesis is about - true clip, complex-order legs, and the trade's position
against the displayed quote.

WHAT IT CAPTURES
  options   TimeAndSale for every strike 0.8-1.2x spot, N expiries
  equity    TimeAndSale for the underlying - the dealer's hedge lands here
  quotes    Quote for both, held as STATE in memory and never written;
            a trade is stamped with the depth showing at that instant

Quotes update orders of magnitude more often than trades, so they cannot be
stored and must not be. Trades are events; quotes are context.

WHAT IT WRITES  (ticks_YYYYMMDD.csv)
  every option trade above PREM_MIN, with the quote at that instant, and
  every equity trade in the same names, so the hedge can be reconstructed
  offline at whatever latency turns out to matter.

Deliberately generous: this is a PROBE, not the production filter. Capture
wide, decide thresholds after seeing the distribution.

Usage:  python3.12 tick_probe.py [minutes] [SYM SYM ...]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, math, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Quote, TimeAndSale
from tastytrade.streamer import DXLinkStreamer
from anyio import Event as AnyioEvent

H = pathlib.Path(SPOOR_HOME)
MINUTES = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
NAMES = sys.argv[2:] or ["PLTR", "COIN", "MU", "HOOD", "SMCI", "RBLX", "ONON", "CELH"]
BAND, NEXP, PREM_MIN = 0.20, 3, 5000.0
BATCH, PAUSE = 200, 1.5
OUT = H / ("ticks_%s.csv" % date.today().strftime("%Y%m%d"))
FIELDS = ["kind", "sym", "contract", "ts", "ns", "side", "strike", "expiry",
          "price", "size", "premium", "aggressor", "spread_leg", "exch",
          "conds", "bid", "ask", "bid_size", "ask_size", "depth_ratio"]


def step_for(s):
    return 0.5 if s < 25 else 1.0 if s < 100 else 2.5 if s < 250 else 5.0 if s < 600 else 10.0


def fridays(d, n):
    out, x = [], d + timedelta(days=1)
    while len(out) < n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def main():
    s = await fdj.get_session()
    print("  pulling spot for %d names" % len(NAMES), flush=True)
    spot = {}
    async with DXLinkStreamer(s) as st:
        await st.subscribe(Quote, NAMES)
        t0 = time.time()
        it = st.listen(Quote).__aiter__()
        try:
            while len(spot) < len(NAMES) and time.time() - t0 < 30:
                q = await asyncio.wait_for(it.__anext__(), timeout=8.0)
                if q.bid_price and q.ask_price:
                    spot[q.event_symbol] = (float(q.bid_price) + float(q.ask_price)) / 2
        except Exception:
            pass
    if not spot:
        print("  no quotes - market shut?"); return

    exps = fridays(date.today(), NEXP)
    opt_syms, meta = [], {}
    for n, S in spot.items():
        stp = step_for(S)
        k = int(S * (1 - BAND) / stp) * stp
        while k <= S * (1 + BAND):
            if k > 0:
                for sd in "PC":
                    sym = ".%s%s%s%g" % (n, exps[0].strftime("%y%m%d"), sd, k)
                    for e in exps:
                        sym = ".%s%s%s%g" % (n, e.strftime("%y%m%d"), sd, k)
                        opt_syms.append(sym)
                        meta[sym] = (n, sd, round(k, 2), e.isoformat())
            k += stp
    all_syms = opt_syms + list(spot)
    print("  %s option contracts + %d underlyings across %d names"
          % (f"{len(opt_syms):,}", len(spot), len(spot)), flush=True)

    quotes = {}            # symbol -> (bid, ask, bid_size, ask_size)
    rows, stats = [], defaultdict(int)
    fh = OUT.open("a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if OUT.stat().st_size == 0:
        w.writeheader()

    async def pump(st, cls, handler):
        it = st.listen(cls).__aiter__()
        while True:
            try:
                handler(await it.__anext__())
            except Exception:
                await asyncio.sleep(0.01)

    def on_quote(q):
        quotes[q.event_symbol] = (q.bid_price, q.ask_price, q.bid_size, q.ask_size)
        stats["quotes"] += 1

    def on_trade(e):
        sym = e.event_symbol
        stats["trades"] += 1
        try:
            px, sz = float(e.price or 0), float(e.size or 0)
        except (TypeError, ValueError):
            return
        if px <= 0 or sz <= 0:
            return
        isopt = sym.startswith(".")
        prem = px * sz * (100 if isopt else 1)
        if isopt and prem < PREM_MIN:
            stats["below floor"] += 1
            return
        n, sd, K, exp = meta.get(sym, (sym, "", 0.0, ""))
        bid, ask, bs, asz = quotes.get(sym, (None, None, None, None))
        try:
            dr = sz / float(asz) if asz and float(asz) > 0 else None
        except (TypeError, ValueError):
            dr = None
        t = datetime.fromtimestamp(e.time / 1000, tz=timezone.utc)
        rows.append(dict(kind="OPT" if isopt else "EQ", sym=n, contract=sym,
                         ts=t.isoformat(), ns=e.time_nano_part, side=sd,
                         strike=K, expiry=exp, price=px, size=sz,
                         premium=round(prem), aggressor=e.aggressor_side,
                         spread_leg=e.spread_leg, exch=e.exchange_code,
                         conds=e.exchange_sale_conditions, bid=bid, ask=ask,
                         bid_size=bs, ask_size=asz,
                         depth_ratio=(round(dr, 2) if dr else "")))
        stats["kept OPT" if isopt else "kept EQ"] += 1

    async with DXLinkStreamer(s) as st:
        for cls_str in ("Quote", "TimeAndSale"):
            st._subscription_state[cls_str] = AnyioEvent()
            await st._channel_request(cls_str, 0.1)
            await st._subscription_state[cls_str].wait()
        for i in range(0, len(all_syms), BATCH):
            ch = all_syms[i:i + BATCH]
            for cls_str in ("TimeAndSale", "Quote"):
                await st._websocket.send_json({
                    "type": "FEED_SUBSCRIPTION", "channel": st._channels[cls_str],
                    "add": [{"symbol": x, "type": cls_str} for x in ch]})
            await asyncio.sleep(PAUSE)
        print("  subscribed, capturing %.0f minutes\n" % MINUTES, flush=True)
        tasks = [asyncio.create_task(pump(st, Quote, on_quote)),
                 asyncio.create_task(pump(st, TimeAndSale, on_trade))]
        end, last = time.time() + MINUTES * 60, time.time()
        while time.time() < end:
            await asyncio.sleep(15)
            if rows:
                w.writerows(rows); fh.flush(); rows.clear()
            if time.time() - last >= 60:
                last = time.time()
                print("    %s  quotes %s  trades %s  kept %s opt / %s eq"
                      % (datetime.now().strftime("%H:%M:%S"),
                         f"{stats['quotes']:,}", f"{stats['trades']:,}",
                         f"{stats['kept OPT']:,}", f"{stats['kept EQ']:,}"), flush=True)
        for t in tasks:
            t.cancel()
    if rows:
        w.writerows(rows)
    fh.close()
    print("\n  DONE  %s" % OUT.name)
    for k in sorted(stats):
        print("    %-14s%12s" % (k, f"{stats[k]:,}"))


asyncio.run(main())
