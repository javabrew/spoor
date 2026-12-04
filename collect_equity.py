"""Daily equity candles WITH VOLUME for every name in the mining sample.

Item 4 of the improvement list, and the largest structural omission: all 61
option-tape features ignore the underlying entirely. Share volume against its
own baseline, the direction the stock moved on the heavy option days, and the
dealer-hedging footprint (a market maker short calls must BUY stock) are all
orthogonal to anything measured so far - and for a small name the informed
trade may be in the stock rather than the chain.

Equity history is continuous, so one subscription per name covers every window
date. That makes this the cheapest item on the list: ~400 names, minutes.

DXFeed equity daily candles DO carry volume (AAPL 14.7m median, BRZE 839k),
unlike option daily candles which silently omit it. Verified 2026-10-25.

Writes data/equity_daily.json:  sym -> {date: [close, volume, high, low, open]}

Usage:  python3.12 study/spoor/collect_equity.py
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

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
OUT = D / "equity_daily.json"
CHUNK, TIMEOUT = 40, 6.0
# --refresh N re-pulls the last N calendar days for EVERY name and merges.
# Without it the resume skips names already present - which is why the file
# went stale: all 790 scanned names were already in it, so a plain run did
# nothing and the forward record quietly lost its gap-detection leg.
REFRESH = 0
if "--refresh" in sys.argv:
    _i = sys.argv.index("--refresh")
    REFRESH = int(sys.argv[_i + 1]) if len(sys.argv) > _i + 1 else 10
START = (datetime.now(timezone.utc) - timedelta(days=REFRESH) if REFRESH
         else datetime(2022, 12, 1, tzinfo=timezone.utc))


async def main():
    syms = set()
    for fn in ("panel_mine.csv", "panel_full.csv", "panel_nonma.csv"):
        p = H / fn
        if p.exists():
            with p.open() as f:
                for r in csv.DictReader(f):
                    syms.add(r["sym"])
    syms |= set(json.loads((H / "universe_optionable.json").read_text()))   # live scan universe
    syms = sorted(syms)
    print(f"{len(syms)} names, daily candles from {START:%Y-%m-%d}\n")
    s = await fdj.get_session()
    out = {}
    if OUT.exists():
        out = json.loads(OUT.read_text())
        if REFRESH:
            print(f"  REFRESH {REFRESH}d: re-pulling ALL {len(syms)} names, "
                  f"merging into {len(out)} existing\n")
        else:
            syms = [x for x in syms if x not in out]
            print(f"  resuming: {len(out)} already done, {len(syms)} to go\n")
    for i in range(0, len(syms), CHUNK):
        batch = syms[i:i + CHUNK]
        got = defaultdict(dict)
        try:
            async with DXLinkStreamer(s) as st:
                await st.subscribe_candle(batch, "1d", start_time=START)
                it = st.listen(Candle).__aiter__()
                try:
                    while True:
                        c = await asyncio.wait_for(it.__anext__(), timeout=TIMEOUT)
                        # A ZERO CLOSE IS A PHANTOM, NOT A PRICE. The guard
                        # used to test None only, so DXFeed candles carrying
                        # close=0.0 were written as real bars - that is where
                        # the 2026-10-21/22 hole came from, 1,067 names at
                        # 0.00, and a --refresh then OVERWROTE good sessions
                        # with the same zeros. Caught 2026-10-29 mid-refill
                        # when 10-23 went from priced to zero.
                        if c.close is None or float(c.close) <= 0:
                            continue
                        d = datetime.fromtimestamp(c.time / 1000,
                                                   tz=timezone.utc).date()
                        got[c.event_symbol.split("{")[0]][d.isoformat()] = [
                            float(c.close),
                            float(c.volume) if c.volume is not None else None,
                            float(c.high) if c.high is not None else None,
                            float(c.low) if c.low is not None else None,
                            float(c.open) if c.open is not None else None]
                except Exception:
                    pass
        except Exception as e:
            print(f"  chunk {i}: {type(e).__name__}", flush=True)
        for k, v in got.items():
            # MERGE, never replace. out[k] = v would have thrown away four
            # years of history on any short-window refresh.
            out.setdefault(k, {}).update(v)
        OUT.write_text(json.dumps(out))
        wv = sum(1 for v in got.values()
                 if any(x[1] is not None for x in v.values()))
        print(f"  [{min(i+CHUNK,len(syms))}/{len(syms)}] {len(got)} names, "
              f"{wv} with volume   total {len(out)}", flush=True)
    n = sum(len(v) for v in out.values())
    wv = sum(1 for v in out.values() if any(x[1] is not None for x in v.values()))
    print(f"\n  wrote {OUT.name}: {len(out)} names, {n:,} bars, "
          f"{wv} names with volume")


if __name__ == "__main__":
    asyncio.run(main())
