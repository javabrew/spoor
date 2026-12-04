"""Build the THEMED draw: non-earnings, company-specific gapped events.

The user's method: select gapped events with hindsight, go name by name, label
by theme, then mine with the hindsight removed - and critically, NEVER POOL THE
THEMES. An M&A leak, an FDA letter and a guidance cut leave different
footprints; averaging them destroys all three, which is what happened to the
193 high-conviction trades today.

Half of all gapped events have NO 8-K at all - sympathy moves, sector rotation,
squeezes. No announcement means no information event means no insider. Dropping
them purifies the pool 2x before any signal work.

THEME from 8-K items filed within -3/+1 sessions of the gap:
  DEAL      1.01 material definitive agreement, 2.01 completed acquisition
  MATERIAL  8.01 other material events (FDA, litigation, guidance)
  OFFICER   5.02 departure/appointment of directors or officers
  REGFD     7.01
Earnings (2.02) excluded - that segment is exhausted.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib
from collections import defaultdict, Counter
H = pathlib.Path(SPOOR_HOME)
fl = json.loads((H / "data" / "filings.json").read_text())
px = json.loads((H / "broad_daily.json").read_text())
conv = json.loads((H / "data" / "strike_conv.json").read_text())
opt = set(conv)
sess = sorted({d for v in px.values() for d in v}); idx = {d: i for i, d in enumerate(sess)}
byname = defaultdict(list)
for s, rows in fl.items():
    for r in rows:
        if len(r) > 2 and r[0] == "8-K": byname[s].append((r[2], r[1] or ""))

draw = []
for sym, p in px.items():
    if sym not in opt or sym not in fl: continue
    for d in sorted(p):
        i = idx.get(d)
        if i is None or i < 30 or d < "2023-01-01": continue
        pv = sess[i - 1]
        if pv not in p or p[pv] < 10: continue
        g = (p[d] / p[pv] - 1) * 100
        if abs(g) < 10: continue
        span = {sess[j] for j in range(max(0, i - 3), min(len(sess), i + 2))}
        items = set()
        for fd, it in byname.get(sym, []):
            if fd in span:
                for x in it.split(","):
                    if x.strip(): items.add(x.strip())
        if not items or "2.02" in items: continue          # no filing, or earnings
        if "1.01" in items or "2.01" in items: th = "DEAL"
        elif "8.01" in items: th = "MATERIAL"
        elif "5.02" in items: th = "OFFICER"
        elif "7.01" in items: th = "REGFD"
        else: continue
        draw.append(dict(grp=th + ("_UP" if g > 0 else "_DOWN"), theme=th,
                         sym=sym, anchor=d, gap=round(g, 2), px=round(p[pv], 2)))
# one per (name, theme, year) so a single saga does not dominate
seen = set(); keep = []
for t in sorted(draw, key=lambda t: -abs(t["gap"])):
    k = (t["sym"], t["theme"], t["anchor"][:4])
    if k in seen: continue
    seen.add(k); keep.append(t)
c = Counter(t["theme"] for t in keep); d_ = Counter(t["grp"] for t in keep)
print("  raw themed gapped events: %d   after one-per-(name,theme,year): %d"
      % (len(draw), len(keep)))
print("  names: %d   years: %s" % (len({t["sym"] for t in keep}),
      " ".join(sorted({t["anchor"][:4] for t in keep}))))
print()
for th in ("DEAL", "MATERIAL", "OFFICER", "REGFD"):
    print("    %-10s%5d   (%d down / %d up)" % (th, c[th], d_[th+"_DOWN"], d_[th+"_UP"]))
print("    %-10s%5d" % ("TOTAL", len(keep)))
print("\n  estimated collection: %.1f h at 17 s/case" % (len(keep)*17/3600))
json.dump(keep, open(H / "theme_draw.json", "w"))
print("  wrote theme_draw.json")
