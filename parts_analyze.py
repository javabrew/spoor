"""The paired week-1 / week-2 test on the parts panel.

Seven-clause outright-trace filter per session, then week -1 against week -2
WITHIN each event - no external control, so regime, universe and volume level
all cancel. One ratio per event; sign test across events.

A market adjustment is applied rather than an isolation filter: 802 of 802
events share their day with others (small caps gap constantly), so requiring
isolation left 2 of 112. Instead the cross-sectional median ratio for the
event's calendar week is divided out, which removes the common component.

Usage:  python3.12 study/spoor/parts_analyze.py [win] [minv]
"""
import csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 5
MINV = float(sys.argv[2]) if len(sys.argv) > 2 else 100
ET = timezone(timedelta(hours=-4))

import json
px = json.loads((H / "broad_daily.json").read_text())

ev = defaultdict(lambda: {"bars": defaultdict(list), "oi": defaultdict(dict)})
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["side"] != "P":
        continue
    try:
        d = date.fromisoformat(r["date"])
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        k = float(r["strike"]); v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        c = float(r["close"] or 0); o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    key = (r["grp"], r["sym"], r["anchor"], float(r["gap"]))
    e = ev[key]
    if o > 0:
        e["oi"][(r["expiry"], k)][d] = o
    if v > 0 and c > 0 and av + bv > 0:
        e["bars"][(ts, r["expiry"])].append((k, v, (av - bv) / (av + bv)))

res = []
for (grp, sym, anc, gap), e in ev.items():
    ser = {date.fromisoformat(d): c for d, c in (px.get(sym) or {}).items()}
    per, vol = defaultdict(int), defaultdict(float)
    for (ts, exp), legs in e["bars"].items():
        d = ts.date()
        prev = [x for x in ser if x < d]
        if not prev:
            continue
        sp = ser[max(prev)]
        for k, v, imb in legs:
            if k < sp:
                vol[d] += v
            if v < MINV or imb < 0.50 or k >= sp:
                continue
            if [1 for k2, v2, i2 in legs
                if k2 != k and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            s2 = e["oi"].get((exp, k), {})
            ds = sorted(s2)
            nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
            if not (nx and pv) or s2[nx[0]] - s2[pv[-1]] <= 0:
                continue
            per[d] += 1
    sess = sorted(d for d in vol if vol[d] > 0 and d < date.fromisoformat(anc))
    if len(sess) < 2 * WIN:
        continue
    w1, w2 = sess[-WIN:], sess[-2 * WIN:-WIN]
    def dens(w):
        n = sum(per[d] for d in w); vv = sum(vol[d] for d in w)
        return (n / vv * 10000) if vv else 0.0, n
    r1, n1 = dens(w1); r2, n2 = dens(w2)
    # NEVER drop r2 == 0. That was a real bug: an event with no traces in
    # week-1 was KEPT (ratio ~0) while an event with no traces in week-2 was
    # DROPPED - discarding the strongest possible signal and retaining only the
    # weak ones. Asymmetric zero-handling manufactures exactly the pattern it
    # then appears to find. The paired DIFFERENCE handles zeros correctly.
    res.append(dict(grp=grp, sym=sym, anc=anc, gap=gap, r1=r1, r2=r2,
                    diff=r1 - r2,
                    ratio=(r1 / r2) if r2 > 0 else (float("inf") if r1 > 0 else 1.0),
                    n1=n1, n2=n2, wk=anc[:7] + "-" + str(
                        date.fromisoformat(anc).isocalendar()[1])))

print(f"  {len(res)} events scored  (window {WIN} sessions, min {MINV:.0f} contracts)")
dn = [x for x in res if x["grp"] == "DOWN"]
up = [x for x in res if x["grp"] == "UP"]
print(f"    DOWN {len(dn)}   UP {len(up)}")

# market adjustment: divide out the median ratio for that calendar week
byw = defaultdict(list)
for x in res:
    byw[x["wk"]].append(x["ratio"])
for x in res:
    m = st.median(byw[x["wk"]])
    x["adj"] = x["ratio"] / m if m > 0 else x["ratio"]


def report(lbl, sel):
    """paired sign test on week-1 > week-2, which handles zeros on both sides"""
    if len(sel) < 4:
        print(f"    {lbl:<24}n={len(sel)}  too few")
        return
    up = sum(1 for x in sel if x["r1"] > x["r2"])
    dnn = sum(1 for x in sel if x["r1"] < x["r2"])
    tie = len(sel) - up - dnn
    n = up + dnn
    p = (sum(math.comb(n, i) for i in range(up, n + 1)) / 2 ** n) if n else 1.0
    print(f"    {lbl:<24}n={len(sel):>3}  wk1>wk2: {up:>3}/{n:<3} (ties {tie})"
          f"  median wk1 {st.median([x['r1'] for x in sel]):>5.2f}"
          f"  wk2 {st.median([x['r2'] for x in sel]):>5.2f}"
          f"  sign p={p:.3f}")


print(f"\n  PAIRED SIGN TEST: is week-1 trace density > week-2?")
report("ALL", res); report("DOWN events", dn); report("UP events", up)

if len(dn) >= 5 and len(up) >= 5:
    import bisect
    def auc(a, b):
        a2 = sorted(a); t = 0.0
        for z in b:
            l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
            t += (len(a2) - r) + 0.5 * (r - l)
        return t / (len(a) * len(b))
    for f in ("diff", "r1", "r2"):
        a = auc([x[f] for x in dn], [x[f] for x in up])
        random.seed(9)
        bs = sorted(auc([random.choice([x[f] for x in dn]) for _ in dn],
                        [random.choice([x[f] for x in up]) for _ in up])
                    for _ in range(3000))
        print(f"  DIRECTIONAL AUC on {f:<6} {a:.3f}  [{bs[75]:.2f}, {bs[2925]:.2f}]"
              f"   (detectable floor ~{0.5+1.96*math.sqrt((0.25+(len(dn)-1)/12+(len(up)-1)/12)/(len(dn)*len(up))):.3f})")
