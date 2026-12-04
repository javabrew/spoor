"""What do the options actually look like in the 20 days BEFORE a big up-gap?

The user asked for this directly, twice: take known events, look back, and test
pre-defined conditions.  Claude's objection - that conditioning on known events
cannot prove a tradeable edge - is correct but was the wrong objection to make
first.  This stage is DISCOVERY: characterise what the pattern looks like on
real cases so a filter worth testing forward can be built.  Validation is the
separate forward test in uoa_forward.py, whose crude filter came back as noise.

Conditions measured per event, on OTM calls only:

  peak_vol      largest single-day contract volume in the window
  peak_ratio    largest volume / open interest
  accel         volume in the last 5 sessions / the 15 before it
  oi_build      open interest on the last day / 20 days earlier
  notional      dollar volume on the peak day
  breadth       number of distinct contracts clearing 500 volume

Each is computed for the event window AND for a control window 120 days earlier
in the same name, so the numbers can be read against a baseline rather than
admired in isolation.

Usage:  python3.12 study/backtest/uoa_event_lookback.py [n_events]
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
    _os.path.join(SPOOR_HOME, "data/ma_px2.json"))
EVENTS = pathlib.Path(
    _os.path.join(SPOOR_HOME, "data/ma_events.json"))
LOOKBACK = 28          # calendar days back, ~20 sessions
OTM = (1.05, 1.10, 1.20, 1.30)
CHUNK = 35


def third_friday(y, m):
    d = date(y, m, 1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    return d + timedelta(days=14)


def expiries_after(d, n=3):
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


def strike_step(sym):
    """The strike spacing this name actually lists, learned from its live chain.

    Guessing the step from price level produced symbols that do not exist - a
    $6 stock listing 5/7.5/10 was being asked for 6/7/8 - which returned empty
    for a third of the sample and looked like "no options activity".
    """
    global _CONV
    if _CONV is None:
        _CONV = json.load(pathlib.Path(
            _os.path.join(SPOOR_HOME, "data/strike_conv.json")).open())
    c = _CONV.get(sym)
    return float(c["step"]) if c else 5.0


def expiries_after(d, n=6):
    """Monthlies after d. Widened from 3 - thin names list few expiries and the
    relevant one is often further out than the next two."""
    out, y, m = [], d.year, d.month
    while len(out) < n:
        e = third_friday(y, m)
        if e > d:
            out.append(e)
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def symbols_for(sym, price, when):
    """OTM calls on the real strike grid, 0-50% above spot."""
    step = strike_step(sym)
    ks = set()
    k = (int(price / step) + 1) * step
    while k <= price * 1.55:
        ks.add(round(k, 2))
        k += step
    out = [f".{sym}{e:%y%m%d}C{k:g}" for e in expiries_after(when, 6) for k in sorted(ks)]
    return out


async def candles(session, syms, start, end):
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
                        if c.volume is None or c.close is None:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()
                        if start <= d <= end:
                            got[c.event_symbol.split("{")[0]].append(
                                (d, float(c.close), float(c.volume),
                                 float(c.open_interest or 0)))
                except Exception:
                    pass
        except Exception:
            continue
    return got


def measure(data, end):
    """The pre-defined conditions, computed over one window."""
    peak_vol = peak_ratio = notional = 0.0
    breadth = 0
    late = early = 0.0
    oi_first = oi_last = 0.0
    for rows in data.values():
        rows = sorted(rows)
        if not rows:
            continue
        if max(v for _, _, v, _ in rows) >= 500:
            breadth += 1
        for d, close, vol, oi in rows:
            if vol > peak_vol:
                peak_vol, notional = vol, vol * close * 100
            if vol >= 100:
                peak_ratio = max(peak_ratio, vol / max(oi, 1.0))
            if (end - d).days <= 7:
                late += vol
            else:
                early += vol
        oi_first += rows[0][3]
        oi_last += rows[-1][3]
    return dict(peak_vol=peak_vol, peak_ratio=peak_ratio, notional=notional,
                breadth=breadth,
                accel=(late / max(early, 1.0)) * 3.0,      # 7d vs 21d, per-day basis
                oi_build=(oi_last / oi_first) if oi_first > 0 else 0.0)


_PX = None


def price_on(sym, d):
    """Close on or just before d, from the stored history."""
    global _PX
    if _PX is None:
        _PX = json.load(HIST.open())
    ser = _PX.get(sym)
    if not ser:
        return None
    ks = sorted(k for k in ser if date.fromisoformat(k) <= d)
    return ser[ks[-1]] if ks else None


async def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    evs = [e for e in json.load(EVENTS.open())
            if e["sym"] not in ("LXP", "DVN")][:n]   # LXP gap is a reverse split; DVN is the tariff rally
    s = await fdj.get_session()
    print(f"{len(evs)} events; OTM calls, {LOOKBACK} calendar days before\n")
    print(f"  {'sym':<6}{'event':<12}{'gap':>6} | "
          f"{'peakvol':>8}{'vol/OI':>7}{'accel':>6}{'OIx':>6}{'$notional':>11}{'brd':>4} | "
          f"{'ctrl peak':>10}{'vol/OI':>7}{'accel':>6}")
    print("  " + "-" * 96)
    E, C = defaultdict(list), defaultdict(list)
    for e in evs:
        d = date.fromisoformat(e["date"])
        a = await candles(s, symbols_for(e["sym"], e["pre"], d),
                          d - timedelta(days=LOOKBACK), d - timedelta(days=1))
        m = measure(a, d)
        # CONTROL MUST USE THE PRICE AT THE CONTROL DATE.  Using the pre-event
        # price picked strikes that were far from the money 120 days earlier,
        # so the control measured contracts nobody traded - control median
        # volume came out at 30 on S&P 500 names, which is nonsense.
        cd = d - timedelta(days=120)
        cpx = price_on(e["sym"], cd)
        if cpx is None:
            continue
        b = await candles(s, symbols_for(e["sym"], cpx, cd),
                          cd - timedelta(days=LOOKBACK), cd - timedelta(days=1))
        cm = measure(b, cd)
        for k, v in m.items():
            E[k].append(v)
        for k, v in cm.items():
            C[k].append(v)
        print(f"  {e['sym']:<6}{e['date']:<12}{e['gap']:>+6.0%} | "
              f"{m['peak_vol']:>8,.0f}{m['peak_ratio']:>7.1f}{m['accel']:>6.1f}"
              f"{m['oi_build']:>6.1f}{m['notional']:>11,.0f}{m['breadth']:>4} | "
              f"{cm['peak_vol']:>10,.0f}{cm['peak_ratio']:>7.1f}{cm['accel']:>6.1f}", flush=True)

    print(f"\n  {'condition':<14}{'EVENT median':>14}{'CONTROL median':>16}{'event higher':>14}")
    print("  " + "-" * 58)
    for k in ("peak_vol", "peak_ratio", "accel", "oi_build", "notional", "breadth"):
        if not E[k]:
            continue
        hi = sum(1 for a, b in zip(E[k], C[k]) if a > b)
        print(f"  {k:<14}{statistics.median(E[k]):>14,.1f}"
              f"{statistics.median(C[k]):>16,.1f}{hi}/{len(E[k]):>12}")
    print("\n  'event higher' at about half is no signal. Well above half means the")
    print("  condition is worth encoding into a filter and testing FORWARD.")


if __name__ == "__main__":
    asyncio.run(main())
