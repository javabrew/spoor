"""THE DECISIVE COMPARISON: does the unscheduled signal survive the IV control
that killed the scheduled one?

Scheduled events died because IV prices the known date - conditional on implied
vol the signature moved LESS than non-firing cases, at every premium floor.
Unscheduled events have no date to price, so a large trade in a LOW-IV name
should be anomalous in a way it cannot be before earnings.

Same test, same statistic, applied to panel_signed.csv (unscheduled cases):
  score = |realised gap| / implied daily move
          implied daily = near-money IV on the last pre-event session / sqrt(252)
  fired = a session with >= $1M of option premium traded, pre-anchor
  question: do fired cases BEAT their own implied, or come in under it?

Scheduled answer was -1.00 to -1.24 implied units (fired moved LESS).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

rows = defaultdict(list); meta = {}
for r in csv.DictReader(open(H / "panel_signed.csv")):
    if r["date"] >= r["anchor"]: continue          # anchor day excluded
    k = (r["sym"], r["anchor"])
    meta[k] = (r["grp"], f(r["gap"]))
    rows[k].append(r)

IMP = {}; DOL = defaultdict(lambda: defaultdict(float))
for k, rs in rows.items():
    good = [r for r in rs if 0.03 < f(r["iv"]) < 5 and f(r["spot"]) > 0 and f(r["dte"]) >= 2]
    if good:
        last = max(r["date"] for r in good)
        day = [r for r in good if r["date"] == last]
        mind = min(f(r["dte"]) for r in day)
        near = sorted([r for r in day if f(r["dte"]) <= mind + 3],
                      key=lambda r: abs(f(r["strike"])/f(r["spot"]) - 1))[:6]
        if near: IMP[k] = st.median(f(r["iv"]) for r in near)
    for r in rs:
        DOL[k][r["date"]] += f(r["volume"]) * f(r["close"]) * 100

AMB = [k for k in meta if meta[k][0] != "CTRL" and k in IMP]
CTRL = [k for k in meta if meta[k][0] == "CTRL" and k in IMP]
score = lambda k: abs(meta[k][1]) / (100 * IMP[k] / math.sqrt(252))
print(f"  panel_signed.csv: {len(AMB)} unscheduled cases with usable IV, {len(CTRL)} CTRL\n")
rnd = random.Random(4)
print("  %-14s%8s%9s%11s%11s%11s%22s"
      % ("fire bar", "fired", "not", "med IV|f", "med IV|n", "score diff", "95% CI"))
for bar in (2.5e5, 5e5, 1e6, 2e6):
    fired = [k for k in AMB if max(DOL[k].values() or [0]) >= bar]
    notf  = [k for k in AMB if max(DOL[k].values() or [0]) < bar]
    if len(fired) < 15 or len(notf) < 15: continue
    a = [score(k) for k in fired]; b = [score(k) for k in notf]
    d = st.median(a) - st.median(b)
    bs = sorted(st.median([a[rnd.randrange(len(a))] for _ in a]) -
                st.median([b[rnd.randrange(len(b))] for _ in b]) for _ in range(3000))
    print("  $%-13s%8d%9d%11.2f%11.2f%+11.2f%22s"
          % (format(int(bar), ","), len(fired), len(notf),
             st.median(IMP[k] for k in fired), st.median(IMP[k] for k in notf),
             d, "[%+.2f,%+.2f]" % (bs[75], bs[2924])))
print()
print("  POSITIVE = fired cases moved MORE than their options implied (unpriced)")
print("  scheduled events gave -1.00 to -1.24 at every premium floor\n")
print("  AND THE LOW-IV CELL, where the edge was recorded as concentrated")
med_iv = st.median(IMP[k] for k in AMB)
for lbl, sub in (("IV below median", [k for k in AMB if IMP[k] < med_iv]),
                 ("IV above median", [k for k in AMB if IMP[k] >= med_iv])):
    fired = [k for k in sub if max(DOL[k].values() or [0]) >= 1e6]
    notf  = [k for k in sub if max(DOL[k].values() or [0]) < 1e6]
    if len(fired) < 8 or len(notf) < 8:
        print("    %-18s too few (%d/%d)" % (lbl, len(fired), len(notf))); continue
    a = [score(k) for k in fired]; b = [score(k) for k in notf]
    d = st.median(a) - st.median(b)
    bs = sorted(st.median([a[rnd.randrange(len(a))] for _ in a]) -
                st.median([b[rnd.randrange(len(b))] for _ in b]) for _ in range(3000))
    print("    %-18s fired %3d / not %3d   score diff %+.2f  [%+.2f,%+.2f]"
          % (lbl, len(fired), len(notf), d, bs[75], bs[2924]))
