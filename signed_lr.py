"""The AMBUSH 2x2, reported as TWO SEPARATE STAGES. No combined product.

STAGE 1 - "is something coming"  : BREADTH, direction-agnostic. Cumulative
          ladder - strikes dormant across a 10-session baseline that trade real
          size in the 7-to-1 window. Tuned for RECALL, since stage 2 does the
          discriminating; optimising stage 1 for likelihood ratio is a mistake
          when a second stage exists.
STAGE 2 - "which way"            : SIGNED FLOW from bid_volume/ask_volume.
          Volume at the ask is buyer-initiated, at the bid seller-initiated.
          bearish = puts bought and/or calls sold. bullish = its mirror.

Both stages are reported for BOTH segments. The OFF-DIAGONAL cells are the
point: a signal that fires on AMBUSH_UP and AMBUSH_DOWN alike is not
directional, and breadth has never been asked that question - its 3.90 was
measured against QUIET controls only.

Thresholds are set at a PERCENTILE OF THE CONTROL DISTRIBUTION, so specificity
is fixed by construction and LR+ = recall / (1 - specificity). That makes
features with different units comparable.

Usage:  python3.12 study/spoor/signed_lr.py [win] [base]
"""
import csv, math, pathlib, random, statistics as st, sys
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
        r["_v"] = float(r["volume"] or 0); r["_c"] = float(r["close"] or 0)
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
    order = [(e, d) for e, d in sorted(at0.items(), key=lambda kv: kv[1]) if d >= 1]
    if not order:
        return set()
    keep = [order[0]]
    if order[0][1] <= 5 and len(order) > 1:
        keep.append(order[1])
    return {e for e, _ in keep}


def feats(rs):
    exps = pick_expiries(rs)
    if not exps:
        return None
    rs = [r for r in rs if r["expiry"] in exps]
    wv = {"P": defaultdict(float), "C": defaultdict(float)}
    bvv = {"P": defaultdict(float), "C": defaultdict(float)}
    net = {"P": 0.0, "C": 0.0}
    tot = {"P": 0.0, "C": 0.0}
    iv0 = []
    sp_w, sp_b = [], []
    for r in rs:
        s, side = r["_s"], r["side"]
        otm_w = (r["_k"] < r["_sp"]) if side == "P" else (r["_k"] > r["_sp"])
        if 1 <= s <= WIN:
            sp_w.append(r["_sp"])
            if otm_w:
                wv[side][r["_k"]] += r["_v"]
                net[side] += r["_av"] - r["_bv"]
                tot[side] += r["_av"] + r["_bv"]
            if s == 1 and otm_w and r["_iv"] > 0:
                iv0.append(r["_iv"])
        elif WIN < s <= WIN + BASE:
            sp_b.append(r["_sp"])
            if otm_w:
                bvv[side][r["_k"]] += r["_v"]
    if not sp_w or not sp_b:
        return None
    o = {}
    for side in ("P", "C"):
        act = [k for k, v in wv[side].items() if v >= MIN_TOT]
        new = [k for k in act if bvv[side].get(k, 0.0) < BASE_TOT]
        o[f"{side}_new"] = len(new)
        o[f"{side}_act"] = len(act)
        o[f"{side}_imb"] = net[side] / tot[side] if tot[side] > 0 else 0.0
        o[f"{side}_net"] = net[side]
    o["breadth_any"] = o["P_new"] + o["C_new"]
    o["bearish_imb"] = o["P_imb"] - o["C_imb"]
    o["bullish_imb"] = o["C_imb"] - o["P_imb"]
    o["bearish_net"] = o["P_net"] - o["C_net"]
    o["bullish_net"] = o["C_net"] - o["P_net"]
    o["iv_entry"] = st.median(iv0) if iv0 else 0.0
    return o


sc = []
for key, rs in win.items():
    f = feats(rs)
    if f:
        f.update(grp=key[0], sym=key[1], anchor=key[2])
        sc.append(f)

