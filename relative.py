"""Anomaly defined against each name's OWN baseline, not an absolute threshold.

The user's objection, and it is correct: "pre-announcement options anomaly needs
to be defined.  It may be just 300 contracts vs usual 25 or other metrics."

The earlier filter - volume >= 100x open interest AND >= $50K notional - is
liquidity-biased.  It cannot fire on a thin name where 300 contracts against a
usual 25 IS the signal, and it fires routinely on a liquid one where a new
strike opening at 100x OI is a Tuesday.  SLAB's peak was 23 contracts before a
+49% takeover and scored zero; if its normal is 2, that is a 12x anomaly.

So: aggregate every OTM call to a daily name-level call volume, take a trailing
median as that name's normal, and define the anomaly as a multiple of it.

  baseline   = median daily OTM call volume over the 90 days before the window
  anomaly    = peak daily volume in the window / baseline
  sustained  = mean daily volume in the last 5 days / baseline

Both are unitless, so a $6 stock and a $300 stock are comparable, which the
dollar-notional filter never was.

Usage:  python3.12 study/spoor/relative.py [n_events]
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
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

SCRATCH = pathlib.Path(_os.path.join(SPOOR_HOME, "data"))
WINDOW = 28        # calendar days before the event
BASELINE = 90      # calendar days before THAT, to establish normal
CHUNK = 35


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def monthlies_after(d, n=6):
    out, y, m = [], d.year, d.month
    while len(out) < n:
        e = third_friday(y, m)
        if e > d:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


_CONV = None


def step_for(sym):
    global _CONV
    if _CONV is None:
        _CONV = json.load((SCRATCH / "strike_conv.json").open())
    c = _CONV.get(sym)
    return float(c["step"]) if c else 5.0


def symbols_for(sym, price, when):
    step = step_for(sym)
    ks, k = [], (int(price / step) + 1) * step
    while k <= price * 1.55:
        ks.append(round(k, 2))
        k += step
    return [f".{sym}{e:%y%m%d}C{k:g}" for e in monthlies_after(when, 6) for k in ks]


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
                                (d, float(c.close), float(c.volume)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


def daily_totals(data):
    """{date: total OTM call volume across all contracts}"""
    tot = defaultdict(float)
    for rows in data.values():
        for d, _, vol in rows:
            tot[d] += vol
    return tot


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 37
    evs = [e for e in json.load((SCRATCH / "ma_events.json").open())
           if e["sym"] not in ("LXP", "DVN")][:n]
    s = await fdj.get_session()
    print(f"{len(evs)} takeovers.  Anomaly = peak daily OTM call volume in the "
          f"{WINDOW}d before,\nmeasured against that name's own median over the "
          f"{BASELINE}d before that.\n")
    print(f"  {'sym':<7}{'announced':<12}{'gap':>6}{'baseline':>10}{'peak':>9}"
          f"{'PEAK/base':>11}{'last5/base':>12}")
    print("  " + "-" * 68)
    rows = []
    for e in evs:
        d = date.fromisoformat(e["date"])
        w0 = d - timedelta(days=WINDOW)
        b0 = w0 - timedelta(days=BASELINE)
        data = await candles(s, symbols_for(e["sym"], e["pre"], d), b0)
        tot = daily_totals(data)
        base = [v for k, v in tot.items() if b0 <= k < w0]
        win = {k: v for k, v in tot.items() if w0 <= k < d}
        if len(base) < 10 or not win:
            print(f"  {e['sym']:<7}{e['date']:<12}{e['gap']:>+6.0%}"
                  f"{'insufficient history':>42}")
            continue
        bl = statistics.median(base) or 1.0
        peak = max(win.values())
        last5 = statistics.mean(
            [v for k, v in sorted(win.items())[-5:]]) if win else 0.0
        rows.append((e["sym"], e["date"], e["gap"], bl, peak, peak / bl, last5 / bl))
        print(f"  {e['sym']:<7}{e['date']:<12}{e['gap']:>+6.0%}{bl:>10,.0f}"
              f"{peak:>9,.0f}{peak/bl:>11.1f}x{last5/bl:>11.1f}x", flush=True)

    if rows:
        r = [x[5] for x in rows]
        print(f"\n  {len(rows)} deals with usable history")
        print(f"  median peak/baseline  {statistics.median(r):.1f}x")
        for thr in (3, 5, 10, 20):
            k = sum(1 for x in r if x >= thr)
            print(f"  >= {thr:>2}x baseline: {k:>2} of {len(rows)}  ({k/len(rows):.0%})")
        print("\n  The same multiples now have to be counted on names with NO deal,")
        print("  which is the denominator. Absolute thresholds cannot do that job -")
        print("  they are a liquidity filter wearing an anomaly costume.")


if __name__ == "__main__":
    asyncio.run(main())
