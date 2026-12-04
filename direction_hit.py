"""Translate the directional AUC into a tradeable hit rate.

Spoor is DIRECTIONAL by definition (the user, 2026-10-31: "Spoor is
unquestionably DIRECTIONAL"), so this is the project's central test, not a side
question: given a big move happened, does any feature predict the SIGN?

AUC is the clean statistic but a hit rate is what a trade lives on. If you took
the top slice by each feature, what share actually went DOWN?

Ten features were tested in direction_test.py, so roughly 0.5 false positives
at 95% confidence are expected by chance alone - which is the right lens for
reading anything that merely grazes significance.

Usage:  python3.12 study/spoor/direction_hit.py [win] [base]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import importlib.util, pathlib, random, sys

H = pathlib.Path(SPOOR_HOME)
spec = importlib.util.spec_from_file_location("dt", H / "direction_test.py")
sys.argv = ["dt"] + sys.argv[1:]
dt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dt)       # prints its own table, then we reuse its data

sc = [x for x in dt.sc]
U = [x for x in sc if x["grp"] == "AMBUSH_UP"]
Dn = [x for x in sc if x["grp"] == "AMBUSH_DOWN"]
base = len(Dn) / (len(U) + len(Dn))
print(f"\n  HIT RATE IF TRADED: share of the top slice that went DOWN")
print(f"  base rate among events: {base:.2f} down / {1-base:.2f} up   "
      f"n={len(sc)}")
print(f"    {'feature':<15}{'top 10%':>26}{'top 25%':>26}")
print("    " + "-" * 67)
random.seed(7)
for f in ("skew", "P_new", "imb_diff", "P_imb"):
    allv = sorted(x[f] for x in sc)
    out = []
    for q in (0.90, 0.75):
        thr = allv[int(q * len(allv))]
        sel = [x for x in sc if x[f] > thr]
        if len(sel) < 8:
            out.append("thin")
            continue
        p = sum(1 for x in sel if x["grp"] == "AMBUSH_DOWN") / len(sel)
        bs = []
        for _ in range(3000):
            s2 = [random.choice(sel) for _ in sel]
            bs.append(sum(1 for x in s2 if x["grp"] == "AMBUSH_DOWN") / len(s2))
        bs.sort()
        out.append(f"{p:.2f} [{bs[int(.025*len(bs))]:.2f},"
                   f"{bs[int(.975*len(bs))]:.2f}] n={len(sel)}")
    print(f"    {f:<15}{out[0]:>26}{out[1]:>26}")
