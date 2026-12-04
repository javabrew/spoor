"""Pull daily OI + volume for EXACTLY the contracts the tick data contains.

The previous version COMPUTED expiries as "the first two third-Fridays after
the anchor". For an Oct-14 anchor that gave Oct-16 (expires days after the
anchor - useless) and Nov-20, and never Dec-18. It also missed every WEEKLY,
because IB's two nearest LIVE expiries are often weeklies.

Result: only 5 of 13 collected cases had full coverage, 2 had none, and the
measure scored unscorable cases as 0.0x - indistinguishable from "small
orders". GPN's winning rehearsal signature was in Dec-18 and would have been
missed entirely.

Fix: read the tick files, take the (expiry, strike, side) actually traded, pull
those. No guessing.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
SRC = sys.argv[1:] or ["batch1_ticks.csv", "p1_ticks.csv", "p2_ticks.csv"]
OUT = H / "oi_exact.csv"
CHUNK, TIMEOUT, BUDGET = 100, 2.0, 45.0

want = defaultdict(set); spanstart = {}
for f in SRC:
    try: rdr = csv.DictReader(open(H/f))
    except FileNotFoundError: continue
    for r in rdr:
        k = (r["sym"], r["anchor"])
        want[k].add((r["expiry"], float(r["strike"]), r["side"]))
        d = "%s-%s-%s" % (r["date"][:4], r["date"][4:6], r["date"][6:8])
        if k not in spanstart or d < spanstart[k]: spanstart[k] = d
print("  %d cases, %d distinct contracts actually traded" % (
    len(want), sum(len(v) for v in want.values())), flush=True)

done = set()
if OUT.exists():
    for r in csv.DictReader(open(OUT)): done.add((r["sym"], r["anchor"]))

async def main():
    sess = await fdj.get_session()
    new = not OUT.exists()
    f = open(OUT, "a", newline=""); w = csv.writer(f)
    if new:
        w.writerow(["sym","anchor","contract","expiry","strike","side","date",
                    "volume","open_interest","close"]); f.flush()
    for i, (k, contracts) in enumerate(sorted(want.items()), 1):
        sym, anch = k
        if k in done:
            print("  %-6s skip" % sym, flush=True); continue
        syms = []
        for exp, strike, side in sorted(contracts):
            e = date(int(exp[:4]), int(exp[4:6]), int(exp[6:8]))
            syms.append((f".{sym}{e:%y%m%d}{side}{strike:g}", e, strike, side))
        start = date.fromisoformat(spanstart[k]) - timedelta(days=20)
        got = defaultdict(list)
        for j in range(0, len(syms), CHUNK):
            chunk = syms[j:j+CHUNK]; t0 = time.time()
            try:
                async with DXLinkStreamer(sess) as st:
                    await st.subscribe_candle([c[0] for c in chunk], "1d",
                        start_time=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc))
                    it = st.listen(Candle).__aiter__()
                    try:
                        while time.time()-t0 < BUDGET:
                            c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                            if c.volume is None or c.close is None: continue
                            d = datetime.fromtimestamp(c.time/1000, tz=timezone.utc).date()
                            got[c.event_symbol.split("{")[0]].append(
                                (d, float(c.volume), c.open_interest, float(c.close)))
                    except Exception: pass
            except Exception: pass
        meta = {c[0]: c for c in syms}; n = 0
        for key, rs in got.items():
            m = meta.get(key)
            if not m: continue
            _, e, strike, side = m
            for d, vol, oi, cl in sorted(rs):
                oiv = float(oi) if oi is not None and float(oi) > 0 else ""
                w.writerow([sym, anch, key, e.isoformat(), strike, side,
                            d.isoformat(), vol, oiv, cl]); n += 1
        f.flush()
        print("  %-6s %s  %3d contracts -> %4d candle rows   (%d/%d)" % (
            sym, anch, len(syms), n, i, len(want)), flush=True)
    print("EXACT OI COLLECTION COMPLETE -> %s" % OUT, flush=True)

asyncio.run(main())
