"""IS ASK-SIDE VOLUME REALLY THE CUSTOMER SIDE?

A market maker quotes the whole chain and is the PASSIVE side; a customer with
a view crosses the spread. So if ask-side volume is customer-initiated it should
be CONCENTRATED across strikes, while the passive side should be spread out.

Measured per case-session as a Herfindahl index across contracts:
  H = sum(share_i^2),  1.0 = all in one contract, near 0 = spread evenly.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict
H_ = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
day = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
for r in csv.DictReader(open(H_ / "panel_sched.csv")):
    if r["half"] != "PRE": continue
    k = (r["sym"], r["anchor"], r["date"])
    a, b = f(r["ask_volume"]), f(r["bid_volume"])
    if a + b <= 0: continue
    day[k][r["contract"]][0] += a
    day[k][r["contract"]][1] += b
ha, hb, na = [], [], []
for k, cons in day.items():
    ta = sum(v[0] for v in cons.values()); tb = sum(v[1] for v in cons.values())
    if ta >= 200 and len(cons) >= 5:
        ha.append(sum((v[0]/ta)**2 for v in cons.values()))
    if tb >= 200 and len(cons) >= 5:
        hb.append(sum((v[1]/tb)**2 for v in cons.values()))
    if ta >= 200 and tb >= 200 and len(cons) >= 5:
        na.append((sum((v[0]/ta)**2 for v in cons.values()),
                   sum((v[1]/tb)**2 for v in cons.values()), len(cons)))
print("  Herfindahl concentration of volume across contracts, per case-session")
print("  (1.0 = all in one strike, low = spread across the chain)\n")
print("  %-28s%9s%11s%11s%11s" % ("", "sessions", "median H", "25th", "75th"))
print("  %-28s%9d%11.3f%11.3f%11.3f"
      % ("ASK side (customer buys)", len(ha), st.median(ha),
         sorted(ha)[len(ha)//4], sorted(ha)[3*len(ha)//4]))
print("  %-28s%9d%11.3f%11.3f%11.3f"
      % ("BID side (customer sells)", len(hb), st.median(hb),
         sorted(hb)[len(hb)//4], sorted(hb)[3*len(hb)//4]))
print("\n  PAIRED, same sessions (%d):" % len(na))
d = [x[0]-x[1] for x in na]
print("    ask H minus bid H: median %+.4f   mean %+.4f   ask more concentrated in %.0f%%"
      % (st.median(d), st.mean(d), 100*sum(1 for x in d if x > 0)/len(d)))
print("    median contracts traded per session: %d" % st.median(x[2] for x in na))
print("\n  WHAT THIS MEANS")
print("  if ask and bid were both market-maker flow they would be equally spread.")
print("  a difference says the two sides have different participants.")
