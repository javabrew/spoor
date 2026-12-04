"""WHEN is IV measured? It changes the benchmark.

The user, 2026-10-31: "IV should be measured at the time of supposed entry,
right?" Correct, and the earlier run got it wrong - it took IV at sessions 1-2,
the END of the window and the point closest to the event. Breadth is measured
ACROSS sessions 1-7, so IV was handed a look-ahead advantage over the feature
it was being compared against. Worse, IV at session 1 is contaminated by the
pre-event run-up, which is partly the thing we are trying to detect.

Three measurement points, so the contamination is visible rather than assumed:

  iv_base    median across the BASELINE (sessions WIN+1 .. WIN+BASE) - strictly
             before the window, what the market thought before any of this
  iv_start   at the window START (session WIN) - the earliest decision point
  iv_entry   at the FIRING session - what you would actually pay, found by
             walking the window and taking the first session whose cumulative
             ladder clears the threshold
  iv_late    sessions 1-2 - what the earlier run used, for comparison

Usage:  python3.12 study/spoor/iv_when.py [win] [base] [thr]
"""
import bisect, csv, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
THR = int(sys.argv[3]) if len(sys.argv) > 3 else 1
MIN_TOT, BASE_TOT = 100.0, 25.0

rows = list(csv.DictReader(open(H / "panel_signed.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_v"] = float(r["volume"] or 0); r["_sp"] = float(r["spot"] or 0)
        r["_dte"] = int(r["dte"]); r["_iv"] = float(r["iv"] or 0)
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
    o = [(e, d) for e, d in sorted(at0.items(), key=lambda kv: kv[1]) if d >= 1]
    if not o:
        return set()
    keep = [o[0]]
    if o[0][1] <= 5 and len(o) > 1:
        keep.append(o[1])
    return {e for e, _ in keep}


def feats(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    per = defaultdict(lambda: defaultdict(float))   # session -> strike -> vol
    ivs = defaultdict(list)                          # session -> IVs
    bv = defaultdict(float)
    for r in rs:
        s = r["_s"]
        otm = (r["_k"] < r["_sp"]) if r["side"] == "P" else (r["_k"] > r["_sp"])
        if not otm or r["side"] != "P":
            continue
        if 1 <= s <= WIN:
            per[s][r["_k"]] += r["_v"]
            if r["_iv"] > 0:
                ivs[s].append(r["_iv"])
        elif WIN < s <= WIN + BASE:
            bv[r["_k"]] += r["_v"]
            if r["_iv"] > 0:
                ivs[s].append(r["_iv"])
    if not per or not bv:
        return None

    def med(ss):
        v = [x for s in ss for x in ivs.get(s, [])]
        return st.median(v) if v else None

    iv_base = med(range(WIN + 1, WIN + BASE + 1))
    iv_start = med([WIN, WIN - 1])
    iv_late = med([1, 2])
    # cumulative ladder, walked forward in time, to find the FIRING session
    fire_s, cum = None, defaultdict(float)
    for s in range(WIN, 0, -1):
        for k, v in per.get(s, {}).items():
            cum[k] += v
        act = [k for k, v in cum.items() if v >= MIN_TOT]
        new = [k for k in act if bv.get(k, 0.0) < BASE_TOT]
        if fire_s is None and len(new) >= THR:
            fire_s = s
    iv_entry = med([fire_s, fire_s + 1]) if fire_s else None
    act = [k for k, v in cum.items() if v >= MIN_TOT]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT]
    if iv_base is None:
        return None
    return dict(P_new=len(new), fire_s=fire_s or 0,
                iv_base=iv_base, iv_start=iv_start or iv_base,
                iv_entry=iv_entry or iv_base, iv_late=iv_late or iv_base)


sc = []
for key, rs in win.items():
    f = feats(rs)
    if f:
        f["grp"] = key[0]
        sc.append(f)
G = {g: [x for x in sc if x["grp"] == g] for g in
     ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL")}
C = G["CTRL"]
print(f"  scored: UP {len(G['AMBUSH_UP'])}  DOWN {len(G['AMBUSH_DOWN'])}  "
      f"CTRL {len(C)}   (fire at new>={THR})")
fs = [x["fire_s"] for x in sc if x["fire_s"]]
if fs:
    print(f"  firing session, median {st.median(fs):.0f} sessions before the event")


def auc(a, b):
    if not a or not b:
        return float("nan")
    a2 = sorted(a)
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


def ci(p, c, it=2000):
    random.seed(9)
    bs = []
    for _ in range(it):
        bs.append(auc([random.choice(p) for _ in p],
                      [random.choice(c) for _ in c]))
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


print(f"\n  IV MEDIAN by measurement point")
print(f"    {'group':<13}{'iv_base':>9}{'iv_start':>10}{'iv_entry':>10}{'iv_late':>9}")
for g in ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL"):
    P = G[g]
    print(f"    {g:<13}" + "".join(
        f"{st.median([x[f] for x in P]):>9.2f}" if f == 'iv_base' else
        f"{st.median([x[f] for x in P]):>10.2f}" if f != 'iv_late' else
        f"{st.median([x[f] for x in P]):>9.2f}"
        for f in ("iv_base", "iv_start", "iv_entry", "iv_late")))

print(f"\n  IV's OWN AUC by measurement point - how much is pre-existing?")
print(f"    {'measured at':<14}{'AMBUSH_UP':>22}{'AMBUSH_DOWN':>22}")
print("    " + "-" * 58)
for f, lbl in (("iv_base", "baseline"), ("iv_start", "window start"),
               ("iv_entry", "FIRING session"), ("iv_late", "sessions 1-2")):
    out = []
    for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
        p = [x[f] for x in G[g]]; c = [x[f] for x in C]
        a = auc(p, c); lo, hi = ci(p, c)
        out.append(f"{a:.3f} [{lo:.2f}, {hi:.2f}]")
    print(f"    {lbl:<14}{out[0]:>22}{out[1]:>22}")

print(f"\n  BREADTH within terciles of iv_entry (the honest comparison)")
allv = sorted(x["iv_entry"] for x in sc)
cuts = [allv[int(q * len(allv))] for q in (.33, .67)]


def terc(v):
    return sum(1 for c in cuts if v > c)


print(f"    tercile cuts {cuts[0]:.2f}, {cuts[1]:.2f}")
for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
    num = den = 0.0
    parts = []
    for t in range(3):
        P = [x for x in G[g] if terc(x["iv_entry"]) == t]
        Cc = [x for x in C if terc(x["iv_entry"]) == t]
        if len(P) < 8 or len(Cc) < 8:
            parts.append(f"t{t} thin({len(P)}/{len(Cc)})")
            continue
        a = auc([x["P_new"] for x in P], [x["P_new"] for x in Cc])
        parts.append(f"t{t} {a:.3f} ({len(P)}/{len(Cc)})")
        num += a * len(P); den += len(P)
    print(f"    {g:<13} " + "   ".join(parts)
          + (f"   pooled {num/den:.3f}" if den else ""))
