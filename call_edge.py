"""CALLS ONLY, and the two-sided question. Is the signal one-sided?

The user: "But doing both? The split between UP and DOWN should be our edge."

Right in principle - if d_persist separates UP from DOWN, both wings should
pay. But the two-sided trade landed at the 64th-73rd percentile of shuffles
while puts-only landed at the 99th. Either the call wing carries nothing, or
symmetric cuts are the wrong instrument. This tests the call wing on its own,
with its own permutation, exactly as puts were tested.

The suspicion worth checking: the base rate is 67% UP in this sample, so calls
are already right two times in three with NO signal. A classifier adds least
where the base rate is already high - which would make the call wing
structurally low-value even if the ordering is real.

Usage:  python3.12 study/spoor/call_edge.py [win] [cost]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import importlib.util, pathlib, random, statistics as st, sys

H = pathlib.Path(SPOOR_HOME)
sys.argv = ["et"] + sys.argv[1:]
spec = importlib.util.spec_from_file_location("et", H / "edge_test.py")
et = importlib.util.module_from_spec(spec)
spec.loader.exec_module(et)
cs, COST = et.cs, et.COST

print(f"\n\n  ===== CALLS ONLY (buy when d_persist is LOW) =====")
base = [et.trade(c, "C", COST) for c in cs]
pairs = [(c, t) for c, t in zip(cs, base) if t]
allr = [t[1] / t[0] - 1 for c, t in pairs]
nup = sum(1 for c, t in pairs if c["grp"] == "AMBUSH_UP")
print(f"  calls on EVERY case: n={len(pairs)}  rallies {nup} "
      f"({nup/len(pairs):.0%})  mean {st.mean(allr)*100:+.0f}%"
      f"  median {st.median(allr)*100:+.0f}%")
up = [r for (c, t), r in zip(pairs, allr) if c["grp"] == "AMBUSH_UP"]
dn = [r for (c, t), r in zip(pairs, allr) if c["grp"] == "AMBUSH_DOWN"]
print(f"    on rallies  mean {st.mean(up)*100:+.0f}%   on crashes  mean "
      f"{st.mean(dn)*100:+.0f}%")
be = (-st.mean(dn)) / (st.mean(up) - st.mean(dn))
print(f"    -> breakeven hit rate {be:.1%}, base rate {nup/len(pairs):.0%}"
      f"   HEADROOM {nup/len(pairs)-be:+.1%}")

dp = sorted(c["dper"] for c, t in pairs)
print(f"\n  SELECTING with LOW d_persist")
print(f"    {'cut':<16}{'trades':>8}{'rally%':>8}{'mean ret':>10}"
      f"{'vs all-calls':>14}{'shuffle pctile':>16}")
print("    " + "-" * 72)
random.seed(1234)
ords = [c["dper"] for c, t in pairs]
for q in (0.50, 0.33, 0.25):
    thr = dp[int(q * len(dp))]

    def run(order):
        s = [r for r, d in zip(allr, order) if d < thr]
        return st.mean(s) if len(s) >= 6 else None

    real = run(ords)
    if real is None:
        continue
    n = sum(1 for d in ords if d < thr)
    hit = sum(1 for (c, t), d in zip(pairs, ords)
              if d < thr and c["grp"] == "AMBUSH_UP") / n
    sh = []
    for _ in range(3000):
        o = ords[:]
        random.shuffle(o)
        v = run(o)
        if v is not None:
            sh.append(v)
    sh.sort()
    pct = 100.0 * sum(1 for x in sh if x < real) / len(sh)
    print(f"    {('bottom '+str(int(q*100))+'%'):<16}{n:>8}{hit:>8.0%}"
          f"{real*100:>9.0f}%{(real-st.mean(allr))*100:>+13.0f}%"
          f"{pct:>15.0f}%")

print(f"\n  ===== THE VERDICT ON DOING BOTH =====")
print(f"    puts-only  (top 50% by d_persist)   99th percentile  - survives")
print(f"    two-sided  (symmetric cuts)         64-73rd          - fails")
print(f"    calls-only (bottom 50%)             see above")
print(f"\n    If calls-only is near 50th, the signal is ONE-SIDED and the")
print(f"    two-sided result is the average of a real half and a dead half.")
