"""Every case, with the put-buying outcome. Sorted by the signal.

Entry at the span-1 close, exit at the anchor close, equal dollars across the
OTM put strikes of the DTE-selected expiry, 5% cost each way. FIRED marks the
top half by d_persist, which is the cut the permutation test was run on.

Usage:  python3.12 study/spoor/put_cases.py [win] [cost]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, importlib.util, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import datetime

H = pathlib.Path(SPOOR_HOME)
sys.argv = ["et"] + sys.argv[1:]
spec = importlib.util.spec_from_file_location("et", H / "edge_test.py")
et = importlib.util.module_from_spec(spec)
spec.loader.exec_module(et)
cs, COST = et.cs, et.COST

# spot and expiry per case, from the panel
meta = {}
for r in csv.DictReader(open(H / "panel_intra.csv")):
    k = (r["grp"], r["sym"], r["anchor"])
    try:
        s = float(r["strike"])
    except ValueError:
        continue
    d = meta.setdefault(k, {"exp": set(), "ks": []})
    d["exp"].add(r["expiry"])
    d["ks"].append(s)

rows = []
for c in cs:
    t = et.trade(c, "P", COST)
    if not t:
        continue
    k = (c["grp"], c["sym"], c["anchor"])
    m = meta.get(k, {"exp": set(), "ks": []})
    rows.append(dict(sym=c["sym"], anchor=c["anchor"], grp=c["grp"],
                     gap=c["gap"], dper=c["dper"], ret=t[1] / t[0] - 1,
                     nlegs=t[2],
                     spot=st.median(m["ks"]) if m["ks"] else 0,
                     exp=min(m["exp"]) if m["exp"] else "?"))
dp = sorted(x["dper"] for x in rows)
thr = dp[len(dp) // 2]
rows.sort(key=lambda x: -x["dper"])

print(f"\n  BUYING PUTS ON EVERY CASE  (entry span 1 close -> anchor close, "
      f"{COST*100:.0f}% cost each way)")
print(f"  FIRED = top half by d_persist (cut {thr:+.3f})\n")
print(f"  {'sym':<6}{'gap day':<12}{'expiry':<12}{'spot':>8}{'gap%':>8}"
      f"{'d_persist':>11}{'fired':>7}{'legs':>6}{'put return':>12}")
print("  " + "-" * 82)
for x in rows:
    f = "YES" if x["dper"] > thr else "-"
    print(f"  {x['sym']:<6}{x['anchor']:<12}{x['exp']:<12}{x['spot']:>8.1f}"
          f"{x['gap']:>8.1f}{x['dper']:>11.3f}{f:>7}{x['nlegs']:>6}"
          f"{x['ret']*100:>+11.0f}%")

print("  " + "-" * 82)
for lbl, sel in (("ALL cases", rows),
                 ("FIRED (top half)", [x for x in rows if x["dper"] > thr]),
                 ("quiet (bottom half)", [x for x in rows if x["dper"] <= thr])):
    r = [x["ret"] for x in sel]
    dn = sum(1 for x in sel if x["grp"] == "AMBUSH_DOWN")
    w = sum(1 for v in r if v > 0)
    print(f"  {lbl:<22} n={len(sel):>2}  crashes {dn:>2} ({dn/len(sel):>3.0%})"
          f"  winners {w:>2} ({w/len(sel):>3.0%})"
          f"  mean {st.mean(r)*100:>+6.0f}%  median {st.median(r)*100:>+5.0f}%")
