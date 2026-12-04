"""Recompute spot_at_trade / otm_at_trade for every collected file pair.

Handles two separate causes of a missing or wrong spot:
  1. TIMEZONE - bars arrive local (-07:00), option trades UTC (+00:00). Comparing
     the ISO strings put every trade past the last bar and gave it the session
     close. Normalise both to UTC.
  2. STALE ROWS - a case collected while IB was returning empty bar lists got
     option rows with no spot. The bars exist now, so the spot is recoverable
     without recollecting.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, datetime as dt, pathlib, sys
H = pathlib.Path(SPOOR_HOME)
PAIRS = [("batch1_ticks.csv","batch1_stock.csv"),
         ("p1_ticks.csv","p1_stock.csv"),
         ("p2_ticks.csv","p2_stock.csv"),
         ("p3_ticks.csv","p3_stock.csv"),
         ("p4_ticks.csv","p4_stock.csv"),
         ("t236_ticks.csv","t236_stock.csv")]

def utc(ts):
    try: return dt.datetime.fromisoformat(ts).astimezone(dt.timezone.utc).isoformat()
    except Exception: return ts

for tf, sf in PAIRS:
    if not (H/tf).exists() or not (H/sf).exists():
        print("  %-18s skipped (missing)" % tf); continue
    path = {}
    for r in csv.DictReader(open(H/sf)):
        path.setdefault((r["sym"], r["date"]), []).append((utc(r["ts"]), float(r["price"])))
    for k in path: path[k].sort()
    keys = {k: [x[0] for x in v] for k, v in path.items()}
    rows = list(csv.DictReader(open(H/tf)))
    if not rows:
        print("  %-18s empty" % tf); continue
    cols = list(rows[0].keys())
    fixed = filled = same = nodata = 0
    for r in rows:
        a = path.get((r["sym"], r["date"]))
        if not a: nodata += 1; continue
        i = bisect.bisect_right(keys[(r["sym"], r["date"])], utc(r["ts"])) - 1
        if i < 0: i = 0
        S = a[i][1]
        old = r["spot_at_trade"]
        new = round(S, 2)
        K = float(r["strike"])
        r["spot_at_trade"] = new
        r["otm_at_trade"] = round(100*(1 - K/S)*(1 if r["side"] == "P" else -1), 2)
        if not old: filled += 1
        elif str(new) != str(old): fixed += 1
        else: same += 1
    w = csv.DictWriter(open(H/tf, "w", newline=""), fieldnames=cols)
    w.writeheader(); w.writerows(rows)
    print("  %-18s %5d rows: %4d filled in, %4d corrected, %4d already right, %4d no stock data" % (
        tf, len(rows), filled, fixed, same, nodata))
