"""DISSENT: separating informed flow from the crowd, probabilistically.

The user's framing, 2026-11-01: "the entire concept of Spoor is that someone
knows something directionally. It is possible that preannouncement crowd thinks
other direction (GOOG). But we need to find a way to separate 'informed' from
'crowd' probabilistically."

That explains every null tonight. Aggregate signed flow measures the CROWD -
retail, dealers hedging, holders writing premium - and the informed are a small
minority inside it. So net imbalance is the crowd's direction, which is why it
scored 0.543. GOOG proves the net can point the WRONG way: puts were net SOLD
(a bullish majority) and the stock fell 12.5%.

So the feature cannot be the net. It has to survive being outvoted.

CONVICTION, per wing: sum the per-strike net flow over strikes being BOUGHT and
over strikes being SOLD, separately, instead of letting them cancel. A minority
persistently buying puts while the wing overall is sold is invisible in the net
and fully visible here.

    put_buy    sum of POSITIVE per-strike nets on the put wing / total flow
    call_sell  sum of NEGATIVE per-strike nets on the call wing / total flow
    bear       put_buy + call_sell      (both are bearish positions)
    bull       call_buy + put_sell
    d_convict  bear - bull              the directional feature

DISSENT proper: the minority side's weight when it runs AGAINST that wing's own
aggregate - conviction that is actively being outvoted.

Baseline to beat: d_persist, the net-based feature, at AUC 0.728.

Usage:  python3.12 study/spoor/dissent_test.py [win]
"""
import bisect, csv, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import datetime

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7

rows = list(csv.DictReader(open(H / "panel_intra.csv")))
case = defaultdict(list)
for r in rows:
    try:
        r["_k"] = float(r["strike"]); r["_v"] = float(r["volume"] or 0)
        r["_bv"] = float(r["bid_volume"] or 0); r["_av"] = float(r["ask_volume"] or 0)
        r["_ts"] = datetime.fromisoformat(r["ts"])
    except (TypeError, ValueError):
        continue
    case[(r["grp"], r["sym"], r["anchor"])].append(r)


def feats(rs):
    anchor = rs[0]["anchor"]
    days = sorted({r["date"] for r in rs if r["date"] < anchor})
    if len(days) < 3:
        return None
    span = set(days[-WIN:])
    rs = [r for r in rs if r["date"] in span]
    if not rs:
        return None
    o = {}
    for side in ("P", "C"):
        sub = [r for r in rs if r["side"] == side]
        knet, kabs = defaultdict(float), defaultdict(float)
        bars = defaultdict(float)
        for r in sub:
            knet[r["_k"]] += r["_av"] - r["_bv"]
            kabs[r["_k"]] += r["_av"] + r["_bv"]
            bars[r["_ts"]] += r["_av"] - r["_bv"]
        tot = sum(kabs.values())
        if tot <= 0:
            for n in ("buy", "sell", "net", "dissent", "nconv", "persist"):
                o[f"{side}_{n}"] = 0.0
            continue
        buy = sum(v for v in knet.values() if v > 0)
        sell = -sum(v for v in knet.values() if v < 0)
        agg = sum(knet.values())
        o[f"{side}_buy"] = buy / tot
        o[f"{side}_sell"] = sell / tot
        o[f"{side}_net"] = agg / tot
        # dissent: the minority side's weight, when it opposes the aggregate
        o[f"{side}_dissent"] = (buy / tot) if agg < 0 else (sell / tot)
        # how concentrated the buying is: top strike's share of it
        pos = sorted((v for v in knet.values() if v > 0), reverse=True)
        o[f"{side}_nconv"] = (pos[0] / buy) if buy > 0 and pos else 0.0
        # net-based persistence, the baseline feature
        sg = list(bars.values())
        ta = sum(abs(x) for x in sg) or 1.0
        o[f"{side}_persist"] = sum(sg) / ta
    o["bear"] = o["P_buy"] + o["C_sell"]
    o["bull"] = o["C_buy"] + o["P_sell"]
    o["d_convict"] = o["bear"] - o["bull"]
    o["d_dissent"] = o["P_dissent"] - o["C_dissent"]
    o["d_net"] = o["P_net"] - o["C_net"]
    o["d_persist"] = o["P_persist"] - o["C_persist"]
    return o


sc = []
for key, rs in case.items():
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
        l = bisect.bisect_left(a2, v); r = bisect.bisect_right(a2, v)
        n += (len(a2) - r) + 0.5 * (r - l)
    return n / (len(a) * len(b))


FE = [("d_persist", "NET persistence (baseline)"),
      ("d_net", "NET imbalance"),
      ("d_convict", "CONVICTION (buy/sell split, no cancelling)"),
      ("d_dissent", "DISSENT (minority vs its own aggregate)"),
      ("P_buy", "put-wing conviction BUYING alone"),
      ("C_sell", "call-wing conviction SELLING alone")]
print(f"\n  DOES IT PREDICT **DOWN**?  (0.5 = nothing, n={len(sc)})")
print(f"    {'feature':<42}{'AUC':>7}{'95% CI':>16}")
print("    " + "-" * 66)
random.seed(606)
for f, lbl in FE:
    d = [x[f] for x in Dn]; u = [x[f] for x in U]
    a = auc(d, u)
    bs = sorted(auc([random.choice(d) for _ in d],
                    [random.choice(u) for _ in u]) for _ in range(4000))
    lo, hi = bs[100], bs[3899]
    sig = " *" if (lo > 0.5 or hi < 0.5) else ""
    print(f"    {lbl:<42}{a:>7.3f}  [{lo:.2f}, {hi:.2f}]{sig}")
print(f"\n  medians")
print(f"    {'feature':<42}{'DOWN':>9}{'UP':>9}")
for f, lbl in FE:
    print(f"    {lbl:<42}{st.median([x[f] for x in Dn]):>9.3f}"
          f"{st.median([x[f] for x in U]):>9.3f}")
print(f"\n  6 features tested, so ~0.3 false positives at 95% are expected")
