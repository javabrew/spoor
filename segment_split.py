"""Split today's 100 down events into EARNINGS-DOWN and AMBUSH-DOWN and re-run
the ladder LR per segment.

The 100 positives were selected as "a down gap with AN 8-K that day", which
mixes the two. They price completely differently: IV is already bid up into a
public earnings date and is not before an ambush. So a pooled LR+ of 3.4 could
be the earnings half riding a calendar everyone can read.

Segment from the 8-K item codes in filings.json for that exact date:
    contains 2.02            -> EARNINGS-DOWN
    otherwise                -> AMBUSH-DOWN
Item composition is printed so the AMBUSH half can be inspected - 8.01 ("other
events") hides FDA letters, litigation and guidance cuts, some of which are
really DOCKET.

LIMIT, and it matters: the controls have NO 8-K within 3 days, so they are
non-earnings windows. Comparing EARNINGS-DOWN against them still mismatches
entry IV. This split says WHERE the signal lives; it does not yet price either
segment properly. Proper controls for EARNINGS-DOWN are pre-earnings windows
that did NOT move.

Usage:  python3.12 study/spoor/segment_split.py [win] [base] [thr]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, statistics as st, sys
from collections import defaultdict, Counter

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
THR = int(sys.argv[3]) if len(sys.argv) > 3 else 2
MIN_TOT, BASE_TOT = 100.0, 25.0

fil = json.loads((D / "filings.json").read_text())
items_on = defaultdict(list)
for s, rr in fil.items():
    if not isinstance(rr, list):
        continue
    for row in rr:
        if len(row) >= 3 and row[2] and str(row[0]).startswith("8-K"):
            items_on[(s, row[2])].append(str(row[1] or ""))

rows = list(csv.DictReader(open(H / "panel_down2.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_v"] = float(r["volume"] or 0); r["_c"] = float(r["close"] or 0)
        r["_sp"] = float(r["spot"] or 0); r["_dte"] = int(r["dte"])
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


def score(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    wv, bv = defaultdict(float), defaultdict(float)
    sp_w, sp_b = [], []
    for r in rs:
        s = r["_s"]
        if 1 <= s <= WIN:
            wv[r["_k"]] += r["_v"]; sp_w.append(r["_sp"])
        elif WIN < s <= WIN + BASE:
            bv[r["_k"]] += r["_v"]; sp_b.append(r["_sp"])
    if not sp_w or not sp_b:
        return None
    mw, mb = st.median(sp_w), st.median(sp_b)
    act = [k for k, v in wv.items() if v >= MIN_TOT and k < mw]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT and k < mb]
    return dict(new=len(new), act=len(act))


E, A, C, unk = [], [], [], 0
icomp_e, icomp_a = Counter(), Counter()
for key, rs in win.items():
    L = score(rs)
    if L is None:
        continue
    grp, sym, anc = key
    L.update(sym=sym, anchor=anc)
    if grp == "CTRL":
        C.append(L)
        continue
    if grp != "DOWN":
        continue
    its = items_on.get((sym, anc))
    if not its:
        unk += 1
        continue
    blob = "|".join(its)
    if "2.02" in blob:
        E.append(L)
        icomp_e.update(x.strip() for x in blob.replace("|", ",").split(",") if x.strip())
    else:
        A.append(L)
        icomp_a.update(x.strip() for x in blob.replace("|", ",").split(",") if x.strip())

print(f"  window {WIN}-to-1, fire at new>={THR}")
print(f"  EARNINGS-DOWN {len(E)}   AMBUSH-DOWN {len(A)}   "
      f"controls {len(C)}   no filing matched {unk}")
print(f"\n  item codes, EARNINGS-DOWN half: {icomp_e.most_common(6)}")
print(f"  item codes, AMBUSH-DOWN half:   {icomp_a.most_common(8)}")


def lr(P, thr):
    if not P or not C:
        return None
    rec = sum(1 for x in P if x["new"] >= thr) / len(P)
    fpr = sum(1 for x in C if x["new"] >= thr) / len(C)
    return rec, fpr, (rec / fpr if fpr > 0 else float("inf"))


print(f"\n  {'segment':<16}{'n':>4}{'TP':>5}{'FP':>5}{'recall':>8}{'spec':>7}"
      f"{'LR+':>8}{'95% CI':>18}")
print("  " + "-" * 71)
random.seed(12)
for lbl, P in (("EARNINGS-DOWN", E), ("AMBUSH-DOWN", A), ("pooled", E + A)):
    v = lr(P, THR)
    if v is None:
        continue
    rec, fpr, L = v
    bs = []
    for _ in range(5000):
        pp = [random.choice(P) for _ in P]
        cc = [random.choice(C) for _ in C]
        r2 = sum(1 for x in pp if x["new"] >= THR) / len(pp)
        f2 = sum(1 for x in cc if x["new"] >= THR) / len(cc)
        if f2 > 0 and r2 > 0:
            bs.append(r2 / f2)
    bs.sort()
    ci = (f"[{bs[int(.025*len(bs))]:.2f}, {bs[int(.975*len(bs))]:.2f}]"
          if bs else "n/a")
    Ls = f"{L:.2f}" if L != float("inf") else "inf"
    print(f"  {lbl:<16}{len(P):>4}{sum(1 for x in P if x['new']>=THR):>5}"
          f"{sum(1 for x in C if x['new']>=THR):>5}{rec:>8.2f}{1-fpr:>7.2f}"
          f"{Ls:>8}{ci:>18}")

print(f"\n  across thresholds")
print(f"    {'thr':>4}{'EARNINGS LR+':>15}{'AMBUSH LR+':>13}{'E rec':>8}{'A rec':>8}")
for thr in (1, 2, 3, 4):
    ve, va = lr(E, thr), lr(A, thr)
    if not ve or not va:
        continue
    fe = f"{ve[2]:.2f}" if ve[2] != float("inf") else "inf"
    fa = f"{va[2]:.2f}" if va[2] != float("inf") else "inf"
    print(f"    {thr:>4}{fe:>15}{fa:>13}{ve[0]:>8.2f}{va[0]:>8.2f}")

print(f"\n  median ladder reading")
for lbl, P in (("EARNINGS-DOWN", E), ("AMBUSH-DOWN", A), ("controls", C)):
    if not P:
        continue
    n = sorted(x["new"] for x in P); a = sorted(x["act"] for x in P)
    print(f"    {lbl:<16} new med {n[len(n)//2]:>4.0f} q3 {n[3*len(n)//4]:>4.0f}"
          f"     active med {a[len(a)//2]:>4.0f} q3 {a[3*len(a)//4]:>4.0f}")
