"""50-100 events that MATERIALIZED IN DOLLARS on the put side, plus random
controls. The sample the put-ladder question actually needs.

Why a new sample. panel_mine_puts.csv POS is an UP-GAP set: earnings positives
median +19.4% with ZERO moves below -5%, "other" median +22.3% with zero, and
only 4 of 76 mergers down at all. events_any.json was built from positive gaps,
because Spoor's premise was informed buying before takeovers. The put panel was
collected on the SAME windows just to get a call/put ratio. A PUT ladder before
an UP move is noise by construction, so that pool cannot test the put ladder -
and the 2026-10-31 result computed on it is void.

POSITIVE  a down gap of at least GAP% on a stock at or above $5, with an 8-K
          filed that day so an event is confirmed, and an option strike grid.
CONTROL   a random (name, date) in the same universe with no 8-K and no large
          move in [d-BACK, d+FWD], drawn to match the positives on PRICE.

Writes down_draw.json. Collection is put daily candles for these anchors.

Usage:  python3.12 study/spoor/down_sample.py [n_each] [gap_pct]
"""
import json, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
D = H / "data"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
GAP = float(sys.argv[2]) if len(sys.argv) > 2 else -15.0
GAP_FLOOR = -60.0     # below this it is almost always a data artifact
# equity_daily.json carries RAW SPLIT JUMPS for some names - the adjustment is
# NOT applied consistently. KLAC -89.4% from $2,410 is a 10:1 split, CTAS
# -74.9% from $819 is 4:1, CRVL -66.8% from $346 is 3:1, and the deep tail is
# full of reverse splits (NKTR, DNA, SBET, FUBO). A down-gap scan picks all of
# them up as crashes. Reject any gap sitting on a standard split ratio.
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)


def is_split(ratio):
    return any(abs(ratio - 1.0 / n) <= 0.02 / n * n * 0.02 + 0.02 * (1.0 / n)
               for n in SPLIT_N)
BACK, FWD = 28, 10
PX_MIN = 5.0
random.seed(9)

eq = json.loads((D / "equity_daily.json").read_text())
fil = json.loads((D / "filings.json").read_text())
grid = json.loads((D / "strike_conv.json").read_text())


def has_grid(s):
    c = grid.get(s)
    if c is None:
        return False
    if isinstance(c, dict):
        return bool(c.get("step"))
    try:
        return float(c) > 0
    except (TypeError, ValueError):
        return False


ev = defaultdict(set)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
            ev[s].add(row[2])

ser = {}
for s, v in eq.items():
    ser[s] = sorted((k, (x[0] if isinstance(x, list) else x))
                    for k, x in v.items()
                    if len(k) == 10 and (x[0] if isinstance(x, list) else x))

pos, big = [], defaultdict(set)
for s, rows in ser.items():
    for (d0, c0), (d1, c1) in zip(rows, rows[1:]):
        if c0 <= 0:
            continue
        g = (c1 / c0 - 1) * 100
        if abs(g) >= 10:
            big[s].add(d1)
        if (GAP_FLOOR <= g <= GAP and c0 >= PX_MIN and d1 in ev.get(s, ())
                and has_grid(s) and not is_split(c1 / c0)):
            pos.append(dict(sym=s, anchor=d1, gap=round(g, 1), px=round(c0, 2)))

print(f"  candidate POSITIVES ({GAP_FLOOR:.0f}% <= gap <= {GAP:.0f}%, "
      f"px>=${PX_MIN:.0f}, 8-K that day, strike grid, not a split ratio): "
      f"{len(pos)}  over {len({p['sym'] for p in pos})} names")

# One per name so a single name cannot dominate, then a RANDOM sample rather
# than the deepest. Taking the worst 100 pushed the median to -31.6% with
# nothing milder than -26%, while GOOG and INTC were -12.5% and -25.6% - the
# band this is meant to speak to. Random keeps the real gap distribution.
best = {}
for p in pos:
    if p["sym"] not in best or random.random() < 0.5:
        best[p["sym"]] = p
pool = sorted(best.values(), key=lambda p: (p["sym"], p["anchor"]))
random.shuffle(pool)
pos = pool[:N]
print(f"  one per name, random sample of {len(pool)}: {len(pos)} positives")
gl = [p["gap"] for p in pos]
pl = sorted(p["px"] for p in pos)
print(f"    gap  med {st.median(gl):.1f}%  worst {min(gl):.1f}%  mildest {max(gl):.1f}%")
print(f"    price q1 {pl[len(pl)//4]:.2f}  med {st.median(pl):.2f}  q3 {pl[3*len(pl)//4]:.2f}")

# controls: same universe, no event, price-matched to the positives
cand = []
for s, rows in ser.items():
    if not has_grid(s):
        continue
    for d, c in rows:
        if c < PX_MIN:
            continue
        dd = date.fromisoformat(d)
        if any(abs((dd - date.fromisoformat(x)).days) <= 3 for x in ev.get(s, ())
               if abs((dd - date.fromisoformat(x)).days) <= 3):
            continue
        if any(-FWD <= (date.fromisoformat(x) - dd).days <= BACK for x in big.get(s, ())):
            continue
        cand.append((s, d, c))
print(f"  control candidates (no 8-K within 3d, no >=10% move in "
      f"[d-{BACK},d+{FWD}]): {len(cand)}")

# price-match: for each positive, nearest-price control from a DIFFERENT draw
by_px = sorted(cand, key=lambda t: t[2])
ctrl, used = [], set()
import bisect
pxs = [t[2] for t in by_px]
for p in pos:
    i = bisect.bisect_left(pxs, p["px"])
    for off in range(0, 4000):
        for j in (i - off, i + off):
            if 0 <= j < len(by_px):
                s, d, c = by_px[j]
                if (s, d) in used or s in {x["sym"] for x in ctrl}:
                    continue
                used.add((s, d))
                ctrl.append(dict(sym=s, anchor=d, gap=0.0, px=round(c, 2)))
                break
        else:
            continue
        break
print(f"  controls drawn: {len(ctrl)}  over {len({c['sym'] for c in ctrl})} names")
cl = sorted(c["px"] for c in ctrl)
if cl:
    print(f"    price q1 {cl[len(cl)//4]:.2f}  med {st.median(cl):.2f}  q3 {cl[3*len(cl)//4]:.2f}")
    print(f"    price ratio POS/CTRL median "
          f"{st.median(pl)/st.median(cl):.2f}")

out = [dict(grp="DOWN", **p) for p in pos] + [dict(grp="CTRL", **c) for c in ctrl]
(H / "down_draw.json").write_text(json.dumps(out, indent=0))
print(f"\n  wrote down_draw.json  -  {len(out)} windows to collect")
