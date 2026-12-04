"""Recompute spot_at_trade / otm_at_trade from the STORED minute bars.

The collector compared ISO strings with different UTC offsets - bars local
(-07:00), option trades (+00:00) - so every trade sorted past the last bar and
took the session CLOSE as its spot. The bars themselves are correct, so this is
a pure recompute, no re-collection.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, datetime as dt, pathlib
H = pathlib.Path(SPOOR_HOME)

def utc(ts):
    try: return dt.datetime.fromisoformat(ts).astimezone(dt.timezone.utc).isoformat()
    except Exception: return ts

path = {}
for r in csv.DictReader(open(H/"batch1_stock.csv")):
    path.setdefault((r["sym"], r["date"]), []).append((utc(r["ts"]), float(r["price"])))
for k in path: path[k].sort()
keys = {k: [x[0] for x in v] for k, v in path.items()}

rows = list(csv.DictReader(open(H/"batch1_ticks.csv")))
cols = list(rows[0].keys())
fixed = unchanged = nospot = 0
for r in rows:
    k = (r["sym"], r["date"])
    a = path.get(k)
    if not a: nospot += 1; continue
    t = utc(r["ts"])
    i = bisect.bisect_right(keys[k], t) - 1
    if i < 0: i = 0
    S = a[i][1]
    old = r["spot_at_trade"]
    newspot = round(S, 2)
    K = float(r["strike"])
    otm = round(100*(1 - K/S)*(1 if r["side"] == "P" else -1), 2)
    if str(newspot) != str(old): fixed += 1
    else: unchanged += 1
    r["spot_at_trade"] = newspot; r["otm_at_trade"] = otm

w = csv.DictWriter(open(H/"batch1_ticks.csv","w",newline=""), fieldnames=cols)
w.writeheader(); w.writerows(rows)
print("  %d rows: %d spots corrected, %d already right, %d had no stock data" % (
    len(rows), fixed, unchanged, nospot))
