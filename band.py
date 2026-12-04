"""WHERE DOES FAR-OTM STOP WORKING? Realised return by strike distance.

The user: "far OTM is good. But maybe not way-to-far who knows". Measurable.
Every put PURCHASE before a gapped-down print, bucketed by how far out of the
money the strike was at entry, and by days to expiry - the two interact,
because the gap has to carry the strike home before the option dies.

Return = close on the first post-event session / close on the entry session.
DTE <= 1 at entry is dropped: expiry-day IV and prices from this feed are junk.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN" or r["side"] != "P": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        a=f(r["ask_volume"]), b=f(r["bid_volume"]), K=f(r["strike"]),
        spot=f(r["spot"]), dte=f(r["dte"]), c=f(r["close"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

BUY = []
for (sym, anch, con), days in CON.items():
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if not post: continue
    x1 = days[post[0]]["c"]
    for d in sorted(days):
        rr = days[d]
        if rr["half"] != "PRE" or rr["v"] <= 0 or rr["c"] <= 0: continue
        if rr["dte"] <= 1: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"] / tt < 0.65: continue      # bought at the offer
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue   # opened
        if not rr["spot"]: continue
        BUY.append(dict(case=(sym, anch), otm=(1 - rr["K"] / rr["spot"]) * 100,
            dte=rr["dte"], entry=rr["c"], ret=((x1 / rr["c"] - 1) if x1 else -1.0),
            prem=rr["v"] * rr["c"] * 100, v=rr["v"], gap=gap[(sym, anch)]))

print(f"  {len(BUY)} put purchases before a gapped-down print, in "
      f"{len({b['case'] for b in BUY})} cases")
print(f"  median gap of those cases {st.median(b['gap'] for b in BUY):+.1f}%\n")
print("  RETURN BY STRIKE DISTANCE (all expiries pooled)")
print("  %-16s%8s%11s%11s%11s%12s%11s"
      % ("% OTM at entry", "buys", "med ret", "mean ret", "% winners", "med prem $", "med dte"))
BANDS = ((-99,0,"in the money"),(0,5,"0 - 5%"),(5,10,"5 - 10%"),(10,15,"10 - 15%"),
         (15,20,"15 - 20%"),(20,30,"20 - 30%"),(30,45,"30 - 45%"),(45,999,"45%+"))
for lo, hi, l in BANDS:
    g = [b for b in BUY if lo <= b["otm"] < hi]
    if len(g) < 4: continue
    print("  %-16s%8d%10.0f%%%10.0f%%%10.0f%%%12.0f%11.0f"
          % (l, len(g), 100*st.median(b["ret"] for b in g),
             100*st.mean(b["ret"] for b in g),
             100*sum(1 for b in g if b["ret"] > 0)/len(g),
             st.median(b["prem"] for b in g), st.median(b["dte"] for b in g)))

print("\n  THE INTERACTION - median return by distance AND time")
print("  %-16s%12s%12s%12s%12s" % ("% OTM", "dte 2-7", "dte 8-20", "dte 21-45", "dte 46+"))
for lo, hi, l in BANDS:
    row = [l]
    for dlo, dhi in ((2,7),(8,20),(21,45),(46,999)):
        g = [b for b in BUY if lo <= b["otm"] < hi and dlo <= b["dte"] <= dhi]
        row.append(("%+.0f%% (%d)" % (100*st.median(b["ret"] for b in g), len(g)))
                   if len(g) >= 4 else "-")
    if all(x == "-" for x in row[1:]): continue
    print("  %-16s%12s%12s%12s%12s" % tuple(row))

print("\n  BEST CELLS, ranked by median return (>=5 buys)")
cells = []
for lo, hi, l in BANDS:
    for dlo, dhi, dl in ((2,7,"2-7d"),(8,20,"8-20d"),(21,45,"21-45d"),(46,999,"46+d")):
        g = [b for b in BUY if lo <= b["otm"] < hi and dlo <= b["dte"] <= dhi]
        if len(g) < 5: continue
        cells.append((st.median(b["ret"] for b in g), l, dl, len(g),
                      st.median(b["prem"] for b in g),
                      sum(1 for b in g if b["ret"] > 0)/len(g)))
cells.sort(reverse=True)
print("  %-16s%-8s%7s%11s%11s%12s" % ("% OTM","dte","buys","med ret","% winners","med prem $"))
for r, l, dl, n, pm, w in cells[:10]:
    print("  %-16s%-8s%7d%10.0f%%%10.0f%%%12.0f" % (l, dl, n, 100*r, 100*w, pm))
