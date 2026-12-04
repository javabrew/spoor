"""Does breadth predict a gap BEYOND what implied volatility already says?

The raw medians exposed a confound that was invisible until this collection
stored iv: entry IV is 0.82 for AMBUSH_UP, 0.80 for AMBUSH_DOWN and 0.45 for
the controls. Price-matching did NOT match volatility, and the gap is enormous.

This matters more than any single feature, because **IV IS the market's own
forecast of gap risk.** Any feature correlated with IV will appear to predict
gaps without carrying one bit of private information. The only interesting
question is whether a feature predicts gaps beyond what IV already says - and
no test in this project has ever used that benchmark.

Reports IV's own AUC (the benchmark to beat) and breadth's AUC WITHIN strata of
entry IV.

Usage:  python3.12 study/spoor/iv_matched.py [win] [base]
"""
import bisect, csv, pathlib, random, statistics as st, sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 10
MIN_TOT, BASE_TOT = 100.0, 25.0

rows = list(csv.DictReader(open(H / "panel_signed.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_s"] = int(r["sessions_before"]); r["_k"] = float(r["strike"])
        r["_v"] = float(r["volume"] or 0)
        r["_bv"] = float(r["bid_volume"] or 0); r["_av"] = float(r["ask_volume"] or 0)
        r["_sp"] = float(r["spot"] or 0); r["_dte"] = int(r["dte"])
        r["_iv"] = float(r["iv"] or 0)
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
    wv, bv = defaultdict(float), defaultdict(float)
    ivs, net, tot = [], 0.0, 0.0
    ok_w = ok_b = False
    for r in rs:
        s = r["_s"]
        otm = (r["_k"] < r["_sp"]) if r["side"] == "P" else (r["_k"] > r["_sp"])
        if 1 <= s <= WIN:
            ok_w = True
            if otm and r["side"] == "P":
                wv[r["_k"]] += r["_v"]
                net += r["_av"] - r["_bv"]; tot += r["_av"] + r["_bv"]
            if s <= 2 and otm and r["_iv"] > 0:
                ivs.append(r["_iv"])
        elif WIN < s <= WIN + BASE:
            ok_b = True
            if otm and r["side"] == "P":
                bv[r["_k"]] += r["_v"]
    if not (ok_w and ok_b) or not ivs:
        return None
    act = [k for k, v in wv.items() if v >= MIN_TOT]
    new = [k for k in act if bv.get(k, 0.0) < BASE_TOT]
    return dict(P_new=len(new), P_act=len(act), iv=st.median(ivs),
                imb=net / tot if tot > 0 else 0.0)


sc = []
for key, rs in win.items():
    f = feats(rs)
    if f:
        f["grp"] = key[0]
        sc.append(f)
G = {g: [x for x in sc if x["grp"] == g] for g in
     ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL")}
C = G["CTRL"]
print(f"  scored with IV: UP {len(G['AMBUSH_UP'])}  DOWN {len(G['AMBUSH_DOWN'])}"
      f"  CTRL {len(C)}")


def auc(a, b):
    if not a or not b:
        return float("nan")
    a2 = sorted(a)
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


def ci(P, Cv, f, it=2000):
    random.seed(5)
    bs = []
    p = [x[f] for x in P]; c = [x[f] for x in Cv]
    for _ in range(it):
        bs.append(auc([random.choice(p) for _ in p],
                      [random.choice(c) for _ in c]))
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


print(f"\n  ENTRY IV by group (the market's own gap forecast)")
for g in ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL"):
    v = sorted(x["iv"] for x in G[g])
    print(f"    {g:<13} n={len(v):>3}  q1 {v[len(v)//4]:.2f}  "
          f"med {v[len(v)//2]:.2f}  q3 {v[3*len(v)//4]:.2f}")

print(f"\n  THE BENCHMARK: IV's own AUC - this is what a feature must BEAT")
for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
    a = auc([x["iv"] for x in G[g]], [x["iv"] for x in C])
    lo, hi = ci(G[g], C, "iv")
    print(f"    IV alone vs CTRL, {g:<13} AUC {a:.3f} [{lo:.2f}, {hi:.2f}]")

print(f"\n  BREADTH WITHIN STRATA OF ENTRY IV (does it add anything?)")
allv = sorted(x["iv"] for x in sc)
cuts = [allv[int(q * len(allv))] for q in (.33, .67)]
print(f"    IV tercile cuts: {cuts[0]:.2f}, {cuts[1]:.2f}")


def terc(v):
    return sum(1 for c in cuts if v > c)


for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
    print(f"    {g}")
    num = den = 0.0
    for t in range(3):
        P = [x for x in G[g] if terc(x["iv"]) == t]
        Cc = [x for x in C if terc(x["iv"]) == t]
        if len(P) < 8 or len(Cc) < 8:
            print(f"      IV tercile {t}  POS {len(P):>3} CTRL {len(Cc):>3}  thin")
            continue
        a = auc([x["P_new"] for x in P], [x["P_new"] for x in Cc])
        lo, hi = ci(P, Cc, "P_new")
        num += a * len(P); den += len(P)
        print(f"      IV tercile {t}  POS {len(P):>3} CTRL {len(Cc):>3}  "
              f"P_new AUC {a:.3f} [{lo:.2f}, {hi:.2f}]")
    if den:
        print(f"      IV-matched pooled AUC (POS-weighted) {num/den:.3f}")
