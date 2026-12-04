"""Draw a LARGE innocent arm. The bottleneck is no longer events.

The user approved this after the two-stage result: at the p85 gate the filter
fires on 19% of DOWN events and 0 of 258 innocent windows. If that zero is real
precision is 59%; at the rule-of-three upper bound (1.16%) it is 11.9%, and
break-even is 12.1%. 258 controls cannot tell those apart.

Every earlier dead end was limited by EVENT frequency - 0.9 big unscheduled
moves per 100 windows, so more events means waiting years. This limit is
different: innocent windows are free. Any stock, any date, nothing happening.

INNOCENCE, the ambush_draw rule, applied strictly:
    no big move (>=10%) anywhere in the 28 sessions before or 10 after
    no 8-K within +-3 days          (where filings are known)
    not within 4 days of earnings   (earn_cal.json, 751 of 924 names covered)
    price >= $15
MULTIPLE windows per company are allowed - with only ~1,200 names, one each
cannot reach thousands - but separated by >= SEP sessions so they share no
data and no overlapping pre-event window.

Writes innocent_draw.json for collect_signed.py.

Usage:  python3.12 innocent_draw.py [n_target] [out.json]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, random, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
OUT = H / (sys.argv[2] if len(sys.argv) > 2 else "innocent_draw.json")
BACK, FWD, SEP = 28, 10, 45
PX_MIN, EARN_PAD = 15.0, 4

px = json.loads((H / "broad_daily.json").read_text())
eqd = json.loads((D / "equity_daily.json").read_text())
fil = json.loads((D / "filings.json").read_text())
cal = json.loads((D / "earn_cal.json").read_text())
conv = json.loads((D / "strike_conv.json").read_text())

k8 = defaultdict(set)
for s, rr in fil.items():
    if isinstance(rr, list):
        for row in rr:
            if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
                k8[s].add(row[2])
earn = {}
for s, v in cal.items():
    if isinstance(v, dict) and v.get("ev"):
        earn[s] = sorted({d for d, _ in v["ev"] if d})


def has_grid(s):
    c = conv.get(s)
    if c is None:
        return False
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


def near_earn(s, d):
    ds = earn.get(s)
    if not ds:
        return False
    a = date.fromisoformat(d)
    for x in ds:
        try:
            if abs((date.fromisoformat(x) - a).days) <= EARN_PAD:
                return True
        except ValueError:
            pass
    return False


# already-used windows, so the innocent arm never reuses an event or an
# existing control
used = set()
import csv
for f in ("panel_signed.csv",):
    p = H / f
    if p.exists():
        for r in csv.DictReader(open(p)):
            used.add((r["sym"], r["anchor"]))

cands = defaultdict(list)
scanned = 0
for sym, series in px.items():
    if not has_grid(sym) or sym not in eqd:
        continue
    ds = sorted(d for d in series if series.get(d))
    if len(ds) < BACK + FWD + 5:
        continue
    big = set()
    for a, b in zip(ds, ds[1:]):
        if series[a] and series[a] > 0 and abs(series[b] / series[a] - 1) >= 0.10:
            big.add(b)
    k8s = k8.get(sym, set())
    for i, d in enumerate(ds):
        scanned += 1
        c = series[d]
        if not c or c < PX_MIN or (sym, d) in used:
            continue
        if i < BACK or i + FWD >= len(ds):
            continue
        if any(ds[j] in big for j in range(i - BACK, i + FWD + 1)):
            continue
        dd = date.fromisoformat(d)
        if any(abs((dd - date.fromisoformat(x)).days) <= 3 for x in k8s):
            continue
        if near_earn(sym, d):
            continue
        cands[sym].append((d, round(c, 2)))

tot = sum(len(v) for v in cands.values())
print("  scanned %s stock-sessions across %d names with an option grid"
      % (f"{scanned:,}", sum(1 for s in px if has_grid(s) and s in eqd)))
print("  innocent candidates: %s across %d names" % (f"{tot:,}", len(cands)))

rnd = random.Random(2026)
out, names = [], sorted(cands)
rnd.shuffle(names)
# round-robin so no single name dominates, SEP sessions apart within a name
picked = defaultdict(list)
ri = 0
while len(out) < TARGET and ri < 60:
    added = 0
    for sym in names:
        if len(out) >= TARGET:
            break
        opts = cands[sym]
        rnd.shuffle(opts)
        for d, c in opts:
            a = date.fromisoformat(d)
            if any(abs((a - date.fromisoformat(x)).days) < SEP for x in picked[sym]):
                continue
            picked[sym].append(d)
            out.append(dict(grp="CTRL_BIG", sym=sym, anchor=d, gap=0.0, px=c))
            added += 1
            break
    if added == 0:
        break
    ri += 1

per = defaultdict(int)
for o in out:
    per[o["sym"]] += 1
OUT.write_text(json.dumps(out, indent=0))
print("\n  drew %s innocent windows across %d names (%.1f per name, max %d)"
      % (f"{len(out):,}", len(per), len(out) / max(len(per), 1), max(per.values())))
print("  anchors %s .. %s" % (min(o["anchor"] for o in out), max(o["anchor"] for o in out)))
print("  median price $%.2f" % sorted(o["px"] for o in out)[len(out) // 2])
print("  wrote %s" % OUT.name)
