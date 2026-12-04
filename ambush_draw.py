"""Build the incremental draw: every remaining AMBUSH-DOWN event plus enough
controls to pin the false-positive rate.

Why both. With 121 positives and the existing 65 controls the projected CI on
LR+ still contains 1, because the control false-positive rate rests on THREE
observations. Positives fix the recall term; only controls fix the other half.

POSITIVE  down gap of -15% to -60%, stock >= $5, an 8-K that day WITHOUT item
          2.02 (so not earnings), option strike grid, not a split artifact.
          One per name, worst gap. Supply ceiling is 121 names / 158 events -
          this is the whole population, not a sample.
CONTROL   random (name, date), no 8-K within 3 days, no >=10% move in
          [d-28, d+10], price-matched to the positives, one per name. Same
          definition as the existing 65 so the two batches pool.

Already-collected (sym, anchor) pairs are excluded; collect_down2.py skips them
anyway but the counts should be honest.

Writes ambush_draw.json.

Usage:  python3.12 study/spoor/ambush_draw.py [n_ctrl]
"""
import bisect, csv, json, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
D = H / "data"
N_CTRL = int(sys.argv[1]) if len(sys.argv) > 1 else 235
GAP_HI, GAP_LO, PX_MIN = -15.0, -60.0, 5.0
BACK, FWD = 28, 10
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)
random.seed(21)


def is_split(r):
    return any(abs(r - 1.0 / n) <= 0.02 * (1.0 / n) for n in SPLIT_N)


eq = json.loads((D / "equity_daily.json").read_text())
fil = json.loads((D / "filings.json").read_text())
conv = json.loads((D / "strike_conv.json").read_text())


def grid(s):
    c = conv.get(s)
    if c is None:
        return False
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


items, k8 = defaultdict(list), defaultdict(set)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
            items[(s, row[2])].append(str(row[1] or ""))
            k8[s].add(row[2])

have = set()
for r in csv.DictReader(open(H / "panel_down2.csv")):
    have.add((r["sym"], r["anchor"]))
print(f"  already collected: {len(have)} windows")

ser = {}
for s, v in eq.items():
    if not grid(s):
        continue
    d = sorted((k, (x[0] if isinstance(x, list) else x)) for k, x in v.items()
               if len(k) == 10 and (x[0] if isinstance(x, list) else x))
    if len(d) > 100:
        ser[s] = d

pos, big = [], defaultdict(set)
for s, rows in ser.items():
    for (a, c0), (b, c1) in zip(rows, rows[1:]):
        if c0 <= 0:
            continue
        g = (c1 / c0 - 1) * 100
        if abs(g) >= 10:
            big[s].add(b)
        if not (GAP_LO <= g <= GAP_HI) or c0 < PX_MIN or is_split(c1 / c0):
            continue
        its = items.get((s, b))
        if not its or "2.02" in "|".join(its):
            continue
        pos.append(dict(grp="DOWN", sym=s, anchor=b, gap=round(g, 1),
                        px=round(c0, 2)))

best = {}
for p in pos:
    if p["sym"] not in best or p["gap"] < best[p["sym"]]["gap"]:
        best[p["sym"]] = p
allpos = sorted(best.values(), key=lambda p: p["sym"])
new_pos = [p for p in allpos if (p["sym"], p["anchor"]) not in have]
print(f"  AMBUSH-DOWN population: {len(pos)} events / {len(allpos)} names")
print(f"    already in panel: {len(allpos)-len(new_pos)}   NEW to collect: "
      f"{len(new_pos)}")
gl = sorted(p["gap"] for p in allpos)
print(f"    gap med {st.median(gl):.1f}%   worst {min(gl):.1f}%")

# controls, same rule as the existing batch
used_names = {r["sym"] for r in csv.DictReader(open(H / "panel_down2.csv"))
              if r["grp"] == "CTRL"}
cand = []
for s, rows in ser.items():
    for d, c in rows:
        if c < PX_MIN:
            continue
        dd = date.fromisoformat(d)
        if any(abs((dd - date.fromisoformat(x)).days) <= 3 for x in k8.get(s, ())):
            continue
        if any(-FWD <= (date.fromisoformat(x) - dd).days <= BACK
               for x in big.get(s, ())):
            continue
        cand.append((s, d, c))
print(f"  control candidates: {len(cand):,}")

by_px = sorted(cand, key=lambda t: t[2])
pxs = [t[2] for t in by_px]
ctrl, taken = [], set(used_names)
targets = [p["px"] for p in allpos]
i = 0
while len(ctrl) < N_CTRL and i < N_CTRL * 40:
    tgt = targets[i % len(targets)]
    i += 1
    j = bisect.bisect_left(pxs, tgt)
    for off in range(0, 6000):
        done = False
        for q in (j - off, j + off):
            if 0 <= q < len(by_px):
                s, d, c = by_px[q]
                if s in taken or (s, d) in have:
                    continue
                taken.add(s)
                ctrl.append(dict(grp="CTRL", sym=s, anchor=d, gap=0.0,
                                 px=round(c, 2)))
                done = True
                break
        if done:
            break
print(f"  controls drawn: {len(ctrl)}  (existing {len(used_names)} names kept)")
cl = sorted(c["px"] for c in ctrl)
if cl:
    print(f"    price med ${st.median(cl):.2f}   positives med "
          f"${st.median(targets):.2f}")

out = new_pos + ctrl
(H / "ambush_draw.json").write_text(json.dumps(out, indent=0))
print(f"\n  wrote ambush_draw.json  -  {len(out)} NEW windows "
      f"({len(new_pos)} DOWN, {len(ctrl)} CTRL)")
