"""CIs and the liquidity control for the cumulative-ladder result.

A 2-group LR is one degree of freedom; CI the difference or do not claim it.
And option-activity level - not price - is the variable that broke the 228-name
cross-section, the up-gap pool and the one-day-diff test, so it gets checked
every time now.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
MIN_TOT, BASE_TOT = 100.0, 25.0

rows = list(csv.DictReader(open(H / "panel_down2.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_v"] = float(r["volume"] or 0); r["_c"] = float(r["close"] or 0)
        r["_sp"] = float(r["spot"] or 0); r["_oi"] = float(r["open_interest"] or 0)
        r["_dte"] = int(r["dte"])
    except (TypeError, ValueError):
        continue
    if r["_sp"] > 0:
        win[(r["grp"], r["sym"], r["anchor"])].append(r)


def pick_expiries(rs):
    at0 = {}
    for r in rs:
        if r["_s"] in (0, 1):
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    if not at0:
        for r in rs:
            at0.setdefault(r["expiry"], r["_dte"] + r["_s"])
    order = [(e, d) for e, d in sorted(at0.items(), key=lambda kv: kv[1]) if d >= 1]
    if not order:
        return set()
    keep = [order[0]]
    if order[0][1] <= 5 and len(order) > 1:
        keep.append(order[1])
    return {e for e, _ in keep}


def ladder(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    wv, bv = defaultdict(float), defaultdict(float)
    sp_w, sp_b, tape = [], [], 0.0
    for r in rs:
        s = r["_s"]
        if 1 <= s <= WIN:
            wv[r["_k"]] += r["_v"]; sp_w.append(r["_sp"]); tape += r["_v"]
        elif WIN < s <= WIN + BASE:
            bv[r["_k"]] += r["_v"]; sp_b.append(r["_sp"])
    if not sp_w or not sp_b:
        return None
    mw, mb = st.median(sp_w), st.median(sp_b)
    act = [k for k, v in wv.items() if v >= MIN_TOT and k < mw]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT and k < mb]
    return dict(new=len(new), act=len(act), tape=tape)


sc = []
for key, rs in win.items():
    L = ladder(rs)
    if L:
        L.update(grp=key[0], sym=key[1])
        sc.append(L)
P = [x for x in sc if x["grp"] == "DOWN"]
C = [x for x in sc if x["grp"] == "CTRL"]
print(f"  window {WIN}-to-1   DOWN {len(P)}  CTRL {len(C)}")

print(f"\n  BOOTSTRAP on LR+ (resample windows, 5000x)")
random.seed(4)
for thr in (1, 2, 3, 4):
    bs = []
    for _ in range(5000):
        p = [random.choice(P) for _ in P]
        c = [random.choice(C) for _ in C]
        rec = sum(1 for x in p if x["new"] >= thr) / len(p)
        fpr = sum(1 for x in c if x["new"] >= thr) / len(c)
        if fpr > 0 and rec > 0:
            bs.append(rec / fpr)
    nf = sum(1 for _ in range(1))  # placeholder
    rec0 = sum(1 for x in P if x["new"] >= thr) / len(P)
    fpr0 = sum(1 for x in C if x["new"] >= thr) / len(C)
    pt = rec0 / fpr0 if fpr0 > 0 else float("inf")
    bs.sort()
    if bs:
        print(f"    thr {thr}: LR+ {pt:>6.2f}   95% CI "
              f"[{bs[int(.025*len(bs))]:.2f}, {bs[int(.975*len(bs))]:.2f}]"
              f"   TP {sum(1 for x in P if x['new']>=thr)}"
              f"  FP {sum(1 for x in C if x['new']>=thr)}"
              f"   finite in {len(bs)/5000:.0%} of resamples")

print(f"\n  LIQUIDITY CHECK - window put volume in the chosen expiries")
for g in ("DOWN", "CTRL"):
    v = sorted(x["tape"] for x in sc if x["grp"] == g and x["tape"] > 0)
    if v:
        print(f"    {g}  n={len(v):>3}  q1 {v[len(v)//4]:>9,.0f}  "
              f"med {v[len(v)//2]:>9,.0f}  q3 {v[3*len(v)//4]:>9,.0f}")

allv = sorted(x["tape"] for x in sc if x["tape"] > 0)
cuts = [allv[int(q * len(allv))] for q in (.33, .67)]


def qd(v):
    return sum(1 for c in cuts if v > c)


print(f"\n  LR+ WITHIN strata of window put volume")
for thr in (1, 2):
    num = den = 0.0
    out = []
    for d in range(3):
        p = [x for x in P if qd(x["tape"]) == d]
        c = [x for x in C if qd(x["tape"]) == d]
        if len(p) < 5 or len(c) < 5:
            out.append(f"q{d} thin({len(p)}/{len(c)})")
            continue
        rec = sum(1 for x in p if x["new"] >= thr) / len(p)
        fpr = sum(1 for x in c if x["new"] >= thr) / len(c)
        if fpr > 0:
            lr = rec / fpr
            out.append(f"q{d} {lr:.2f} ({len(p)}/{len(c)})")
            num += lr * len(p); den += len(p)
        else:
            out.append(f"q{d} inf ({len(p)}/{len(c)})")
    print(f"    thr {thr}:  " + "   ".join(out)
          + (f"   pooled {num/den:.2f}" if den else ""))
