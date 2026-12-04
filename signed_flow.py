"""SIGNED put flow before the GOOG and INTC crashes.

The daily candle carries bid_volume and ask_volume - volume transacted at the
bid (seller-initiated) and at the ask (buyer-initiated) - populated back to at
least 2024-02, along with imp_volatility and vwap. Every panel in this project
stored only close/volume/open_interest and discarded them.

This is what Spoor actually needs: not "did put strikes wake" but "were puts
BOUGHT". A volatility buyer, a hedger and an informed short all light up put
strikes; only the last is net lifting offers while nobody buys the other wing.

Measures, over the sessions before the crash day, across OTM put strikes:
    ask_vol - bid_vol   net buyer-initiated contracts (positive = bought)
    net / total         the imbalance, scale-free

GOOG crashed 2026-10-29 (reported after the close 10-28)
INTC crashed 2026-10-30 (reported after the close 10-29)

Usage:  python3.12 study/spoor/signed_flow.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, pathlib, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

CHUNK, TIMEOUT, BUDGET = 100, 1.5, 30.0
CASES = [("GOOG", date(2026, 10, 29), 322.35, 2.5),
         ("INTC", date(2026, 10, 30), 92.08, 1.0)]
LO, HI = 0.60, 1.10
MAX_DTE = 45


def fridays(d, n=MAX_DTE):
    out, x = [], d + timedelta(days=1)
    while (x - d).days <= n:
        if x.weekday() == 4:
            out.append(x)
        x += timedelta(days=1)
    return out


async def candles(s, syms, start):
    got, tod = defaultdict(list), date.today()
    for i in range(0, len(syms), CHUNK):
        t0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.volume is None or c.close is None:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]].append(
                            (d, float(c.close), float(c.volume),
                             float(c.bid_volume or 0), float(c.ask_volume or 0),
                             float(c.imp_volatility or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    s = await fdj.get_session()
    for sym, anchor, spot, stp in CASES:
        strikes, k = [], int(spot * LO / stp) * stp
        while k <= spot * HI:
            if k > 0:
                strikes.append(round(k, 2))
            k += stp
        syms = [f".{sym}{e:%y%m%d}P{kk:g}" for e in fridays(anchor)
                for kk in strikes]
        data = await candles(s, syms, anchor - timedelta(days=20))
        bysess = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
        for cn, rws in data.items():
            kk = float(cn.split("P")[-1])
            if kk >= spot:
                continue                      # OTM puts only
            for d, c, v, bv, av, iv in rws:
                if d > anchor or v <= 0:
                    continue
                r = bysess[d]
                r[0] += v; r[1] += bv; r[2] += av; r[3] += 1
        print(f"\n  {sym}  crash day {anchor}  spot before ${spot:.2f}   "
              f"OTM put flow by session")
        print(f"    {'date':<12}{'strikes':>8}{'volume':>10}{'at bid':>10}"
              f"{'at ask':>10}{'net buy':>10}{'imbalance':>11}")
        print("    " + "-" * 71)
        for d in sorted(bysess):
            v, bv, av, n = bysess[d]
            net = av - bv
            tot = av + bv
            imb = net / tot if tot > 0 else 0.0
            tag = "  <- crash" if d == anchor else ""
            print(f"    {str(d):<12}{n:>8}{v:>10,.0f}{bv:>10,.0f}{av:>10,.0f}"
                  f"{net:>+10,.0f}{imb:>+10.0%}{tag}")
        pre = [x for d, x in bysess.items() if d < anchor]
        if pre:
            V = sum(x[0] for x in pre); B = sum(x[1] for x in pre)
            A = sum(x[2] for x in pre)
            print(f"    {'PRE-CRASH':<12}{'':>8}{V:>10,.0f}{B:>10,.0f}{A:>10,.0f}"
                  f"{A-B:>+10,.0f}{(A-B)/(A+B) if A+B else 0:>+10.0%}")


asyncio.run(main())
