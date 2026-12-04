"""Regenerate broad_gaps.json at a lower threshold, from stored closes.

The user, 2026-11-06: "I agree, it may exist at 5%."

The >=10% threshold was inherited from the early work, where a move had to be
big enough that a cheap OTM put would pay. That is a TRADING constraint, not a
DETECTION one, and it has been costing the sample. Measured over 572,275
sessions (measured-base-rate):

    down >= 10%   0.54% of sessions
    down >=  5%   3.21%   -> 6x more events
    down >=  3%   8.60%   -> 16x more events

At ~10 usable AMBUSH_UP cases a month the 410-per-arm sample needed to detect
AUC 0.55 is 41 months away. At >=5% it is about 7.

No network: broad_gaps.py re-pulls 3,449 names, but the closes are already in
broad_daily.json, so this rescans them. Keeps broad_gaps.py's split guard and
its +/-120% bound.

Usage:  python3.12 rescan_gaps.py [gap_pct] [out.json]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
# strip flags before reading positionals, or "--write" is taken as a filename
# and the real file is never touched (happened 2026-11-06)
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
GAPP = float(ARGS[0]) if ARGS else 5.0
OUT = H / (ARGS[1] if len(ARGS) > 1 else "broad_gaps.json")
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)


def is_split(r):
    return (any(abs(r - 1.0 / n) <= 0.02 * (1.0 / n) for n in SPLIT_N)
            or any(abs(r - n) <= 0.02 * n for n in SPLIT_N))


px = json.loads((H / "broad_daily.json").read_text())
old = json.loads((H / "broad_gaps.json").read_text())
cut = min(x["anchor"] for x in old) if old else "2026-08-15"
PX_MIN = 15.0

ev = []
for sym, ser in px.items():
    ds = sorted(d for d in ser if ser.get(d))
    for a, b in zip(ds, ds[1:]):
        if b < cut:
            continue
        p0, p1 = ser[a], ser[b]
        if not p0 or not p1 or p0 < PX_MIN:
            continue
        r = p1 / p0
        g = (r - 1) * 100
        if abs(g) < GAPP or abs(g) > 120 or is_split(r):
            continue
        ev.append(dict(sym=sym, anchor=b, gap=round(g, 1), px=round(p0, 2)))

ev.sort(key=lambda x: (x["anchor"], x["sym"]))
dn = sum(1 for x in ev if x["gap"] < 0)
print("  rescanned stored closes at >= %.0f%% since %s" % (GAPP, cut))
print("    previous file: %d events" % len(old))
print("    new:           %d events  (%d down / %d up)  = %.1fx"
      % (len(ev), dn, len(ev) - dn, len(ev) / max(len(old), 1)))
import statistics as st
print("    median |gap|:  %.1f%%   (was %.1f%%)"
      % (st.median([abs(x["gap"]) for x in ev]),
         st.median([abs(x["gap"]) for x in old]) if old else 0))
by = defaultdict(int)
for x in ev:
    by[x["sym"]] += 1
print("    %d distinct names, max %d events for one name" % (len(by), max(by.values())))
if "--write" in sys.argv:
    bak = H / "broad_gaps_10pct.json"
    if old and not bak.exists():
        bak.write_text(json.dumps(old, indent=0))
        print("\n    backed up the 10%% file to %s" % bak.name)
    OUT.write_text(json.dumps(ev, indent=0))
    print("    wrote %s" % OUT.name)
else:
    print("\n    dry run - pass --write to replace broad_gaps.json")
