"""BLIND REHEARSAL: daily OI + volume (dxFeed 1d candles) for the candidate contracts.
Only stamps dated ON OR BEFORE the anchor are written (the anchor-dated stamp = end of T-1).
Keeps a candle when it carries OI even if volume is None (no-trade days matter for dormancy)."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
import pandas as pd
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

B = pathlib.Path(_os.path.join(SPOOR_HOME, "blind"))
c = pd.read_csv(B / "cand_pre_oi.csv")
r = pd.read_csv(B / "blind_orders.csv", usecols=["sym", "anchor", "date"])
start = {k: date.fromisoformat(g.date.min()) - timedelta(days=30) for k, g in r.groupby(["sym", "anchor"])}
want = c.groupby(["sym", "anchor", "expiry", "strike"]).size().reset_index()[["sym", "anchor", "expiry", "strike"]]
syms = {}
for x in want.itertuples():
    e = date.fromisoformat(x.expiry)
    syms[f".{x.sym}{e:%y%m%d}C{x.strike:g}"] = (x.sym, x.anchor, x.expiry, x.strike)
print("contracts", len(syms), flush=True)

async def main():
    sess = await fdj.get_session()
    got = defaultdict(dict)
    items = list(syms.items())
    for i in range(0, len(items), 40):
        chunk = items[i:i + 40]
        st0 = min(start[(m[0], m[1])] for _, m in chunk)
        t0 = time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle([s for s, _ in chunk], "1d",
                    start_time=datetime.combine(st0, datetime.min.time(), tzinfo=timezone.utc))
                it = st.listen(Candle).__aiter__()
                try:
                    while time.time() - t0 < 45:
                        cd = await asyncio.wait_for(it.__anext__(), timeout=4.0)
                        if cd.open_interest is None and cd.volume is None: continue
                        d = datetime.fromtimestamp(cd.time / 1000, tz=timezone.utc).date().isoformat()
                        got[cd.event_symbol.split("{")[0]][d] = (cd.volume, cd.open_interest)
                except Exception:
                    pass
        except Exception as e:
            print("  chunk error", e, flush=True)
        print(f"  {min(i + 40, len(items))}/{len(items)} contracts with data {len(got)}", flush=True)
    with open(B / "blind_oi.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["sym", "anchor", "expiry", "strike", "side", "date", "volume", "open_interest"])
        for s, (sym, anc, exp, k) in syms.items():
            for d, (v, o) in sorted(got.get(s, {}).items()):
                if d <= anc:
                    w.writerow([sym, anc, exp, k, "C", d, "" if v is None else float(v), "" if o is None else float(o)])
asyncio.run(main())
