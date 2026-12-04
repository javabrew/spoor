"""THE DIRECTIONAL TEST: AMBUSH_UP vs AMBUSH_DOWN. No controls.

The user, 2026-10-31: "IV is 2 directional. If we are right directionally it
would render spoor victorious."

That is the crux and it inverts everything. IV at 0.816 says a big move is
coming and charges for the MAGNITUDE in the premium - it is direction-agnostic,
exactly like breadth. A fairly priced straddle means magnitude carries NO edge.
The market is roughly neutral on which way, so DIRECTION is the only thing that
can be edge, and its value scales with IV: a correct call in a 0.80-IV name is
worth far more than in a 0.30-IV one.

So high IV is the hunting ground, not the obstacle - and every test run today
asked the wrong question. Event-vs-CONTROL is "is something coming", which IV
answers better and for free. This asks event-vs-EVENT: given a big move
happened, can anything predict the SIGN?

Prior is near 50/50, so AUC 0.5 means no directional information at all.

Usage:  python3.12 study/spoor/direction_test.py [win] [base]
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
        r["_v"] = float(r["volume"] or 0); r["_c"] = float(r["close"] or 0)
        r["_bv"] = float(r["bid_volume"] or 0); r["_av"] = float(r["ask_volume"] or 0)
        r["_sp"] = float(r["spot"] or 0); r["_dte"] = int(r["dte"])
        r["_iv"] = float(r["iv"] or 0); r["_oi"] = float(r["open_interest"] or 0)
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
    wv = {"P": defaultdict(float), "C": defaultdict(float)}
    bvv = {"P": defaultdict(float), "C": defaultdict(float)}
    net = {"P": 0.0, "C": 0.0}; tot = {"P": 0.0, "C": 0.0}
    prem = {"P": 0.0, "C": 0.0}; vol = {"P": 0.0, "C": 0.0}
    oi_new = {"P": 0.0, "C": 0.0}
    iv_w = {"P": [], "C": []}
    for r in rs:
        s, side = r["_s"], r["side"]
        otm = (r["_k"] < r["_sp"]) if side == "P" else (r["_k"] > r["_sp"])
        if not otm:
            continue
        if 1 <= s <= WIN:
            wv[side][r["_k"]] += r["_v"]
            net[side] += r["_av"] - r["_bv"]; tot[side] += r["_av"] + r["_bv"]
            prem[side] += r["_v"] * r["_c"] * 100
            vol[side] += r["_v"]
            if r["_iv"] > 0:
                iv_w[side].append(r["_iv"])
        elif WIN < s <= WIN + BASE:
            bvv[side][r["_k"]] += r["_v"]
    o = {}
    for side in ("P", "C"):
        act = [k for k, v in wv[side].items() if v >= MIN_TOT]
        new = [k for k in act if bvv[side].get(k, 0.0) < BASE_TOT]
        o[f"{side}_new"] = len(new)
        o[f"{side}_imb"] = net[side] / tot[side] if tot[side] > 0 else 0.0
        o[f"{side}_prem"] = prem[side]
        o[f"{side}_vol"] = vol[side]
        o[f"{side}_iv"] = st.median(iv_w[side]) if iv_w[side] else 0.0
    if o["P_vol"] + o["C_vol"] <= 0:
        return None
    o["new_diff"] = o["P_new"] - o["C_new"]
    o["imb_diff"] = o["P_imb"] - o["C_imb"]
    o["prem_share_P"] = o["P_prem"] / (o["P_prem"] + o["C_prem"]) \
        if o["P_prem"] + o["C_prem"] > 0 else 0.5
    o["vol_share_P"] = o["P_vol"] / (o["P_vol"] + o["C_vol"])
    o["skew"] = o["P_iv"] - o["C_iv"]
    o["net_delta_proxy"] = (o["C_imb"] * o["C_vol"] - o["P_imb"] * o["P_vol"])
    return o


sc = []
for key, rs in win.items():
    if key[0] == "CTRL":
        continue
    f = feats(rs)
    if f:
        f["grp"] = key[0]
        sc.append(f)
U = [x for x in sc if x["grp"] == "AMBUSH_UP"]
Dn = [x for x in sc if x["grp"] == "AMBUSH_DOWN"]
print(f"  AMBUSH_UP {len(U)}   AMBUSH_DOWN {len(Dn)}"
      f"   prior {len(Dn)/(len(U)+len(Dn)):.2f} down")


def auc(a, b):
    a2 = sorted(a)
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


FE = ["P_new", "C_new", "new_diff", "P_imb", "C_imb", "imb_diff",
      "prem_share_P", "vol_share_P", "skew", "net_delta_proxy"]
print(f"\n  DOES THE FEATURE PREDICT **DOWN** RATHER THAN UP?")
print(f"  AUC = P(feature higher before a crash than before a rally). "
      f"0.5 = no directional info.")
print(f"    {'feature':<17}{'AUC':>7}{'95% CI':>16}{'DOWN med':>11}{'UP med':>10}")
print("    " + "-" * 62)
random.seed(101)
res = []
for f in FE:
    d = [x[f] for x in Dn]; u = [x[f] for x in U]
    a = auc(d, u)
    bs = []
    for _ in range(4000):
        bs.append(auc([random.choice(d) for _ in d],
                      [random.choice(u) for _ in u]))
    bs.sort()
    lo, hi = bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]
    sig = "*" if (lo > 0.5 or hi < 0.5) else ""
    res.append((abs(a - 0.5), f, a, lo, hi))
    print(f"    {f:<17}{a:>7.3f}  [{lo:.2f}, {hi:.2f}]{st.median(d):>11.3f}"
          f"{st.median(u):>10.3f} {sig}")
res.sort(reverse=True)
print(f"\n  strongest directional feature: {res[0][1]}  AUC {res[0][2]:.3f} "
      f"[{res[0][3]:.2f}, {res[0][4]:.2f}]")
