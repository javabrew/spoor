"""Copy aggr from IB_nbbo_perorder_oct26.csv into playground_orders.csv by order key,
the same join build_playground.py makes. NOT recomputed from the playground's own
price: there `price` is the order's VWAP across prints, while the IB file signed the
print it quoted (889 of 8,522 differ). Atomic write after a .bak copy. 2026-11-17."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, os, shutil
from collections import Counter
csv.field_size_limit(10**8)
H = _os.path.join(SPOOR_HOME, "")
def nd(s): s=(s or '').strip(); return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s)==8 and s.isdigit() else s
key = lambda r: (r['sym'], r['ts'], nd(r['expiry']), str(float(r['strike'])), r['side'])
ib = {key(r): r['aggr'] for r in csv.DictReader(open(H+'IB_nbbo_perorder_oct26.csv', newline='')) if r.get('bid')}
P = H + 'playground_orders.csv'
with open(P, newline='') as fh:
    rd = csv.DictReader(fh); cols = rd.fieldnames; rows = list(rd)
ch = Counter()
for r in rows:
    if not r.get('bid'): continue
    try: k = key(r)
    except Exception: continue
    if k in ib and ib[k] != r['aggr']:
        ch[(r['aggr'], ib[k])] += 1; r['aggr'] = ib[k]
print("playground_orders.csv: %d rows, %d labels changed" % (len(rows), sum(ch.values())))
for (o, n), c in ch.most_common(): print("    %-7s -> %-7s %5d" % (o, n, c))
if ch:
    bak = P + ".bak-20261117-resign"
    if not os.path.exists(bak): shutil.copy2(P, bak)
    with open(P + ".tmp", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)
    assert sum(1 for _ in csv.DictReader(open(P + ".tmp", newline=''))) == len(rows)
    os.replace(P + ".tmp", P); print("    written, row count verified")
