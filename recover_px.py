"""Step 1 of the recovery: daily closes for the 18 events with no price series.

39 of 123 verified events produced no panel rows. The gate audit found this is
the dominant loss - bigger than the 8/100 activity gate - and that it includes
the most liquid deals in the sample: EA, WBD, Kellanova, Hologic, Exact
Sciences, Discover, Ansys, Marathon Oil. They are missing because
hist_big.json is a recent snapshot that does not reach back to their
announcement dates, not because they lack options.

THE OPEN QUESTION this answers: most of these names are now DELISTED, the deal
having closed. If DXFeed does not serve historical equity candles for a
delisted ticker, that group is unrecoverable and the recovery is small. If it
does, the tested sample grows from 47 toward 65.

Needs history back to (event date - 364 - 40) so the control window is covered.
Fetches from 2022-01-01 to be safe and MERGES into px_v2.json - never
overwrites, other names depend on that file.

Usage:  python3.12 study/spoor/recover_px.py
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
import sys
from datetime import date, timedelta

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
NEED = ["EA", "WBD", "K", "DAY", "VRNT", "HOLX", "EXAS", "CWAN",
        "DFS", "ANSS", "MRO", "USM", "BGC", "SQNS", "TULP", "XOS",
        "CIRC", "APUS"]
START = date(2022, 1, 1)


async def main():
    ev = json.loads((H / "events_final.json").read_text())
    s = await fdj.get_session()
    print(f"fetching daily closes for {len(NEED)} names from {START} ...\n")
    got = await fdj.daily_closes(s, NEED, START) or {}

    px = json.loads((D / "px_v2.json").read_text())
    print(f"  {'sym':<7}{'event':<12}{'closes':>8}{'earliest':>12}{'latest':>12}"
          f"{'covers ctrl?':>14}")
    print("  " + "-" * 65)
    ok = []
    for sym in NEED:
        ser = got.get(sym)
        if not ser:
            print(f"  {sym:<7}{ev[sym]['date']:<12}{'-':>8}"
                  f"{'DELISTED / NOT SERVED':>38}")
            continue
        ser = ser if isinstance(ser, dict) else dict(ser)
        # daily_closes may key by datetime.date; the rest of the pipeline
        # keys every price series by ISO string
        ser = {(k.isoformat() if hasattr(k, "isoformat") else str(k)): float(v)
               for k, v in ser.items()}
        ser = {(k.isoformat() if hasattr(k, "isoformat") else str(k)): float(v)
               for k, v in ser.items()}
        ks = sorted(ser)
        need_back = (date.fromisoformat(ev[sym]["date"])
                     - timedelta(days=364 + 40)).isoformat()
        covers = any(k <= need_back for k in ks)
        if covers:
            ok.append(sym)
        print(f"  {sym:<7}{ev[sym]['date']:<12}{len(ser):>8}{ks[0]:>12}{ks[-1]:>12}"
              f"{('yes' if covers else 'NO'):>14}")
        px.setdefault(sym, {}).update({k: v for k, v in ser.items()})

    (D / "px_v2.json").write_text(json.dumps(px))
    print(f"\n  merged into data/px_v2.json  ({len(px)} names total)")
    print(f"  recovered with full control coverage: {len(ok)} / {len(NEED)}")
    print(f"    {' '.join(ok)}")
    bad = [s for s in NEED if s not in ok]
    if bad:
        print(f"  still unusable: {' '.join(bad)}")


if __name__ == "__main__":
    asyncio.run(main())
