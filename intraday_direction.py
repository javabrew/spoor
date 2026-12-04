"""THE INTRADAY DIRECTIONAL TEST: AMBUSH_UP vs AMBUSH_DOWN on 1h signed flow.

Why 1h can succeed where daily failed. A daily bar reports one net figure for
the session, so if informed buyers lift offers in three bars and market makers
sell it back across the rest, the daily net is ~0. The intraday pattern is
obvious and the daily aggregate is blind to it. The features below are the ones
that only exist once the session is split up:

  persist   sum(signed) / sum(|signed|) across bars. +1 means the same side
            pressed all window; 0 means offsetting flow that nets to nothing.
            THIS IS WHAT DAILY AGGREGATION DESTROYS.
  burst     largest single bar's |signed| as a share of total |signed| - one
            sweep versus a steady drip
  n_pos/neg bars net buying versus net selling: how one-sided in TIME
  late      share of signed flow in the session's final bars
  iv_elast  does IV rise on net-buying bars? demand lifts IV, supply sinks it,
            which separates a real bid from facilitation

All are computed per wing, and the directional feature is the PUT-minus-CALL
difference. Prior is ~0.42 down, so AUC 0.5 means no directional information.

Usage:  python3.12 study/spoor/intraday_direction.py [win_sessions]
"""
import bisect, csv, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import datetime

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 7

rows = list(csv.DictReader(open(H / "panel_intra.csv")))
win = defaultdict(list)
for r in rows:
    try:
        r["_k"] = float(r["strike"]); r["_v"] = float(r["volume"] or 0)
        r["_bv"] = float(r["bid_volume"] or 0); r["_av"] = float(r["ask_volume"] or 0)
        r["_iv"] = float(r["iv"] or 0)
        r["_ts"] = datetime.fromisoformat(r["ts"])
    except (TypeError, ValueError):
        continue
    win[(r["grp"], r["sym"], r["anchor"])].append(r)


def feats(rs):
    anchor = rs[0]["anchor"]
    days = sorted({r["date"] for r in rs if r["date"] < anchor})
    if len(days) < 3:
        return None
    keep = set(days[-WIN:])
    rs = [r for r in rs if r["date"] in keep]
    if not rs:
        return None
    o = {}
    for side in ("P", "C"):
        sub = [r for r in rs if r["side"] == side]
        bars = defaultdict(lambda: [0.0, 0.0, []])   # ts -> [sgn, absvol, ivs]
        for r in sub:
            b = bars[r["_ts"]]
            b[0] += r["_av"] - r["_bv"]
            b[1] += r["_av"] + r["_bv"]
            if r["_iv"] > 0:
                b[2].append(r["_iv"])
        seq = [(t, v[0], v[1], st.median(v[2]) if v[2] else None)
               for t, v in sorted(bars.items()) if v[1] > 0]
        if not seq:
            o[f"{side}_persist"] = 0.0
            o[f"{side}_burst"] = 0.0
            o[f"{side}_onesided"] = 0.0
            o[f"{side}_late"] = 0.0
            o[f"{side}_ivel"] = 0.0
            continue
        sg = [x[1] for x in seq]
        tot_abs = sum(abs(x) for x in sg) or 1.0
        o[f"{side}_persist"] = sum(sg) / tot_abs
        o[f"{side}_burst"] = max(abs(x) for x in sg) / tot_abs
        np_, nn = sum(1 for x in sg if x > 0), sum(1 for x in sg if x < 0)
        o[f"{side}_onesided"] = (np_ - nn) / max(1, np_ + nn)
        # last bar of each session
        bylast = defaultdict(list)
        for t, s_, a_, iv_ in seq:
            bylast[t.date()].append((t, s_))
        late = sum(max(v, key=lambda z: z[0])[1] for v in bylast.values())
        o[f"{side}_late"] = late / tot_abs
        # IV elasticity: correlation of bar signed flow with bar-to-bar IV change
        pts = [(s_, iv_) for t, s_, a_, iv_ in seq if iv_ is not None]
        if len(pts) >= 4:
            dv = [(pts[i][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts))]
            xs = [a for a, b in dv]; ys = [b for a, b in dv]
            mx, my = st.mean(xs), st.mean(ys)
            num = sum((a - mx) * (b - my) for a, b in dv)
            den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** .5
            o[f"{side}_ivel"] = num / den if den else 0.0
        else:
            o[f"{side}_ivel"] = 0.0
    for f in ("persist", "burst", "onesided", "late", "ivel"):
        o[f"d_{f}"] = o[f"P_{f}"] - o[f"C_{f}"]
    o["n_bars"] = len({r["_ts"] for r in rs})
    return o


sc = []
for key, rs in win.items():
    f = feats(rs)
    if f:
        f["grp"] = key[0]
        f["sym"] = key[1]
        sc.append(f)
U = [x for x in sc if x["grp"] == "AMBUSH_UP"]
Dn = [x for x in sc if x["grp"] == "AMBUSH_DOWN"]
print(f"  scored AMBUSH_UP {len(U)}   AMBUSH_DOWN {len(Dn)}"
      f"   prior {len(Dn)/max(1,len(U)+len(Dn)):.2f} down")
if sc:
    print(f"  1h bars per window: median {st.median([x['n_bars'] for x in sc]):.0f}")
if len(U) < 10 or len(Dn) < 10:
    print("  too few windows scored")
    sys.exit()


def auc(a, b):
    a2 = sorted(a)
    n = 0.0
    for v in b:
        lo = bisect.bisect_left(a2, v); hi = bisect.bisect_right(a2, v)
        n += (len(a2) - hi) + 0.5 * (hi - lo)
    return n / (len(a) * len(b))


FE = ["d_persist", "P_persist", "C_persist", "d_burst", "d_onesided",
      "P_onesided", "d_late", "d_ivel", "P_ivel"]
print(f"\n  DOES IT PREDICT **DOWN** RATHER THAN UP?  (0.5 = nothing)")
print(f"    {'feature':<14}{'AUC':>7}{'95% CI':>16}{'DOWN med':>11}{'UP med':>10}")
print("    " + "-" * 59)
random.seed(202)
best = None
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
    if best is None or abs(a - 0.5) > abs(best[1] - 0.5):
        best = (f, a, lo, hi)
    print(f"    {f:<14}{a:>7.3f}  [{lo:.2f}, {hi:.2f}]{st.median(d):>11.3f}"
          f"{st.median(u):>10.3f} {sig}")
print(f"\n  strongest: {best[0]}  AUC {best[1]:.3f} [{best[2]:.2f}, {best[3]:.2f}]")
print(f"  detection floor at this sample is about "
      f"{0.5 + 1.96*((0.25+(len(U)-1)/12+(len(Dn)-1)/12)/(len(U)*len(Dn)))**0.5:.3f}"
      f" - anything below it is unresolvable, not absent")
print(f"  9 features tested, so ~0.45 false positives at 95% are expected")
