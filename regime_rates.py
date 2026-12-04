"""UP10 / DOWN10 / FLAT10 earnings-reaction rates across REGIMES.

broad_daily.json starts 2022-12-29, so it contains NO bear market: 2023-2026
only. The user: "Bear or correction periods will have different breakdown" ...
"Go to tastytrade then." dxFeed daily equity candles reach back years, and the
SEC 8-K calendar already covers 2013+.

Samples the names with the most 8-K item 2.02 filings, pulls daily equity
candles from 2016, and reports the breakdown per quarter - so 2018Q4, 2020Q1
and all of 2022 become visible.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, statistics as st, sys, time
from collections import defaultdict
from datetime import datetime, date, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
cal = json.loads((H / "data" / "earn_cal.json").read_text())
N_NAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 500
START = date(2016, 1, 1)
CHUNK, TIMEOUT, BUDGET = 50, 3.0, 90.0

def events(rows):
    out = []
    if isinstance(rows, dict): rows = [rows]
    if isinstance(rows, str): return out
    for r in (rows or []):
        if not isinstance(r, dict): continue
        for it in r.get("ev", []):
            if isinstance(it, (list, tuple)) and len(it) >= 2:
                try: hr = int(str(it[1])[11:13])
                except Exception: hr = 21
                out.append((str(it[0])[:10], hr))
    return out

EV = {s: events(v) for s, v in cal.items()}
ranked = sorted(EV, key=lambda s: -len(EV[s]))[:N_NAMES]
print("  %d names, %d total 8-K events in them" % (
    len(ranked), sum(len(EV[s]) for s in ranked)), flush=True)

async def main():
    sess = await fdj.get_session()
    px = defaultdict(dict)
    for i in range(0, len(ranked), CHUNK):
        chunk = ranked[i:i+CHUNK]; t0 = time.time(); n0 = sum(len(v) for v in px.values())
        try:
            async with DXLinkStreamer(sess) as st2:
                await st2.subscribe_candle(chunk, "1d",
                    start_time=datetime.combine(START, datetime.min.time(), tzinfo=timezone.utc))
                it = st2.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.close is None: continue
                        d = datetime.fromtimestamp(c.time/1000, tz=timezone.utc).date()
                        px[c.event_symbol.split("{")[0]][d.isoformat()] = float(c.close)
                except Exception:
                    pass
        except Exception:
            pass
        print("    chunk %d/%d  +%d candles  (%d names loaded)" % (
            i//CHUNK+1, (len(ranked)+CHUNK-1)//CHUNK,
            sum(len(v) for v in px.values())-n0, len(px)), flush=True)
    (H / "regime_px.json").write_text(json.dumps(px))

    react = []
    for s in ranked:
        p = px.get(s) or {}
        ds = sorted(p); idx = {d: j for j, d in enumerate(ds)}
        if len(ds) < 100: continue
        for d0, hr in EV[s]:
            if d0 in idx:
                j = idx[d0] if hr < 13 else idx[d0] + 1
            else:
                nx = [x for x in ds if x > d0]
                if not nx: continue
                j = idx[nx[0]]
            if j <= 0 or j >= len(ds): continue
            react.append((ds[j], 100*(p[ds[j]]/p[ds[j-1]] - 1)))
    react.sort()
    print("\n  %d reactions priced, %s .. %s" % (
        len(react), react[0][0], react[-1][0]))
    byq = defaultdict(list)
    for d, g in react:
        byq["%sQ%d" % (d[:4], (int(d[5:7])-1)//3+1)].append(g)
    print("\n  %-9s%8s%8s%9s%9s%7s%10s" % (
        "quarter","events","UP10%","DOWN10%","FLAT10%","u/d","median"))
    for k in sorted(byq):
        g = byq[k]; n = len(g)
        if n < 80: continue
        u = sum(1 for x in g if x >= 10); dn = sum(1 for x in g if x <= -10)
        print("  %-9s%8d%7.1f%%%8.1f%%%8.1f%%%7.2f%9.2f%%" % (
            k, n, 100*u/n, 100*dn/n, 100*(n-u-dn)/n, u/max(dn,1), st.median(g)))
    print("\n  BY YEAR")
    byy = defaultdict(list)
    for d, g in react: byy[d[:4]].append(g)
    print("  %-7s%8s%8s%9s%9s%7s%10s" % ("year","events","UP10%","DOWN10%","FLAT10%","u/d","median"))
    for k in sorted(byy):
        g = byy[k]; n = len(g)
        if n < 100: continue
        u = sum(1 for x in g if x >= 10); dn = sum(1 for x in g if x <= -10)
        print("  %-7s%8d%7.1f%%%8.1f%%%8.1f%%%7.2f%9.2f%%" % (
            k, n, 100*u/n, 100*dn/n, 100*(n-u-dn)/n, u/max(dn,1), st.median(g)))

asyncio.run(main())
