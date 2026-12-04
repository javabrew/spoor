"""Re-sign stored rows with aggr_rule.py, from each row's OWN stored price/bid/ask.
No IB requests. Atomic: writes <file>.tmp then os.replace, after a .bak copy.
Usage: python3.12 resign_aggr.py FILE [FILE ...] [--dry]
Rows without a bid/ask keep their aggr unchanged (empty = unknown, never a value).
2026-11-17."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, os, shutil, sys
from collections import Counter
sys.path.insert(0, SPOOR_HOME)
from aggr_rule import aggr
csv.field_size_limit(10**8)
dry = "--dry" in sys.argv
def f(x):
    try: return float(x)
    except Exception: return None
for path in [a for a in sys.argv[1:] if not a.startswith("--")]:
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh); cols = rd.fieldnames; rows = list(rd)
    ch, n_q = Counter(), 0
    for r in rows:
        px, b, a = f(r.get("price")), f(r.get("bid")), f(r.get("ask"))
        if px is None or b is None or a is None: continue
        n_q += 1
        new = aggr(px, b, a)
        if new != r.get("aggr", ""):
            ch[(r.get("aggr", ""), new)] += 1
            r["aggr"] = new
    print("%s: %d rows, %d with a quote, %d re-signed" % (path, len(rows), n_q, sum(ch.values())))
    for (o, nw), c in ch.most_common(): print("    %-7s -> %-7s %6d" % (o or "''", nw, c))
    if dry or not ch: continue
    bak = path + ".bak-20261117-resign"
    if not os.path.exists(bak): shutil.copy2(path, bak)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
    with open(tmp, newline="") as fh: n2 = sum(1 for _ in csv.DictReader(fh))
    assert n2 == len(rows), "row count changed %d -> %d" % (len(rows), n2)
    os.replace(tmp, path)
    print("    written, %d rows verified, backup %s" % (n2, os.path.basename(bak)))
