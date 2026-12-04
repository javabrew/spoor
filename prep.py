"""Fill the two gaps before the option pull: spot history and strike grids.

The 52 verified events include 12 names that were never on the M&A target list,
so ma_px_big.json has no prices for them, and 13 names with no strike spacing
cached. Strike spacing must be LEARNED FROM THE LIVE CHAIN and never guessed
from the price level - guessing it was the bug that requested non-existent
symbols, got empty results, and silently zeroed a third of the first sample.

This is a small pull: 13 close series and 13 chains. The large option pull comes
after.

Merges into data/px_v2.json and data/strike_conv.json

Usage:  python3.12 study/spoor/prep.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio
import json
import pathlib
import statistics
import sys
from datetime import date

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.instruments import get_option_chain

H = pathlib.Path(SPOOR_HOME)
D = H / "data"


async def main():
    ev = {k: v for k, v in json.loads((H / "events_verified.json").read_text()).items()
          if not k.startswith("_")}
    px = json.loads((D / "ma_px_big.json").read_text())
    hb = json.loads((D / "hist_big.json").read_text())
    merged = {}
    for s in ev:
        if s in px:
            merged[s] = px[s]
        elif s in hb:
            merged[s] = hb[s]
    need_px = sorted(set(ev) - set(merged))
    conv = json.loads((D / "strike_conv.json").read_text())
    need_sk = sorted(s for s in ev if s not in conv)
    print(f"{len(ev)} events; need prices for {len(need_px)}: {' '.join(need_px)}")
    print(f"need strike grids for {len(need_sk)}: {' '.join(need_sk)}\n")
    if not need_px and not need_sk:
        print("nothing to do")
        return

    session = await fdj.get_session()

    if need_px:
        print("fetching daily closes from 2023-01-01 ...")
        got = await fdj.daily_closes(session, need_px, date(2023, 1, 1))
        for s, series in (got or {}).items():
            merged[s] = series if isinstance(series, dict) else dict(series)
            print(f"  {s:<7}{len(merged[s]):>6} closes")
        missing = [s for s in need_px if s not in merged]
        if missing:
            print(f"  NO PRICES: {' '.join(missing)}")
    (D / "px_v2.json").write_text(json.dumps(merged))
    print(f"\nwrote data/px_v2.json  ({len(merged)} names)")

    for s in need_sk:
        try:
            ch = await get_option_chain(session, s)
        except Exception as e:
            print(f"  {s}: {type(e).__name__}")
            continue
        ks = sorted({float(o.strike_price) for v in ch.values() for o in v})
        if len(ks) < 4:
            print(f"  {s}: only {len(ks)} strikes")
            continue
        diffs = [round(b - a, 4) for a, b in zip(ks, ks[1:]) if 0 < b - a < 1e4]
        step = statistics.mode(diffs) if diffs else None
        conv[s] = step
        print(f"  {s:<7}step {step}   {len(ks)} strikes  "
              f"{ks[0]:g} .. {ks[-1]:g}")
    (D / "strike_conv.json").write_text(json.dumps(conv, indent=0))
    print(f"\nwrote data/strike_conv.json  ({len(conv)} names)")
    still = [s for s in ev if s not in conv or conv.get(s) is None]
    if still:
        print(f"  STILL NO STRIKE GRID (will be skipped): {' '.join(still)}")


if __name__ == "__main__":
    asyncio.run(main())
