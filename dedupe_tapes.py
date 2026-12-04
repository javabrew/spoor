"""DEDUPE THE TICK TAPES. Originals preserved untouched.

The user, 2026-11-09: "Clean the data first, throw away bad data"

11,135 of 141,631 prints (7.9%) are EXACT duplicates on
(sym, anchor, ts, expiry, strike, side, price, size, exch, cond).
All of them are WITHIN a single file; zero across files and no case appears in
two tape files. That rules out double-collection and points at IB
reqHistoricalTicks paging, which returns overlapping batches between successive
requests. One key appears 35 times.

WHY THIS CANNOT BE LEFT: both frozen specs threshold on PREMIUM ($5,000 and
$100,000) and premium is SUMMED per order, so a duplicated print inflates the
order and can manufacture a fire. Every size-based measure in this project is
affected the same way.

CONSERVATIVE CHOICE, stated: two genuinely distinct trades could share all ten
fields - same second, price, size, venue and condition. Collapsing them
understates volume slightly. Keeping paging artifacts overstates it by 7.9%.
Understating is the safer error for a threshold rule, so exact duplicates are
collapsed to one.

Writes *_clean.csv beside the originals and prints the impact per file.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, shutil
H=pathlib.Path(SPOOR_HOME)
BK=pathlib.Path(_os.path.join(SPOOR_SCRATCH, "preclean"))
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
print("  %-20s%9s%9s%8s%16s%16s" % ("file","rows in","rows out","dropped","premium in","premium out"))
for t in TAPES:
    src=H/t
    if not src.exists(): continue
    shutil.copy2(src,BK/t)                      # original preserved
    rows=list(csv.DictReader(open(src)))
    if not rows: continue
    cols=list(rows[0].keys())
    seen=set(); out=[]; pin=0.0
    for r in rows:
        pin+=f(r.get("prem"))
        key=(r["sym"],r["anchor"],r["ts"],r["expiry"],r["strike"],r["side"],
             r["price"],r["size"],r.get("exch",""),r.get("cond",""))
        if key in seen: continue
        seen.add(key); out.append(r)
    pout=sum(f(r.get("prem")) for r in out)
    dst=H/(t.replace(".csv","_clean.csv"))
    w=csv.DictWriter(open(dst,"w",newline=""),fieldnames=cols); w.writeheader()
    for r in out: w.writerow(r)
    print("  %-20s%9d%9d%8d%16s%16s"
          % (t,len(rows),len(out),len(rows)-len(out),f"{pin:,.0f}",f"{pout:,.0f}"))
print()
print("  originals copied to the scratchpad preclean/ directory, untouched on disk")
