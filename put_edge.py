"""PUTS ONLY. Does the signal improve put-buying, or is it the sample again?

Within an event-conditional sample puts are profitable with NO signal: 17
crashes in 51 cases, puts paying ~16x on a crash and -100% otherwise, gives
+464% per trade and a breakeven hit rate near 6%. That number is produced by
the selection - every case is a 15-60% mover - not by any skill.

So the only question is whether SELECTING with d_persist beats buying puts on
everything, and whether it beats a shuffle of itself.

Usage:  python3.12 study/spoor/put_edge.py [win] [cost]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, importlib.util, pathlib, random, statistics as st, sys

H = pathlib.Path(SPOOR_HOME)
sys.argv = ["et"] + sys.argv[1:]
spec = importlib.util.spec_from_file_location("et", H / "edge_test.py")
et = importlib.util.module_from_spec(spec)
spec.loader.exec_module(et)              # reuse its cases and trade()

cs, COST = et.cs, et.COST
print(f"\n\n  ===== PUTS ONLY =====")
base = [et.trade(c, "P", COST) for c in cs]
pairs = [(c, t) for c, t in zip(cs, base) if t]
allr = [t[1] / t[0] - 1 for c, t in pairs]
ndn = sum(1 for c, t in pairs if c["grp"] == "AMBUSH_DOWN")
print(f"  puts on EVERY case: n={len(pairs)}  crashes {ndn} ({ndn/len(pairs):.0%})"
      f"  mean {st.mean(allr)*100:+.0f}%  median {st.median(allr)*100:+.0f}%")
dn = [r for (c, t), r in zip(pairs, allr) if c["grp"] == "AMBUSH_DOWN"]
up = [r for (c, t), r in zip(pairs, allr) if c["grp"] == "AMBUSH_UP"]
print(f"    on crashes  mean {st.mean(dn)*100:+.0f}%   on rallies  "
      f"mean {st.mean(up)*100:+.0f}%")
print(f"    -> breakeven hit rate "
      f"{(-st.mean(up))/(st.mean(dn)-st.mean(up)):.1%}, base rate "
      f"{ndn/len(pairs):.0%}")

dp = sorted(c["dper"] for c, t in pairs)
print(f"\n  SELECTING with d_persist (buy puts only above the cut)")
print(f"    {'cut':<14}{'trades':>8}{'crash%':>8}{'mean ret':>10}"
      f"{'vs all-puts':>13}{'shuffle pctile':>16}")
print("    " + "-" * 69)
random.seed(99)
for q in (0.50, 0.33, 0.25, 0.15):
    thr = dp[int((1 - q) * len(dp))]

    def run(order):
        sel = [r for (c, t), r, d in zip(pairs, allr, order) if d > thr]
        return (st.mean(sel), len(sel)) if len(sel) >= 6 else (None, 0)

    real, n = run([c["dper"] for c, t in pairs])
    if real is None:
        continue
    hit = sum(1 for (c, t), d in zip(pairs, [c["dper"] for c, t in pairs])
              if d > thr and c["grp"] == "AMBUSH_DOWN") / n
    sh = []
    ords = [c["dper"] for c, t in pairs]
    for _ in range(3000):
        o = ords[:]
        random.shuffle(o)
        v, _n = run(o)
        if v is not None:
            sh.append(v)
    sh.sort()
    pct = 100.0 * sum(1 for x in sh if x < real) / len(sh)
    print(f"    {('top '+str(int(q*100))+'%'):<14}{n:>8}{hit:>8.0%}"
          f"{real*100:>9.0f}%{(real-st.mean(allr))*100:>+12.0f}%"
          f"{pct:>15.0f}%")
print(f"\n    'vs all-puts' is the gain over buying puts on every case.")
print(f"    shuffle pctile >95% would mean the selection is real.")

# ---- CONCENTRATION: is one case carrying it? -------------------------------
# All-puts has mean +464% but MEDIAN -62%: most trades lose everything and a
# few pay 1500%+. With 19 selected trades, a mean is one lucky case away from
# meaningless. Jackknife it.
print(f"\n  CONCENTRATION CHECK, top 50% cut")
thr = dp[int(0.5 * len(dp))]
sel = [(c, r) for (c, t), r in zip(pairs, allr) if c["dper"] > thr]
sel.sort(key=lambda x: -x[1])
print(f"    {len(sel)} trades.  the five largest:")
for c, r in sel[:5]:
    print(f"      {c['sym']:<6} {c['anchor']}  {c['grp']:<12} gap {c['gap']:>6.1f}%"
          f"   return {r*100:>+9.0f}%")
rs = [r for c, r in sel]
m = st.mean(rs)
print(f"    mean {m*100:+.0f}%   median {st.median(rs)*100:+.0f}%"
      f"   winners {sum(1 for r in rs if r>0)}/{len(rs)}")
print(f"    top trade is {sel[0][1]/sum(rs)*100:.0f}% of the total return")
for k in (1, 2, 3):
    sub = rs[k:]
    print(f"    drop the {k} best  -> mean {st.mean(sub)*100:+.0f}%"
          f"   (all-puts baseline {st.mean(allr)*100:+.0f}%)")
# permutation with the top case removed entirely
keep = set(id(c) for c, r in sel[1:]) | set(
    id(c) for (c, t), r in zip(pairs, allr) if c["dper"] <= thr)
p2 = [(c, t) for c, t in pairs if id(c) in keep]
a2 = [t[1] / t[0] - 1 for c, t in p2]
o2 = [c["dper"] for c, t in p2]
d2 = sorted(o2)
t2 = d2[int(0.5 * len(d2))]


def run2(order):
    s = [r for (c, t), r, d in zip(p2, a2, order) if d > t2]
    return st.mean(s) if len(s) >= 6 else None


random.seed(55)
real2 = run2(o2)
sh2 = []
for _ in range(3000):
    o = o2[:]
    random.shuffle(o)
    v = run2(o)
    if v is not None:
        sh2.append(v)
sh2.sort()
if real2 is not None and sh2:
    pct2 = 100.0 * sum(1 for x in sh2 if x < real2) / len(sh2)
    print(f"\n    PERMUTATION with the single best case REMOVED:")
    print(f"      real {real2*100:+.0f}%   shuffled mean {st.mean(sh2)*100:+.0f}%"
          f"   percentile {pct2:.0f}%")
