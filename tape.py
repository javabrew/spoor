"""WATCH the intraday tape for one name. For the eye, not for a score.

Built 2026-10-28 after a day spent trying to SCORE intraday features, which was
the wrong job: *"WATCH intraday NOT programmmaticaly"*. Nothing here filters,
thresholds or classifies. It prints the footprint and gets out of the way.

Six hourly features were measured on 249,374 bars and none separated events
from controls. That is not the reason to abandon intraday - it is the reason to
stop automating it. 36.5% of hourly option bars are a single price and the
median bar is 7 contracts, so there is rarely enough structure inside an hour
for a statistic. There is often plenty for a person reading context: WHICH
contract, WHICH hour, into WHAT standing open interest, at WHAT price.

WHAT YOU SEE
  one block per contract, newest session at the bottom
  a row per session: the 7 hourly cells, then the day's total, OI and price
  a cell is that hour's volume; "." means it traded at ONE PRICE all hour,
  "^" means the hour closed above its open, "v" below
  OI is the open interest reported the NEXT morning, so dOI is what that
  session's trading actually created (alignment verified: corr 0.510 vs 0.169
  for the same-day reading)

WHAT IT CANNOT SHOW
  Direction. Volume is unsigned - a print at 2.50 is the same whether the buyer
  lifted the offer or the seller hit the bid. "^" is the hour's price change,
  NOT evidence of who initiated. Signing a trade needs the bid/ask at the time
  of the print, which TimeAndSale carries and does not serve historically.
  Hourly candles for options older than ~9 months do not come back at all.

Usage:  python3.12 study/spoor/tape.py KNSA [n_contracts]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio
import csv
import pathlib
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
PERIOD, TIMEOUT = "1h", 4.0
HOURS = ["13", "14", "15", "16", "17", "18", "19", "20"]


def daily(sym):
    """per-contract daily volume, OI, close and moneyness from live_panel"""
    d = defaultdict(dict)
    spot = {}
    for r in csv.DictReader((H / "live_panel.csv").open()):
        if r["sym"] != sym:
            continue
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"]); sp = float(r["spot"])
        except (TypeError, ValueError):
            continue
        d[r["contract"]][r["date"]] = (v, o, c, m)
        if sp > 0:
            spot[r["date"]] = sp
    return d, spot


async def bars(cons, since):
    out = defaultdict(lambda: defaultdict(dict))
    s = await fdj.get_session()
    start = datetime.combine(since, datetime.min.time(), tzinfo=timezone.utc)
    async with DXLinkStreamer(s) as st:
        await st.subscribe_candle(cons, PERIOD, start_time=start)
        it = st.listen(Candle).__aiter__()
        try:
            while True:
                c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                if c.volume is None or c.close is None or float(c.volume) <= 0:
                    continue
                t = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc)
                out[c.event_symbol.split("{")[0]][t.date().isoformat()][
                    t.strftime("%H")] = (float(c.volume), c.open, c.close)
        except Exception:
            pass
    return out


async def main():
    sym = sys.argv[1].upper()
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    dd, spot = daily(sym)
    tot = {k: sum(v for v, *_ in by.values()) for k, by in dd.items()}
    otm = {k for k, by in dd.items()
           if any(m >= 1.00 for *_, m in by.values())}
    cons = sorted((k for k in otm if tot[k] > 0), key=lambda k: -tot[k])[:top]
    if not cons:
        print(f"  no OTM contracts with volume for {sym}")
        return
    alld = sorted({d for k in cons for d in dd[k]})
    since = date.fromisoformat(alld[0]) - timedelta(days=2)
    bb = await bars(cons, since)

    print(f"\n  {sym}   spot {spot.get(alld[-1], 0):.2f} on {alld[-1]}"
          f"   ({len(alld)} sessions, hours in UTC; 13:00 = the US open)")
    for con in cons:
        by = dd[con]
        print(f"\n  {con}    total {tot[con]:,.0f} contracts")
        print(f"    {'date':<12}" + "".join(f"{h+':00':>9}" for h in HOURS)
              + f"{'day':>8}{'OI':>8}{'dOI':>7}{'px':>7}{'mny':>6}")
        print("    " + "-" * (12 + 9 * len(HOURS) + 36))
        for i, d in enumerate(alld):
            if d not in by:
                continue
            v, o, c, m = by[d]
            nxt = [x for x in alld if x > d and x in by]
            doi = (by[nxt[0]][1] - o) if nxt else None
            cells = ""
            for h in HOURS:
                b = bb.get(con, {}).get(d, {}).get(h)
                if not b:
                    cells += f"{'':>9}"
                else:
                    bv, bo, bc = b
                    mark = ("." if bo == bc else "^" if bc > bo else "v")
                    cells += f"{f'{bv:,.0f}{mark}':>9}"
            print(f"    {d:<12}{cells}{v:>8,.0f}{o:>8,.0f}"
                  f"{(f'{doi:+,.0f}' if doi is not None else ''):>7}"
                  f"{c:>7.2f}{m:>6.2f}")
    print("\n  cell = that hour's volume.  . = one price all hour   "
          "^ = closed up   v = closed down")
    print("  dOI = open interest created by THAT session's trading "
          "(next morning's OI minus this morning's).")
    print("  Volume is UNSIGNED. ^ is the hour's price change, not proof of "
          "who initiated.")


if __name__ == "__main__":
    asyncio.run(main())
