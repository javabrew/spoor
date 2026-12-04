"""Backfill missing sessions in broad_daily.json and report coverage per session.

WHY. broad_daily.json held 2026-10-29 for exactly 1 name out of 3,447 while
10-28 and 10-30 each had ~3,440. A whole session was absent, so every gap the
scan reported on 2026-10-30 was really a two-session move: AMD read -12.7%
against a true one-day -10.8%. broad_gaps.json is built from this file and
parts 1 and 2 were drawn from that, which is why both carried a large
2026-10-30 cluster.

This re-pulls a recent window and MERGES, so it cannot lose existing history,
then prints per-session coverage before and after. If a session is still thin
afterwards the data genuinely is not served and the scan has to exclude it
rather than silently span it.

Usage:  python3.12 study/spoor/daily_patch.py [from_date]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, sys, time
from collections import defaultdict, Counter
from datetime import date, datetime, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(SPOOR_HOME)
F = H / "broad_daily.json"
FROM = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 10, 1)
CHUNK, TIMEOUT, BUDGET = 100, 1.5, 30.0


def cover(px, label):
    c = Counter()
    for v in px.values():
        for d in v:
            c[str(d)] += 1
    print(f"  {label}")
    for d in sorted(c)[-12:]:
        flag = "   <-- THIN" if c[d] < 0.5 * max(c.values()) else ""
        print(f"     {d}  {c[d]:>5}{flag}")
    return c


async def main():
    cur = json.loads(F.read_text())
    syms = sorted(cur)
    cover(cur, "BEFORE")
    s = await fdj.get_session()
    got = defaultdict(dict)
    errs, tod, t0 = 0, date.today(), time.time()
    for i in range(0, len(syms), CHUNK):
        c0 = time.time()
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(
                    syms[i:i + CHUNK], "1d",
                    start_time=datetime.combine(FROM, datetime.min.time(),
                                                tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - c0 < BUDGET:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        if c.close is None or float(c.close) <= 0:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        if d >= tod:
                            continue
                        got[c.event_symbol.split("{")[0]][str(d)] = float(c.close)
                except Exception:
                    pass
        except Exception as e:
            errs += 1
            print(f"    chunk at {i} FAILED: {type(e).__name__}", flush=True)
        if (i // CHUNK) % 6 == 0:
            print(f"    {min(i+CHUNK,len(syms))}/{len(syms)}  {len(got)} names"
                  f"  {time.time()-t0:.0f}s", flush=True)
    print(f"  pulled {len(got)} names in {time.time()-t0:.0f}s"
          f"   CHUNK FAILURES: {errs}")
    if errs:
        print("  WARNING: failed chunks mean missing names, not absent sessions.")
    add = 0
    for sym, ser in got.items():
        tgt = cur.setdefault(sym, {})
        for d, v in ser.items():
            if d not in tgt:
                add += 1
            tgt[d] = v
    F.write_text(json.dumps(cur))
    print(f"\n  merged: {add} new (name, session) closes added\n")
    cover(cur, "AFTER")


asyncio.run(main())
