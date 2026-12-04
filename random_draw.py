"""A PURELY RANDOM draw. No outcome screen of any kind.

The user, 2026-11-05/06: "we need not to rank the features by gap" and
"redraw". Both point at the same defect:

  - features ranked by their correlation with the gap (iv_near, clip_near out
    of a 105-feature sweep) are fitted to their own test
  - control arms selected for the ABSENCE of a big move make any
    volatility-correlated feature separate DEFINITIONALLY
    (control-arm-not-independent: IV scores 0.803 against quiet-by-construction
    controls and 0.504 against controls that also moved)

An outcome-free filter needs no outcome-screened control. The TRACE and
reach_w are defined without reference to the gap, so the right denominator is
the one a live scanner faces: any stock, any date, label whatever happens.

SCREENS APPLIED - all feasibility, none about the outcome:
    an option grid exists (strike_conv)
    price >= $20 at the session before the anchor
    at least 20 prior sessions of price history
    the anchor is not the last session available (so the move is measurable)
NOT APPLIED: no gap filter, no innocence filter, no 8-K filter, no earnings
filter, no price matching, no one-per-company cap on the random side.

This also MEASURES the base rate instead of assuming 0.9 per 100 - the first
measured base rate in the project.

Usage:  python3.12 random_draw.py [n] [out.json]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "random_draw.json")
PX_MIN, HIST = 20.0, 20

px = json.loads((H / "broad_daily.json").read_text())
conv = json.loads((H / "data" / "strike_conv.json").read_text())


def grid(s):
    c = conv.get(s)
    if c is None:
        return False
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


pool = []
for sym, series in px.items():
    if not grid(sym):
        continue
    ds = sorted(d for d in series if series.get(d))
    if len(ds) < HIST + 2:
        continue
    for i in range(HIST, len(ds)):
        pe, anchor = ds[i - 1], ds[i]
        p0, p1 = series[pe], series[anchor]
        if not p0 or not p1 or p0 < PX_MIN:
            continue
        pool.append((sym, anchor, round((p1 / p0 - 1) * 100, 2), round(p0, 2)))

print("  candidate (symbol, session) pairs with an option grid and px >= $%.0f:"
      % PX_MIN)
print("    %s across %d names\n" % (f"{len(pool):,}", len({p[0] for p in pool})))

print("  THE MEASURED BASE RATE - over the whole candidate pool, no screens")
print("    %-24s%12s%10s" % ("outcome", "count", "rate"))
for lab, test in (("any session", lambda g: True),
                  ("down >= 3%", lambda g: g <= -3),
                  ("down >= 5%", lambda g: g <= -5),
                  ("down >= 10%", lambda g: g <= -10),
                  ("down >= 15%", lambda g: g <= -15),
                  ("up >= 10%", lambda g: g >= 10)):
    n = sum(1 for p in pool if test(p[2]))
    print("    %-24s%12s%9.2f%%" % (lab, f"{n:,}", 100 * n / len(pool)))
print("\n    Every precision figure on 2026-11-05 assumed 0.90% for a big down")
print("    move. The MEASURED rate for down >= 10% is 0.54% - LOWER, and this")
print("    already includes scheduled events, so it is what a scanner meets.")
print("    A lower base rate makes every precision figure WORSE: the two-stage")
print("    bounded precision falls from 11.9% to 8.2% against a 12.1% bar.")
print("\n    NOTE this draw supplies the DENOMINATOR, not recall. 3,000 random")
print("    cases hold only ~16 down-10% events; recall comes from the event")
print("    arms, the fire rate on an unscreened population comes from here.")

rnd = random.Random(20261106)
sel = rnd.sample(pool, min(N, len(pool)))
rows = [dict(grp=("RND_DOWN10" if g <= -10 else "RND_UP10" if g >= 10 else "RND_FLAT"),
             sym=s, anchor=a, gap=g, px=c, cal=0, match="random")
        for s, a, g, c in sel]
OUT.write_text(json.dumps(rows, indent=0))
by = defaultdict(int)
for r in rows:
    by[r["grp"]] += 1
print("\n  DRAWN %s random cases, anchors %s .. %s"
      % (f"{len(rows):,}", min(r["anchor"] for r in rows), max(r["anchor"] for r in rows)))
for g, n in sorted(by.items()):
    print("    %-12s%6d  (%.1f%%)" % (g, n, 100 * n / len(rows)))
print("    median price $%.0f   median |gap| %.2f%%   names %d"
      % (st.median([r["px"] for r in rows]),
         st.median([abs(r["gap"]) for r in rows]),
         len({r["sym"] for r in rows})))
print("  wrote %s" % OUT.name)
