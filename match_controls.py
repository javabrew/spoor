"""Build a MATCHED control draw for the unscheduled positives.

Why the existing controls cannot be used as-is. A case-control test needs
controls matched on everything but the thing tested. Four dimensions matter and
only one was controlled:

  event contamination  DONE - FAKE excludes +/-40 sessions of any known event
  name population      NOT - FAKE names were screened for "a strike grid and
                       deep price history", a liquidity screen the positives
                       never had to pass. Median spot 82.2 (FAKE) vs 35.1
                       (unscheduled POS).
  draw rate per name   NOT - FAKE 1,017 windows over 323 names (3.1 each) vs
                       152 over 112 (1.4 each), so pooled FAKE is dominated by
                       names drawn repeatedly.
  calendar / regime    NOT - only 56 of 152 positives have a same-name FAKE
                       within +/-180 days.

The tell that should have stopped the AUCs before they ran: unscheduled
positives carried LESS put premium than controls. That is impossible if the
groups are comparable.

THE DRAW. For each unscheduled POS window, K controls in the SAME NAME, within
+/-WIN days, at least GAP sessions from ANY known event for that name, and not
already in the panel. Each positive is then compared only against its own name
in its own period, so name, liquidity and regime cancel by construction.

Writes match_draw.json: [{sym, anchor, pos_anchor}] for collection, and reports
how many positives reach K controls.

Usage:  python3.12 study/spoor/match_controls.py [K] [WIN_DAYS]
"""
import csv, json, math, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
K = int(sys.argv[1]) if len(sys.argv) > 1 else 4
WIN = int(sys.argv[2]) if len(sys.argv) > 2 else 180
# The window scored is the 20 sessions (~28 calendar days) BEFORE the anchor,
# so contamination is asymmetric. An event inside [d-28, d] pollutes the window
# with its own activity. An event shortly AFTER d means the window contains
# ANTICIPATION of it - and pre-earnings positioning is precisely what the ladder
# picks up, so a control sitting just before earnings would carry a ladder and
# bias the test toward the null. Require no material event in [d-BACK, d+FWD].
BACK, FWD = 28, 10
random.seed(5)

rows = list(csv.DictReader(open(H / "panel_mine_puts.csv")))
items, have = {}, defaultdict(set)
for r in rows:
    k = (r["group"], r["sym"], r["anchor"])
    items[k] = r.get("items", "")
    have[r["sym"]].add(r["anchor"])

uns = sorted({k for k in items if k[0] == "POS" and "2.02" not in (items[k] or "")},
             key=lambda k: (k[1], k[2]))
print(f"  {len(uns)} unscheduled POS windows, {len({k[1] for k in uns})} names")

# every known event date per name, to keep controls clear of ALL of them
ev = defaultdict(set)
for k in items:
    ev[k[1]].add(date.fromisoformat(k[2]))
for f in ("events_any.json",):
    try:
        for e in json.loads((D / f).read_text()):
            if isinstance(e, dict) and e.get("sym") and e.get("date"):
                ev[e["sym"]].add(date.fromisoformat(e["date"]))
    except Exception as x:
        print(f"  WARN {f}: {type(x).__name__}")
# MATERIAL events only. An earlier version added EVERY 8-K - 139,917 dates over
# 1,230 names - and 144 of 152 positives then had no legal control date at all.
# Companies file 8-Ks constantly; item 2.02 is the one that moves the stock.
try:
    fil = json.loads((D / "filings.json").read_text())
    for s, rr in fil.items():
        if not isinstance(rr, list):
            continue
        for row in rr:
            if (len(row) >= 3 and row[2] and str(row[0]).startswith("8-K")
                    and "2.02" in str(row[1] or "")):
                try:
                    ev[s].add(date.fromisoformat(row[2]))
                except Exception:
                    pass
except Exception as x:
    print(f"  WARN filings.json: {type(x).__name__}")
