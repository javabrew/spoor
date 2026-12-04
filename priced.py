"""IS THE MAGNITUDE LIFT ALREADY IN THE PRICE?

The user: "unscheduled: hard to beat denominator and time" - so the 1.44x lift
on EARNINGS matters more than the 2.6x on unscheduled windows, because the
earnings clock is tradeable. But a lift is only worth collecting if the options
are not already priced for it.

So: express each realised move in units of what the options implied, and ask
whether the signature fires on cases that moved MORE than their own implied.

  implied daily move = near-money IV on the last pre-event session / sqrt(252)
  score = |gap| / implied daily move
A score above 1 means the stock moved more than the options were pricing.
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

ROWS = defaultdict(list); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    ROWS[(r["sym"], r["anchor"])].append(r)
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])

# near-money IV on the last pre-event session, nearest expiry
IMP = {}
for case, rows in ROWS.items():
    pre = [r for r in rows if r["half"] == "PRE" and f(r["imp_volatility"]) > 0.03
           and f(r["imp_volatility"]) < 5 and f(r["spot"]) > 0 and f(r["dte"]) >= 2]
    if not pre: continue
    last = max(r["date"] for r in pre)
    day = [r for r in pre if r["date"] == last]
    if not day: continue
    mind = min(f(r["dte"]) for r in day)
    near = [r for r in day if f(r["dte"]) <= mind + 3]
    if not near: continue
    best = sorted(near, key=lambda r: abs(f(r["strike"])/f(r["spot"]) - 1))[:6]
    IMP[case] = st.median(f(r["imp_volatility"]) for r in best)

# the entry signature, as pre-specified in compare.py
import subprocess
sig = set()
exec(open("compare.py").read().split("GROUPS = (")[0])
for case, hits in FIRE.items():
    if hits: sig.add(case)

print("  implied daily move = near-money IV on the last pre-event session / sqrt(252)")
print("  score = |realised gap| / implied daily move\n")
print("  %-18s%9s%11s%11s%11s%12s"
      % ("group", "cases", "med IV", "med implied", "med |gap|", "med score"))
rows_out = {}
for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
    cs = [c for c in IMP if grp[c] == g]
    if not cs: continue
    sc = [abs(gap[c])/(100*IMP[c]/math.sqrt(252)) for c in cs]
    rows_out[g] = (cs, sc)
    print("  %-18s%9d%11.2f%10.1f%%%10.1f%%%12.2f"
          % (g, len(cs), st.median(IMP[c] for c in cs),
             st.median(100*IMP[c]/math.sqrt(252) for c in cs),
             st.median(abs(gap[c]) for c in cs), st.median(sc)))

print("\n  DOES THE SIGNATURE FIRE ON CASES THAT BEAT THEIR OWN IMPLIED?")
print("  %-18s%22s%11s%11s%10s"
      % ("group", "signature", "cases", "med score", "% > 1.0"))
for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
    for lbl, want in (("FIRED", True), ("did not fire", False)):
        cs = [c for c in IMP if grp[c] == g and ((c in sig) == want)]
        if len(cs) < 15: continue
        sc = [abs(gap[c])/(100*IMP[c]/math.sqrt(252)) for c in cs]
        print("  %-18s%22s%11d%11.2f%9.0f%%"
              % (g, lbl, len(cs), st.median(sc), 100*sum(1 for x in sc if x > 1)/len(sc)))

print("\n  THE QUESTION THAT DECIDES IT - within each group, fired minus not-fired")
rnd = random.Random(7)
for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
    a = [abs(gap[c])/(100*IMP[c]/math.sqrt(252)) for c in IMP
         if grp[c] == g and c in sig]
    b = [abs(gap[c])/(100*IMP[c]/math.sqrt(252)) for c in IMP
         if grp[c] == g and c not in sig]
    if len(a) < 15 or len(b) < 15: continue
    d = st.median(a) - st.median(b)
    bs = []
    for _ in range(3000):
        x = [a[rnd.randrange(len(a))] for _ in a]
        y = [b[rnd.randrange(len(b))] for _ in b]
        bs.append(st.median(x) - st.median(y))
    bs.sort()
    print("  %-18s n=%d fired / %d not   median score difference %+.2f  95%% CI [%+.2f, %+.2f]"
          % (g, len(a), len(b), d, bs[75], bs[2924]))
