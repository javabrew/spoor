"""Is 10-28 (the EVE) unusual for GOOG, one session at a time?

The user: "With scheduled events we may not even need a week before. Look for
1 day prior maybe." Right - and it fits the data, because 1m retention turns
out to be about a MONTH, not three (the Aug and Sep baseline anchors returned
ZERO bars; only mid-October did).

So the test is per-session, within GOOG: rank 2026-10-28 against every other
session we hold, on one-sided put buying at 1-minute resolution.

Metric per session, OTM puts only:
    max_min    the largest single-minute net buyer-initiated volume
    n100/200   how many minutes exceeded +100 / +200 net
    net        the session's total net (the crowd)

Usage:  python3.12 study/spoor/goog_eve.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)


async def closes():
    s = await fdj.get_session()
    out = {}
    async with DXLinkStreamer(s) as st:
        await st.subscribe_candle(["GOOG"], "1d",
            start_time=datetime(2026, 9, 20, tzinfo=timezone.utc))
        it = st.listen(Candle).__aiter__()
        try:
            import asyncio as A
            while True:
                c = await A.wait_for(it.__anext__(), timeout=4)
                if c.close:
                    out[datetime.fromtimestamp(c.time / 1000,
                                               tz=timezone.utc).date()] = float(c.close)
        except Exception:
            pass
    return out


px = asyncio.run(closes())
print(f"  GOOG daily closes: {len(px)} sessions "
      f"{min(px)} .. {max(px)}")

bars = defaultdict(list)          # date -> [(ts, strike, net)]
for f in ("goog_1m.csv", "goog_base_1m.csv"):
    p = H / f
    if not p.exists():
        continue
    for r in csv.DictReader(open(p)):
        if r.get("side", "P") != "P" and "side" in r:
            continue
        try:
            d = date.fromisoformat(r["date"])
            k = float(r["strike"]); v = float(r["volume"] or 0)
            bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        except (TypeError, ValueError):
            continue
        if v <= 0:
            continue
        bars[d].append((k, av - bv, av + bv))

ks = sorted(px)
rows = []
for d in sorted(bars):
    prev = [x for x in ks if x < d]
    if not prev:
        continue
    spot = px[prev[-1]]           # the close BEFORE that session
    sel = [(k, n, t) for k, n, t in bars[d] if k < spot]
    if len(sel) < 50:
        continue
    nets = [n for _, n, _ in sel]
    rows.append(dict(d=d, spot=spot, nbar=len(sel),
                     mx=max(nets), n100=sum(1 for n in nets if n > 100),
                     n200=sum(1 for n in nets if n > 200),
                     net=sum(nets), vol=sum(t for _, _, t in sel)))

print(f"\n  GOOG, ONE-SIDED OTM PUT BUYING BY SESSION  ({len(rows)} sessions)")
print(f"    {'date':<12}{'spot':>8}{'put vol':>9}{'net':>9}{'max minute':>12}"
      f"{'min>100':>9}{'min>200':>9}")
print("    " + "-" * 68)
for x in sorted(rows, key=lambda z: z["d"]):
    tag = "   <- THE EVE" if x["d"] == date(2026, 10, 28) else (
          "   <- gap day" if x["d"] >= date(2026, 10, 29) else "")
    print(f"    {str(x['d']):<12}{x['spot']:>8.2f}{x['vol']:>9,.0f}"
          f"{x['net']:>+9,.0f}{x['mx']:>+12,.0f}{x['n100']:>9}{x['n200']:>9}{tag}")

pre = [x for x in rows if x["d"] < date(2026, 10, 29)]
eve = [x for x in pre if x["d"] == date(2026, 10, 28)]
oth = [x for x in pre if x["d"] != date(2026, 10, 28)]
if eve and oth:
    e = eve[0]
    print(f"\n  THE EVE RANKED against {len(oth)} other GOOG sessions")
    for f, lbl in (("vol", "put volume"), ("mx", "largest single minute"),
                   ("n100", "minutes > +100"), ("n200", "minutes > +200"),
                   ("net", "session net (crowd)")):
        v = sorted(x[f] for x in oth)
        pct = 100.0 * sum(1 for y in v if y < e[f]) / len(v)
        print(f"    {lbl:<24}{e[f]:>10,.0f}   median of the rest "
              f"{st.median(v):>9,.0f}   {pct:>3.0f}th pct")
