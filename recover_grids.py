"""Step 2 of the recovery: strike grids for the events that have prices but no grid.

Step 1 failed completely: DXFeed equity history begins 2022-12-29 no matter what
start date is requested, and serves NOTHING for a delisted ticker. So the 12
large closed deals (EA, WBD, K, DAY, VRNT, HOLX, EXAS, CWAN, DFS, ANSS, MRO,
USM) are permanently unrecoverable, as are 6 still-listed names whose 2023
events need history further back than the feed holds.

What is left are 21 names that have adequate price coverage and are missing only
a strike grid, either because prep.py never attempted them (it read
events_verified.json, which is 52 of the 123) or because the chain lookup
returned too few strikes.

THE STEP IS LEARNED FROM THE LIVE CHAIN, NEVER GUESSED. Guessing it requested
symbols that do not exist, returned empty, and read as "no activity" - the bug
that silently zeroed a third of the first sample. A name whose chain will not
yield a step stays skipped.

Merges into data/strike_conv.json - never overwrites a good existing entry.

Usage:  python3.12 study/spoor/recover_grids.py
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

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.instruments import get_option_chain

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
NEED = ["BATL", "AIRI", "LSTA", "HSCS", "JTAI", "SONM", "PED", "MHLA",
        "BNKK", "PTHS", "CRBD", "SMTI", "BOW", "FNWD", "EFSI", "NATH", "DDS"]


async def main():
    conv = json.loads((D / "strike_conv.json").read_text())
    s = await fdj.get_session()
    print(f"learning strike grids for {len(NEED)} names\n")
    print(f"  {'sym':<7}{'step':>8}{'strikes':>9}{'range':>22}   note")
    print("  " + "-" * 62)
    got = []
    for sym in NEED:
        try:
            ch = await get_option_chain(s, sym)
        except Exception as e:
            print(f"  {sym:<7}{'-':>8}{'-':>9}{'':>22}   {type(e).__name__}"
                  f" - no live chain")
            continue
        ks = sorted({float(o.strike_price) for v in ch.values() for o in v})
        if len(ks) < 4:
            print(f"  {sym:<7}{'-':>8}{len(ks):>9}{'':>22}   too few strikes")
            continue
        diffs = [round(b - a, 4) for a, b in zip(ks, ks[1:]) if 0 < b - a < 1e4]
        try:
            step = statistics.mode(diffs) if diffs else None
        except statistics.StatisticsError:
            step = None
        if not step:
            print(f"  {sym:<7}{'-':>8}{len(ks):>9}{'':>22}   no modal spacing")
            continue
        conv[sym] = step
        got.append(sym)
        print(f"  {sym:<7}{step:>8g}{len(ks):>9}"
              f"{f'{ks[0]:g} .. {ks[-1]:g}':>22}")
    (D / "strike_conv.json").write_text(json.dumps(conv, indent=0))
    print(f"\n  wrote data/strike_conv.json  ({len(conv)} names)")
    print(f"  learned {len(got)} of {len(NEED)}: {' '.join(got)}")
    bad = [x for x in NEED if x not in got]
    if bad:
        print(f"  no grid, stay skipped: {' '.join(bad)}")


if __name__ == "__main__":
    asyncio.run(main())
