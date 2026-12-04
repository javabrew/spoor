"""Is the signal stronger in SMALLER names? "GOOG may be too big for spoor."

The camouflage argument is arithmetic: an informed trade of fixed size is 1% of
GOOG's 45,000-contract earnings eve and half of a small cap's 1,000-contract
day. If that is what drives detectability, d_persist should discriminate better
where the tape is thin.

Splits the 53 intraday cases by total option volume in the measurement span and
computes d_persist's AUC (DOWN vs UP) within each tercile.

Usage:  python3.12 study/spoor/size_effect.py [win]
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
        r["_v"] = float(r["volume"] or 0)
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
    o, vol = {}, 0.0
    for side in ("P", "C"):
        bars = defaultdict(float)
        for r in rs:
            if r["side"] != side:
                continue
            bars[r["_ts"]] += r["_av"] - r["_bv"]
            vol += r["_v"]
        sg = list(bars.values())
        ta = sum(abs(x) for x in sg) or 1.0
        o[side] = sum(sg) / ta
    return dict(dper=o.get("P", 0) - o.get("C", 0), vol=vol)


sc = []
for key, rs in case.items():
    f = feats(rs)
    if f:
        f["grp"] = key[0]
        f["sym"] = key[1]
        sc.append(f)
U = [x for x in sc if x["grp"] == "AMBUSH_UP"]
Dn = [x for x in sc if x["grp"] == "AMBUSH_DOWN"]
print(f"  {len(U)} UP, {len(Dn)} DOWN")
v = sorted(x["vol"] for x in sc)
print(f"  span option volume: q1 {v[len(v)//4]:,.0f}  med {v[len(v)//2]:,.0f}"
      f"  q3 {v[3*len(v)//4]:,.0f}  max {v[-1]:,.0f}")
print(f"  for scale, GOOG's pre-earnings span was 482,184 contracts")


def auc(a, b):
    a2 = sorted(a)
    n = 0.0
    for x in b:
        l = bisect.bisect_left(a2, x); r = bisect.bisect_right(a2, x)
        n += (len(a2) - r) + 0.5 * (r - l)
    return n / (len(a) * len(b))


cuts = [v[int(q * len(v))] for q in (.34, .67)]


def terc(x):
    return sum(1 for c in cuts if x > c)


print(f"\n  d_persist AUC (predicting DOWN) BY TAPE SIZE")
print(f"    tercile cuts {cuts[0]:,.0f} / {cuts[1]:,.0f} contracts")
print(f"    {'tercile':<10}{'DOWN':>6}{'UP':>5}{'median vol':>13}{'AUC':>8}{'95% CI':>16}")
print("    " + "-" * 60)
random.seed(31)
for t, lbl in ((0, "THIN"), (1, "mid"), (2, "HEAVY")):
    d = [x["dper"] for x in Dn if terc(x["vol"]) == t]
    u = [x["dper"] for x in U if terc(x["vol"]) == t]
    mv = st.median([x["vol"] for x in sc if terc(x["vol"]) == t])
    if len(d) < 3 or len(u) < 3:
        print(f"    {lbl:<10}{len(d):>6}{len(u):>5}{mv:>13,.0f}      too thin")
        continue
    a = auc(d, u)
    bs = sorted(auc([random.choice(d) for _ in d],
                    [random.choice(u) for _ in u]) for _ in range(3000))
    print(f"    {lbl:<10}{len(d):>6}{len(u):>5}{mv:>13,.0f}{a:>8.3f}"
          f"  [{bs[75]:.2f}, {bs[2925]:.2f}]")
print(f"\n  HOW BIG IS AN INFORMED TRADE RELATIVE TO THE TAPE?")
print(f"    a 500-contract position as a share of the span's volume:")
for lbl, vv in (("thinnest quartile", v[len(v)//4]), ("median case", v[len(v)//2]),
                ("heaviest quartile", v[3*len(v)//4]), ("GOOG", 482184.0)):
    print(f"      {lbl:<20}{500/vv:>7.2%}")
