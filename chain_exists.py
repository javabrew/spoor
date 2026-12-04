"""Definitive test: did ANY option on this name ever TRADE near the event?

The user: "If there are no option chain in existence - drop them completely."
Right - an event with no tradeable options cannot be caught or missed, so it
does not belong in the denominator. But two names must not be dropped by
mistake:

  SPLIT-ADJUSTED SPOT.  SIRI's price series reads ~$26.60 for June 2024, but
  Sirius XM reverse-split 1:10 that September, so it actually traded ~$2.70 and
  its real symbols were .SIRI240621C3, not .SIRI240621C27. Building the strike
  grid from an ADJUSTED series requests strikes that never existed and returns
  nothing - which reads as "no chain". JTAI's spot of $816 is the same artifact.
  So the probe here spans every plausible strike MAGNITUDE, not a grid around
  the recorded spot.

  PHANTOM CANDLES.  DXFeed returns a candle for any syntactically valid symbol,
  including tickers that do not exist. Only a NON-NULL volume proves a trade.
  This test counts nothing else.

Strike net: every 0.5 from 0.5 to 20, every 2.5 from 20 to 200, every 10 from
200 to 1000. That covers any US strike grid at any split adjustment.
One expiry - the first monthly after the event, where volume concentrates.

Writes data/chain_exists.json:  sym -> {traded: bool, contracts: n, volume: n}

Usage:  python3.12 study/spoor/chain_exists.py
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

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = D / "chain_exists.json"
CHUNK = 35

MISSING = ["EA", "WBD", "K", "DAY", "VRNT", "HOLX", "EXAS", "CWAN", "DFS",
           "ANSS", "MRO", "USM", "BGC", "SQNS", "TULP", "XOS", "CIRC", "APUS",
           "BATL", "AIRI", "LSTA", "HSCS", "JTAI", "SONM", "PED", "MHLA",
           "BNKK", "PTHS", "CRBD", "SMTI", "BOW", "FNWD", "EFSI", "NATH",
           "DDS", "HUCK", "TEAD", "VISN", "SIRI"]


def net():
    ks = [round(0.5 * i, 1) for i in range(1, 41)]
    ks += [round(20 + 2.5 * i, 1) for i in range(1, 73)]
    ks += [200 + 10 * i for i in range(1, 81)]
    return ks


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def first_monthly_after(d):
    y, m = d.year, d.month
    for _ in range(4):
        e = third_friday(y, m)
        if e > d:
            return e
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return None


async def traded(session, sym, exp, start):
    """contracts with a NON-NULL volume, and total volume."""
    cons, vol = set(), 0.0
    syms = [f".{sym}{exp:%y%m%d}C{k:g}" for k in net()]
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
                        # PHANTOM GUARD: a candle alone proves nothing
                        if c.volume is None:
                            continue
                        v = float(c.volume)
                        if v > 0:
                            cons.add(c.event_symbol.split("{")[0])
                            vol += v
                except Exception:
                    pass
        except Exception:
            continue
    return cons, vol


async def main():
    ev = json.loads((H / "events_final.json").read_text())
    s = await fdj.get_session()
    res = {}
    print(f"probing {len(MISSING)} names, {len(net())} strikes each, "
          f"first monthly after the event\n")
    print(f"  {'sym':<7}{'event':<12}{'expiry':<12}{'contracts':>11}"
          f"{'volume':>12}   verdict")
    print("  " + "-" * 66)
    for sym in MISSING:
        if sym not in ev:
            continue
        a = date.fromisoformat(ev[sym]["date"])
        exp = first_monthly_after(a)
        cons, vol = await traded(s, sym, exp, a - timedelta(days=30))
        ok = len(cons) > 0
        res[sym] = {"traded": ok, "contracts": len(cons), "volume": vol,
                    "expiry": exp.isoformat(), "event": ev[sym]["date"]}
        print(f"  {sym:<7}{ev[sym]['date']:<12}{exp.isoformat():<12}"
              f"{len(cons):>11}{vol:>12,.0f}   "
              f"{'OPTIONS TRADED' if ok else 'no chain - droppable'}", flush=True)
    OUT.write_text(json.dumps(res, indent=1))
    t = [k for k, v in res.items() if v["traded"]]
    n = [k for k, v in res.items() if not v["traded"]]
    print(f"\n  wrote {OUT.name}")
    print(f"  options DID trade ({len(t)}): {' '.join(sorted(t))}")
    print(f"  no chain, droppable ({len(n)}): {' '.join(sorted(n))}")


if __name__ == "__main__":
    asyncio.run(main())
