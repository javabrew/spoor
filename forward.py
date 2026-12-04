"""FORWARD test: given unusual options volume on day D, what does the stock do after?

The user's objection to the first design, and it was correct: working back from
known events and finding prior options activity proves nothing.  You cannot
condition on the event - at the time, all you have is the flag.  That test
answers "do events have prior volume", which is not a tradeable question.

This runs the scan as of each historical day using only data available then,
records every flag, and measures what the stock did over the NEXT 1/5/10/20
sessions.  The comparison is against the unconditional distribution of the same
names over the same period.  If flags carry information, flagged days are
followed by bigger moves than ordinary days.

NOT a measure of profitability.  A flag followed by a +3% move still loses money
on a 25%-OTM weekly call.  The bar is the probability already in the option
price - see the MRNA worked example: the 30-Oct 260 call needed 2.5%.  This test
establishes whether there is ANY signal before that harder question is worth
asking.

Data: DXFeed daily candles carry volume AND open interest, and serve EXPIRED
option symbols, which is what makes a historical scan possible at all.

Usage:  python3.12 study/backtest/uoa_forward.py [n_names]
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

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

HIST = pathlib.Path(
    _os.path.join(SPOOR_HOME, "data/hist_big.json"))
START, END = date(2025, 6, 1), date(2026, 10, 1)
MIN_VOL, MIN_RATIO, MIN_NOTIONAL = 500, 3.0, 250_000
OTM = (1.05, 1.10, 1.20, 1.30)
HORIZONS = (1, 5, 10, 20)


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
            break
        if e >= a:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def strikes_for(lo, hi):
    """A grid of OTM call strikes spanning the period's price range."""
    out = set()
    for base in (lo, (lo + hi) / 2, hi):
        for mult in OTM:
            raw = base * mult
            step = 1 if raw < 50 else (2.5 if raw < 100 else (5 if raw < 250 else 10))
            out.add(round(raw / step) * step)
    return sorted(out)


CHUNK = 35          # DXFeed rejects large Candle subscriptions outright


async def candles(session, syms, start, timeout=90):
    """Daily candles for many option symbols, subscribed in small batches.

    One big subscribe_candle call fails with "subscription size too big", so
    this walks the list in chunks of CHUNK and opens a fresh streamer for each.
    """
    got = defaultdict(list)
    for i in range(0, len(syms), CHUNK):
        batch = syms[i:i + CHUNK]
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(
                    batch, "1d",
                    start_time=datetime.combine(start, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while True:
                        c = await asyncio.wait_for(it.__anext__(), timeout=5)
                        if c.volume and c.close:
                            s = c.event_symbol.split("{")[0]
                            d = datetime.fromtimestamp(c.time / 1000,
                                                       tz=timezone.utc).date()
                            got[s].append((d, float(c.close), float(c.volume),
                                           float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    px = json.load(HIST.open())
    names = [s for s in ("NVDA AMD AVGO MU LRCX AMAT QCOM INTC MRVL TSM "
                         "CRWD PANW NOW CRM WDAY SNOW PLTR COIN HOOD ABNB").split()
             if s in px][:n]
    s = await fdj.get_session()
    exps = monthlies(START, END + timedelta(days=90))
    allflags, allfwd = [], defaultdict(list)

    for sym in names:
        ser = {date.fromisoformat(d): v for d, v in px[sym].items()}
        days = sorted(d for d in ser if START <= d <= END)
        if len(days) < 60:
            continue
        lo, hi = min(ser[d] for d in days), max(ser[d] for d in days)
        syms = [f".{sym}{e:%y%m%d}C{k:g}" for e in exps for k in strikes_for(lo, hi)]
        data = await candles(s, syms, START)

        alld = sorted(ser)
        idx = {d: i for i, d in enumerate(alld)}
        flagged = set()
        for con, rows in data.items():
            for d, close, vol, oi in rows:
                if (d in ser and vol >= MIN_VOL and vol >= MIN_RATIO * max(oi, 1)
                        and vol * close * 100 >= MIN_NOTIONAL):
                    flagged.add(d)
        # forward returns on flagged vs all days
        for d in days:
            i = idx.get(d)
            if i is None:
                continue
            fwd = {}
            for h in HORIZONS:
                if i + h < len(alld):
                    fwd[h] = ser[alld[i + h]] / ser[d] - 1
            if len(fwd) == len(HORIZONS):
                allfwd[("flag" if d in flagged else "base")].append(fwd)
        allflags.append((sym, len(flagged), len(days), len(data)))
        print(f"  {sym:<6}{len(flagged):>4} flagged days of {len(days):<5} "
              f"({len(flagged)/len(days):>5.1%})   {len(data)} contracts with data", flush=True)

    print(f"\n{'horizon':<9}{'FLAGGED n':>11}{'median':>9}{'mean':>8}{'|ret|>5%':>10}   "
          f"{'BASE n':>8}{'median':>9}{'mean':>8}{'|ret|>5%':>10}")
    print("  " + "-" * 80)
    for h in HORIZONS:
        row = f"{h:>3}d      "
        for k in ("flag", "base"):
            v = [f[h] for f in allfwd[k]]
            if not v:
                row += f"{'-':>11}"
                continue
            big = sum(1 for x in v if abs(x) > 0.05) / len(v)
            row += (f"{len(v):>11,}{statistics.median(v):>+9.2%}"
                    f"{statistics.mean(v):>+8.2%}{big:>10.0%}   ")
        print("  " + row)
    print("\n  'flag' = a day on which at least one contract tripped the filter.")
    print("  If flags carry information the flagged rows show bigger moves.")
    print("  Equal rows mean the signal is noise with a story attached.")


if __name__ == "__main__":
    asyncio.run(main())
