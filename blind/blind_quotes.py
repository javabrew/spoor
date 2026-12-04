"""BLIND REHEARSAL: IB NBBO at each order's instant (same method as fill_quotes_all.py).
Resumable: rows already in blind_quotes.csv are skipped. Only REAL quotes are written;
failures go to blind_quotes_fail.csv. Nov-13 expiry is skipped (IB no longer qualifies it)."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, datetime as dt, pathlib, sys
import pandas as pd
from ib_insync import IB, Option
sys.path.insert(0, SPOOR_HOME)
from aggr_rule import aggr

B = pathlib.Path(_os.path.join(SPOOR_HOME, "blind"))
n = pd.read_csv(B / "need_quotes.csv")
n = n[n.expiry != "2026-11-13"].sort_values("expiry")          # Nov-20 first: it is the one about to vanish
OUT = B / "blind_quotes.csv"; FAIL = B / "blind_quotes_fail.csv"
K = ["sym", "anchor", "ts", "expiry", "strike", "side"]
done = set()
if OUT.exists():
    done = set(map(tuple, pd.read_csv(OUT)[K].astype(str).values))
new = not OUT.exists()
fo = open(OUT, "a", newline=""); w = csv.writer(fo)
if new: w.writerow(K + ["price", "bid", "ask", "aggr", "lean"])
ff = open(FAIL, "a", newline=""); wf = csv.writer(ff)
ib = IB(); ib.connect("127.0.0.1", 7497, clientId=378, timeout=20)
cache = {}; consec = 0; ok = 0
for i, r in enumerate(n.itertuples(), 1):
    key = tuple(str(x) for x in (r.sym, r.anchor, r.ts, r.expiry, r.strike, r.side))
    if key in done: continue
    ck = (r.sym, r.expiry, r.strike, r.side)
    if ck not in cache:
        q = ib.qualifyContracts(Option(r.sym, r.expiry.replace("-", ""), float(r.strike), r.side, "SMART",
                                       currency="USD", multiplier="100"))
        cache[ck] = q[0] if q else None
    c = cache[ck]
    if c is None:
        wf.writerow(list(key) + ["NO_CONTRACT"]); ff.flush(); continue
    end = dt.datetime.fromisoformat(r.ts).astimezone(dt.timezone.utc).strftime("%Y%m%d-%H:%M:%S")
    try:
        ba = ib.run(asyncio.wait_for(ib.reqHistoricalTicksAsync(c, "", end, 10, "BID_ASK", useRth=True), timeout=20)) or []
        consec = 0
    except (asyncio.TimeoutError, TimeoutError):
        consec += 1
        if consec >= 8: raise SystemExit("8 consecutive timeouts - feed dead; rerun to resume")
        continue
    ba = [x for x in ba if x.time.isoformat() <= r.ts]
    if not ba or not (ba[-1].priceBid and ba[-1].priceAsk and ba[-1].priceAsk >= ba[-1].priceBid):
        wf.writerow(list(key) + ["NO_QUOTE"]); ff.flush(); continue
    b, a = ba[-1].priceBid, ba[-1].priceAsk
    half = (a - b) / 2
    w.writerow(list(key) + [r.price, b, a, aggr(r.price, b, a), round((r.price - (a + b) / 2) / half, 4) if half > 0 else ""])
    fo.flush(); ok += 1
    if i % 25 == 0: print(f"  {i}/{len(n)} real {ok}", flush=True)
print(f"done: real {ok}", flush=True)