print(f"  event calendar: {sum(len(v) for v in ev.values())} dates over {len(ev)} names")

# tradeable sessions per name, from the equity series
eq = json.loads((D / "equity_daily.json").read_text())


def sessions(sym):
    v = eq.get(sym) or {}
    out = []
    for k, val in v.items():
        if len(k) != 10:
            continue
        c = val[0] if isinstance(val, list) else val
        if c:
            out.append(date.fromisoformat(k))
    return sorted(out)


def closes(sym):
    v = eq.get(sym) or {}
    out = {}
    for k, val in v.items():
        if len(k) != 10:
            continue
        c = val[0] if isinstance(val, list) else val
        if c:
            out[date.fromisoformat(k)] = float(c)
    return out


draw, reached, taken = [], defaultdict(int), set()
for g, sym, anc in uns:
    a = date.fromisoformat(anc)
    sess = sessions(sym)
    if not sess:
        continue
    pxs = closes(sym)
    bad = ev[sym]
    # BEFORE the positive only. 78 of the 152 unscheduled positives are
    # mergers, and after an announcement the target is pinned near the deal
    # price with a chain that goes quiet for structural reasons - a post-event
    # control would show no ladder mechanically, biasing the test toward
    # finding a signal. Pre-event controls are the only state comparable to a
    # pre-event window.
    cand = [d for d in sess
            if 0 < (a - d).days <= WIN
            and d.isoformat() not in have[sym]
            and all(not (-FWD <= (b - d).days <= BACK) for b in bad)]
    # Choose on SPOT PROXIMITY, not at random. Pre-event-only controls sit a
    # median 144 days back, and a target that drifts up on rumour then sits
    # 27% above its own controls - the notional mismatch this whole exercise
    # exists to remove. Picking the nearest-in-price candidates controls it
    # directly. Spot level is not the feature, so matching on it is free.
    ps = pxs.get(a)
    if ps:
        cand.sort(key=lambda d: abs(math.log((pxs.get(d) or ps) / ps)))
    else:
        random.shuffle(cand)
    pick = []
    for d in cand:
        if all(abs((d - q).days) > 10 for q in pick) and (sym, d) not in taken:
            pick.append(d)
            taken.add((sym, d))       # a date must not serve two positives
        if len(pick) == K:
            break
    reached[len(pick)] += 1
    for d in pick:
        draw.append(dict(sym=sym, anchor=d.isoformat(), pos_anchor=anc))

print(f"\n  controls found per positive (target {K}, +/-{WIN}d, "
      f"no material event in [d-{BACK}, d+{FWD}]):")
for n in sorted(reached):
    print(f"    {n} controls  ->  {reached[n]:>4} positives")
full = sum(v for n, v in reached.items() if n == K)
anyc = sum(v for n, v in reached.items() if n > 0)
print(f"  positives with the full {K}: {full}   with >=1: {anyc}   with none: {reached.get(0,0)}")
print(f"  TOTAL new control windows to collect: {len(draw)}")
already = sum(1 for d in draw if d["anchor"] in have[d["sym"]])
print(f"  (of which already in panel: {already})")
dups = len(draw) - len({(d["sym"], d["anchor"]) for d in draw})
print(f"  duplicate (sym, anchor): {dups}")
rr = []
for d in draw:
    ps = closes(d["sym"]).get(date.fromisoformat(d["pos_anchor"]))
    cs = closes(d["sym"]).get(date.fromisoformat(d["anchor"]))
    if ps and cs:
        rr.append(ps / cs)
rr.sort()
if rr:
    print(f"  spot ratio POS/control:  q1 {rr[len(rr)//4]:.2f}  "
          f"med {rr[len(rr)//2]:.2f}  q3 {rr[3*len(rr)//4]:.2f}")

(H / "match_draw.json").write_text(json.dumps(draw, indent=0))
print(f"  wrote match_draw.json")
