"""Did each qualifying order OPEN or CLOSE a position?

dOI = OI(d+1) - OI(d), because OI is reported with a one-session lag.
Zeros are MISSING DATA, not zero positions - 22% of panel rows had
open_interest<=0 and taking them literally invents phantom builds.

Matters because the dealer's hedge direction depends on it:
  customer OPENS a long call   -> dealer sells call, BUYS stock  -> firms
  customer CLOSES a long call  -> dealer buys call back, SELLS stock -> sags
Same wing, same size, opposite stock pressure. R12 assumed every order was an
opening trade.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

# the 8 qualifying orders from R12: sym, trade date, expiry, strike, side, size
Q = [("APG",  "2026-10-28", "2026-11-20", 40,  "P", 2500),
     ("HAS",  "2026-10-19", "2026-11-20", 100, "C", 1000),
     ("GPN",  "2026-10-28", "2026-12-18", 95,  "C", 1682),
     ("TXT",  "2026-10-23", "2026-11-20", 78,  "C", 626),
     ("FDXF", "2026-10-27", "2026-11-20", 120, "C", 632),
     ("RMD",  "2026-10-29", "2026-11-20", 240, "P", 250),
     ("BTSG", "2026-10-26", "2026-12-18", 60,  "P", 186),
     ("KEYS", "2026-10-14", "2026-12-18", 380, "C", 275)]

def dxsym(sym, exp, k, side):
    e = date.fromisoformat(exp)
    return f".{sym}{e:%y%m%d}{side}{round(k,2):g}"

async def main():
    sess = await fdj.get_session()
    syms = [dxsym(s, e, k, sd) for s, d, e, k, sd, n in Q]
    start = date(2026, 10, 10)
    got = defaultdict(list)
    async with DXLinkStreamer(sess) as st:
        await st.subscribe_candle(syms, "1d",
            start_time=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc))
        it = st.listen(Candle).__aiter__()
        t0 = time.time()
        try:
            while time.time() - t0 < 60:
                c = await asyncio.wait_for(it.__anext__(), timeout=3.0)
                if c.close is None:
                    continue
                d = datetime.fromtimestamp(c.time/1000, tz=timezone.utc).date()
                got[c.event_symbol.split("{")[0]].append(
                    (d, float(c.volume or 0), float(c.open_interest or 0)))
        except Exception:
            pass

    print("  %-6s%-9s%-16s%8s%10s%10s%9s%9s   %s" % (
        "sym","side","contract","size","OI(d)","OI(d+1)","dOI","dOI/size","verdict"))
    for s, d, e, k, sd, n in Q:
        key = dxsym(s, e, k, sd)
        rows = sorted(got.get(key, []))
        if not rows:
            print("  %-6s%-9s%-16s%8d   NO CANDLES RETURNED" % (s, sd, key, n)); continue
        td = date.fromisoformat(d)
        oi = {r[0]: r[2] for r in rows if r[2] > 0}      # zeros = missing
        cur = oi.get(td)
        nxt = None
        for off in (1, 2, 3, 4):
            if (td + timedelta(days=off)) in oi:
                nxt = oi[td + timedelta(days=off)]; break
        if cur is None or nxt is None:
            print("  %-6s%-9s%-16s%8d%10s%10s     OI MISSING (zeros are missing data)" % (
                s, sd, key, n, int(cur) if cur else "-", int(nxt) if nxt else "-"))
            continue
        doi = nxt - cur
        r = doi / n
        v = "OPENED" if r >= 0.5 else ("CLOSED" if r <= -0.5 else "mixed/transfer")
        print("  %-6s%-9s%-16s%8d%10d%10d%+9d%9.2f   %s" % (
            s, sd, key, n, cur, nxt, doi, r, v))

asyncio.run(main())
