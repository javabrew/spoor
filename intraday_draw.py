"""Draw for the INTRADAY directional test: AMBUSH_UP vs AMBUSH_DOWN, 1h bars.

No controls. The directional test is event-vs-EVENT - given a big move
happened, can the intraday tape predict the SIGN? Controls answer "is something
coming", which IV already does better and for free.

Window is bounded by 1h retention (~9 months, verified 2026-10-31: anchors back
to 2026-02 return 1h bars WITH bid_volume/ask_volume; 5m only reaches ~3
months). Anything older cannot be recovered, ever.

Writes intraday_draw.json.

Usage:  python3.12 study/spoor/intraday_draw.py [cutoff]
"""
import json, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
CUT = sys.argv[1] if len(sys.argv) > 1 else "2026-02-01"
PX_MIN = 5.0
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)


def is_split(r):
    return (any(abs(r - 1.0 / n) <= 0.02 * (1.0 / n) for n in SPLIT_N)
            or any(abs(r - n) <= 0.02 * n for n in SPLIT_N))


eq = json.loads((D / "equity_daily.json").read_text())
fil = json.loads((D / "filings.json").read_text())
conv = json.loads((D / "strike_conv.json").read_text())


def step(s):
    c = conv.get(s)
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) if v else None
    except (TypeError, ValueError):
        return None


items = defaultdict(list)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
            items[(s, row[2])].append(str(row[1] or ""))

out = []
for s, v in eq.items():
    if not step(s):
        continue
    rows = sorted((k, (x[0] if isinstance(x, list) else x)) for k, x in v.items()
                  if len(k) == 10 and (x[0] if isinstance(x, list) else x))
    for (a, c0), (b, c1) in zip(rows, rows[1:]):
        if c0 < PX_MIN or c0 <= 0 or b < CUT:
            continue
        g = (c1 / c0 - 1) * 100
        its = items.get((s, b))
        if not its or "2.02" in "|".join(its) or is_split(c1 / c0):
            continue
        if 15 <= g <= 120:
            grp = "AMBUSH_UP"
        elif -60 <= g <= -15:
            grp = "AMBUSH_DOWN"
        else:
            continue
        out.append(dict(grp=grp, sym=s, anchor=b, gap=round(g, 1),
                        px=round(c0, 2), step=step(s)))

for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
    sel = [x for x in out if x["grp"] == g]
    print(f"  {g:<12} {len(sel):>3} events  {len({x['sym'] for x in sel}):>3} names"
          f"  gap med {st.median([x['gap'] for x in sel]):+.1f}%"
          f"  px med ${st.median([x['px'] for x in sel]):.2f}")
(H / "intraday_draw.json").write_text(json.dumps(out, indent=0))
print(f"\n  wrote intraday_draw.json  -  {len(out)} windows (no controls needed)")
