"""Draw for the signed 2x2: AMBUSH_UP, AMBUSH_DOWN and shared controls.

Controls serve BOTH segments, so adding the UP side costs only its own
positives. Price-matched to the pooled positives.

POSITIVE  a gap of +15..+120% (UP) or -15..-60% (DOWN) on a stock >= $5, with
          an 8-K that day WITHOUT item 2.02, an option strike grid, and not a
          split artifact. One per name, largest absolute gap.
CONTROL   random (name, date), no 8-K within 3 days, no >=10% move in
          [d-28, d+10], price-matched, one per name.

Writes signed_draw.json.

Usage:  python3.12 study/spoor/signed_draw.py [n_ctrl]
"""
import bisect, json, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
D = H / "data"
N_CTRL = int(sys.argv[1]) if len(sys.argv) > 1 else 300
PX_MIN, BACK, FWD = 5.0, 28, 10
SPLIT_N = (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40)
random.seed(33)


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


items, k8 = defaultdict(list), defaultdict(set)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
            items[(s, row[2])].append(str(row[1] or ""))
            k8[s].add(row[2])

ser = {}
for s, v in eq.items():
    if not step(s):
        continue
    d = sorted((k, (x[0] if isinstance(x, list) else x)) for k, x in v.items()
               if len(k) == 10 and (x[0] if isinstance(x, list) else x))
    if len(d) > 100:
        ser[s] = d

up, dn, big = [], [], defaultdict(set)
for s, rows in ser.items():
    for (a, c0), (b, c1) in zip(rows, rows[1:]):
        if c0 <= 0:
            continue
        g = (c1 / c0 - 1) * 100
        if abs(g) >= 10:
            big[s].add(b)
        if c0 < PX_MIN or is_split(c1 / c0):
            continue
        its = items.get((s, b))
        if not its or "2.02" in "|".join(its):
            continue
        rec = dict(sym=s, anchor=b, gap=round(g, 1), px=round(c0, 2))
        if 15 <= g <= 120:
            up.append(dict(grp="AMBUSH_UP", **rec))
        elif -60 <= g <= -15:
            dn.append(dict(grp="AMBUSH_DOWN", **rec))


def one_per_name(xs):
    best = {}
    for x in xs:
        if x["sym"] not in best or abs(x["gap"]) > abs(best[x["sym"]]["gap"]):
            best[x["sym"]] = x
    return sorted(best.values(), key=lambda x: x["sym"])


UP, DN = one_per_name(up), one_per_name(dn)
print(f"  AMBUSH_UP   {len(UP)} names  gap med {st.median([x['gap'] for x in UP]):+.1f}%"
      f"  px med ${st.median([x['px'] for x in UP]):.2f}")
print(f"  AMBUSH_DOWN {len(DN)} names  gap med {st.median([x['gap'] for x in DN]):+.1f}%"
      f"  px med ${st.median([x['px'] for x in DN]):.2f}")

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
by_px = sorted(cand, key=lambda t: t[2])
pxs = [t[2] for t in by_px]
targets = [x["px"] for x in UP + DN]
ctrl, taken = [], set()
i = 0
while len(ctrl) < N_CTRL and i < N_CTRL * 60:
    tgt = targets[i % len(targets)]
    i += 1
    j = bisect.bisect_left(pxs, tgt)
    for off in range(0, 8000):
        hit = False
        for q in (j - off, j + off):
            if 0 <= q < len(by_px):
                s, d, c = by_px[q]
                if s in taken:
                    continue
                taken.add(s)
                ctrl.append(dict(grp="CTRL", sym=s, anchor=d, gap=0.0,
                                 px=round(c, 2)))
                hit = True
                break
        if hit:
            break
print(f"  CTRL        {len(ctrl)} names  px med ${st.median([x['px'] for x in ctrl]):.2f}"
      f"   (positives med ${st.median(targets):.2f})")

out = UP + DN + ctrl
(H / "signed_draw.json").write_text(json.dumps(out, indent=0))
print(f"\n  wrote signed_draw.json  -  {len(out)} windows")
