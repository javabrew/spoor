"""Collect the raw option panel around takeover announcements. No metrics, no filters.

The user's instruction, after watching Claude pick three different thresholds
and get three different answers: "we just simply collect option data 20 days
before. Then we do a data-mining to find what's the pattern is."

That is the right order.  Every metric tried so far - volume/OI, dollar
notional, volume vs baseline - was chosen before looking, and each one decided
the answer.  This writes the underlying data instead and leaves the question of
what counts as an anomaly until it can be read off the panel.

One row per (event, contract, day):

  sym, event_date, gap        the takeover
  window                      'pre'  = the 20 sessions before the announcement
                              'ctrl' = the same span 120 days earlier
  contract, expiry, strike    the option
  date, sessions_before       when
  close, volume, open_interest   what traded
  spot, moneyness, dte        context

Both windows are collected for every name, so any pattern found in 'pre' can be
checked against 'ctrl' without re-fetching.

Writes study/uoa_panel.csv.

Usage:  python3.12 study/spoor/collect.py [n_events]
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

SCRATCH = pathlib.Path(_os.path.join(SPOOR_HOME, "data"))
OUT = pathlib.Path(_os.path.join(SPOOR_HOME, "panel_earn.csv"))
DAYS = 32          # calendar days, enough to contain 20 sessions + day 0
AFTER = 8          # calendar days AFTER the announcement, to price the payoff
CTRL_LAG = 120
CHUNK = 35

FIELDS = ["sym", "event_date", "gap", "window", "contract", "expiry", "strike",
          "date", "sessions_before", "close", "volume", "open_interest",
          "spot", "moneyness", "dte"]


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
    # No convention means the name has no listed chain.  Defaulting to a step
    # of 5 would request symbols that do not exist and return empty, which
    # reads as "no activity" - the error that silently zeroed a third of the
    # first sample.  Return None and let the caller skip the name.
    return float(c["step"]) if c else None


LO, HI = 0.85, 1.60        # strike / spot


def symbols_for(sym, price, when):
    """Calls from 15% IN the money to 60% out, on the name's real strike grid.

    The first pass collected OTM only (spot to +55%) and found a paying
    contract for just 3 of 33 deals - for the rest, the options that actually
    paid were at or near the money and were never fetched.  A takeover gaps the
    stock 15-50%, so the ATM strike pays several times over; the deep OTM wing
    is not where the money is for most deals.
    """
    step = step_for(sym)
    if not step:
        return []
    ks, k = [], (int(price * LO / step)) * step
    while k <= price * HI:
        if k > 0:
            ks.append(round(k, 2))
        k += step
    return [(f".{sym}{e:%y%m%d}C{k:g}", e, k)
            for e in monthlies_after(when, 6) for k in ks]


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
                        if c.volume is None or c.close is None:
                            continue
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
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 37
    evs = [e for e in json.load((SCRATCH / "earn_events.json").open())
           if e["sym"] not in ("LXP", "DVN")][:n]
    px = json.load((SCRATCH / "hist_big.json").open())
    s = await fdj.get_session()
    rows, seen = [], 0

    for e in evs:
        ev = date.fromisoformat(e["date"])
        ser = {date.fromisoformat(k): v for k, v in px.get(e["sym"], {}).items()}
        for window, anchor in (("pre", ev), ("ctrl", ev - timedelta(days=CTRL_LAG))):
            ks = sorted(k for k in ser if k <= anchor)
            spot0 = ser[ks[-1]] if ks else e["pre"]
            syms = symbols_for(e["sym"], spot0, anchor)
            data = await candles(s, [t[0] for t in syms], anchor - timedelta(days=DAYS))
            meta = {t[0]: (t[1], t[2]) for t in syms}
            # sessions_before: 0 = the announcement day itself, 20 = twenty
            # sessions earlier.  Day 0 is included so the jump is visible, but
            # it contains the news and must be excluded from any signal.
            # sessions_before: 0 = the announcement day, 20 = twenty sessions
            # earlier, NEGATIVE = after the announcement.  The post-event days
            # are what price the payoff: the user's point is that a contract at
            # 0.40 before and 2.60 after is the only one worth having bought.
            lo = anchor - timedelta(days=DAYS)
            hi = anchor + timedelta(days=AFTER)
            sess = sorted({d for rws in data.values() for d, *_ in rws
                           if lo <= d <= hi})
            zero = max([d for d in sess if d <= anchor], default=None)
            if zero is None:
                continue
            z = sess.index(zero)
            rank = {d: z - i for i, d in enumerate(sess)}
            rank = {d: r for d, r in rank.items() if -5 <= r <= 20}
            for con, rws in data.items():
                exp, strike = meta[con]
                for d, close, vol, oi in rws:
                    if d not in rank:
                        continue
                    sp = ser.get(d) or spot0
                    rows.append({
                        "sym": e["sym"], "event_date": e["date"],
                        "gap": round(e["gap"], 4), "window": window,
                        "contract": con, "expiry": exp.isoformat(),
                        "strike": strike, "date": d.isoformat(),
                        "sessions_before": rank[d], "close": close,
                        "volume": vol, "open_interest": oi, "spot": round(sp, 4),
                        "moneyness": round(strike / sp, 4) if sp else "",
                        "dte": (exp - d).days})
            seen += 1
        print(f"  {e['sym']:<7}{e['date']:<12}  rows so far {len(rows):>7,}", flush=True)

    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"\n  wrote {len(rows):,} rows to {OUT}")
    print(f"  {len({r['sym'] for r in rows})} names, "
          f"{len({r['contract'] for r in rows}):,} contracts, "
          f"both windows")


if __name__ == "__main__":
    asyncio.run(main())