G = {g: [x for x in sc if x["grp"] == g] for g in
     ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL")}
print(f"  window {WIN}-to-1, baseline {BASE}")
print(f"  scored:  AMBUSH_UP {len(G['AMBUSH_UP'])}   "
      f"AMBUSH_DOWN {len(G['AMBUSH_DOWN'])}   CTRL {len(G['CTRL'])}")
C = G["CTRL"]


def auc(a, b):
    """P(random a > random b), ties 0.5. Threshold-free, so it compares
    features without a cut being chosen. Against BOTH segments it is the
    cleanest statement of directionality: a non-directional signal reads above
    0.5 for both, a directional one only for its own."""
    import bisect
    if not a or not b:
        return float("nan")
    a2 = sorted(a)
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


def auc_table(title, features):
    print(f"\n  {title}")
    print(f"    {'feature':<16}{'AUC vs CTRL':>26}{'':>4}")
    print(f"    {'':<16}{'AMBUSH_UP':>13}{'AMBUSH_DOWN':>13}")
    print("    " + "-" * 44)
    random.seed(77)
    for f in features:
        cv = [x[f] for x in C]
        out = []
        for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
            P = [x[f] for x in G[g]]
            A = auc(P, cv)
            bs = []
            for _ in range(2000):
                pp = [random.choice(P) for _ in P]
                cc = [random.choice(cv) for _ in cv]
                bs.append(auc(pp, cc))
            bs.sort()
            out.append(f"{A:.3f} [{bs[int(.025*len(bs))]:.2f},"
                       f"{bs[int(.975*len(bs))]:.2f}]")
        print(f"    {f:<16}{out[0]:>13}{out[1]:>13}")


def lr_table(title, features, specs=(0.90, 0.95)):
    print(f"\n  {title}")
    print(f"    {'feature':<16}{'spec':>6}{'thr':>9}"
          f"{'UP rec':>8}{'UP LR':>7}{'DN rec':>8}{'DN LR':>7}")
    print("    " + "-" * 61)
    random.seed(44)
    for f in features:
        cv = sorted(x[f] for x in C)
        for spec in specs:
            thr = cv[min(len(cv) - 1, int(spec * len(cv)))]
            fpr = sum(1 for x in C if x[f] > thr) / len(C)
            if fpr <= 0:
                continue
            out = []
            for g in ("AMBUSH_UP", "AMBUSH_DOWN"):
                P = G[g]
                # sensitivity and recall are the SAME number, TP/(TP+FN) -
                # sensitivity is the diagnostic word, recall the IR word
                rec = sum(1 for x in P if x[f] > thr) / len(P) if P else 0
                L = rec / fpr if fpr > 0 else float("inf")
                out += [f"{rec:.2f}", f"{L:.2f}"]
            tv = f"{thr:.3f}" if abs(thr) < 100 else f"{thr:.0f}"
            print(f"    {f:<16}{1-fpr:>6.2f}{tv:>9}"
                  f"{out[0]:>8}{out[1]:>7}{out[2]:>8}{out[3]:>7}")


S1 = ["P_new", "C_new", "breadth_any"]
S2 = ["bearish_imb", "bullish_imb", "bearish_net", "bullish_net"]
lr_table("STAGE 1 - BREADTH ('is something coming'), direction-agnostic", S1)
auc_table("STAGE 1 - AUC (threshold-free)", S1)
lr_table("STAGE 2 - SIGNED FLOW ('which way')", S2)
auc_table("STAGE 2 - AUC (threshold-free). Off-diagonal is the "
          "directionality test", S2)

print(f"\n  RAW MEDIANS")
print(f"    {'group':<14}{'P_new':>7}{'C_new':>7}{'P_imb':>8}{'C_imb':>8}"
      f"{'bear_imb':>10}{'iv_entry':>10}")
for g in ("AMBUSH_UP", "AMBUSH_DOWN", "CTRL"):
    P = G[g]
    if not P:
        continue
    m = lambda f: st.median([x[f] for x in P])
    print(f"    {g:<14}{m('P_new'):>7.1f}{m('C_new'):>7.1f}{m('P_imb'):>8.2f}"
          f"{m('C_imb'):>8.2f}{m('bearish_imb'):>10.2f}{m('iv_entry'):>10.2f}")

# redundancy diagnostic - reported, NOT used to multiply anything
print(f"\n  REDUNDANCY CHECK (are the two stages measuring the same thing?)")
for g in ("AMBUSH_DOWN", "CTRL"):
    P = G[g]
    if len(P) < 10:
        continue
    xs = [x["P_new"] for x in P]; ys = [x["bearish_imb"] for x in P]
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** .5
    print(f"    {g:<14} corr(P_new, bearish_imb) = {num/den if den else 0:+.3f}"
          f"   n={len(P)}")
