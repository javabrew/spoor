"""The 2x2: RAMP (puts) and RAMP(C) (calls), on DOWN and UP cases.

The user: "Up case measures what? It should measure CALLS, right?" Correct, and
it exposes that the earlier table filled only one column. An informed bull buys
CALLS; put RAMP before a rally tests nothing about informed buying - it is a
specificity check, not the directional test.

              PUT RAMP        CALL RAMP
  DOWN      should ramp      should not
  UP        should not       should ramp

The diagonal is the signal. The off-diagonal is the control, and it comes free.
Both wings were already collected by parts.py.

A TRACE on the call wing mirrors the put one: OTM call (strike > spot),
>= $25k of premium in the bar, most of it at the ASK, no offsetting sale in
another strike that bar, open interest created and still present at the event.

Usage:  python3.12 study/spoor/ramp_2x2.py [min_prem] [min_span_prem]
"""
import csv, json, math, pathlib, random, statistics as st, bisect
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
ET = timezone(timedelta(hours=-4))
import sys
MD = float(sys.argv[1]) if len(sys.argv) > 1 else 25000
FLOOR = float(sys.argv[2]) if len(sys.argv) > 2 else 250000

px = json.loads((H / "broad_daily.json").read_text())
ev = defaultdict(lambda: {"b": defaultdict(list), "oi": defaultdict(dict)})
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"])
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        k = float(r["strike"]); v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        c = float(r["close"] or 0); o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    key = (r["grp"], r["sym"], r["anchor"])
    e = ev[key]
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if v > 0 and c > 0 and av + bv > 0:
        e["b"][(ts, r["expiry"], r["side"])].append((k, v, (av - bv) / (av + bv), c))


def ramp(e, sym, anchor, side):
    ser = {date.fromisoformat(a): c for a, c in (px.get(sym) or {}).items()}
    per, prem = defaultdict(int), defaultdict(float)
    for (ts, exp, sd), legs in e["b"].items():
        if sd != side:
            continue
        d = ts.date()
        prev = [x for x in ser if x < d]
        if not prev:
            continue
        sp = ser[max(prev)]
        for k, v, imb, c in legs:
            otm = (k < sp) if side == "P" else (k > sp)
            if not otm:
                continue
            prem[d] += v * c * 100
            if v * c * 100 < MD or imb < 0.50:
                continue
            if [1 for k2, v2, i2, _ in legs
                if k2 != k and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            s2 = e["oi"].get((side, exp, k), {})
            ds = sorted(s2)
            nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
            if not (nx and pv) or s2[nx[0]] - s2[pv[-1]] <= 0:
                continue
            per[d] += 1
    sess = sorted(d for d in prem if prem[d] > 0 and d < date.fromisoformat(anchor))
    if len(sess) < 10:
        return None
    w1, w2 = sess[-5:], sess[-10:-5]
    p1 = sum(prem[d] for d in w1); p2 = sum(prem[d] for d in w2)
    # MINIMUM PREMIUM IN BOTH WEEKS - without it the extremes come from the
    # thinnest denominators (ARGX topped the list on a $14,380 week-2 base)
    if p1 < FLOOR or p2 < FLOOR:
        return None
    return (sum(per[d] for d in w1) / p1 * 1e6) - (sum(per[d] for d in w2) / p2 * 1e6)


rows = []
for (grp, sym, anc), e in ev.items():
    rp = ramp(e, sym, anc, "P")
    rc = ramp(e, sym, anc, "C")
    if rp is None and rc is None:
        continue
    rows.append(dict(grp=grp, sym=sym, anc=anc, P=rp, C=rc))

print(f"  min trace premium ${MD:,.0f}   min span premium ${FLOOR:,.0f}")
print(f"  {len(rows)} cases with at least one wing scored")


def sg(sel, f):
    v = [x[f] for x in sel if x[f] is not None]
    a = sum(1 for z in v if z > 0)
    b = sum(1 for z in v if z < 0)
    n = a + b
    p = (sum(math.comb(n, i) for i in range(a, n + 1)) / 2 ** n) if n else 1.0
    return f"{a}/{n}", p, (st.median(v) if v else 0), len(v)


print(f"\n  THE 2x2 - is RAMP positive?   (diagonal = signal, off = control)")
print(f"    {'':<14}{'PUT RAMP':>28}{'CALL RAMP':>28}")
print(f"    {'':<14}{'pos/n':>10}{'p':>8}{'median':>10}{'pos/n':>10}{'p':>8}{'median':>10}")
print("    " + "-" * 70)
for grp, lbl in (("DOWN", "DOWN cases"), ("UP", "UP cases")):
    sel = [x for x in rows if x["grp"] == grp]
    ap, pp, mp, np_ = sg(sel, "P")
    ac, pc, mc, nc = sg(sel, "C")
    print(f"    {lbl:<14}{ap:>10}{pp:>8.3f}{mp:>10.2f}{ac:>10}{pc:>8.3f}{mc:>10.2f}")

print(f"\n  the cells that should fire: DOWN/PUT and UP/CALL")
print(f"  the cells that should NOT:  DOWN/CALL and UP/PUT")

dn = [x for x in rows if x["grp"] == "DOWN"]
up = [x for x in rows if x["grp"] == "UP"]


def auc(a, b):
    a2 = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
        t += (len(a2) - r) + 0.5 * (r - l)
    return t / (len(a) * len(b))


print(f"\n  DIRECTIONAL: does PUT RAMP minus CALL RAMP separate DOWN from UP?")
d2 = [x["P"] - x["C"] for x in dn if x["P"] is not None and x["C"] is not None]
u2 = [x["P"] - x["C"] for x in up if x["P"] is not None and x["C"] is not None]
if len(d2) >= 5 and len(u2) >= 5:
    a = auc(d2, u2)
    random.seed(11)
    bs = sorted(auc([random.choice(d2) for _ in d2],
                    [random.choice(u2) for _ in u2]) for _ in range(3000))
    fl = 0.5 + 1.96 * math.sqrt((0.25 + (len(d2)-1)/12 + (len(u2)-1)/12)
                                / (len(d2) * len(u2)))
    print(f"    n {len(d2)} down vs {len(u2)} up   AUC {a:.3f}"
          f"  [{bs[75]:.2f}, {bs[2925]:.2f}]   luck band reaches {fl:.3f}")
    print(f"    medians:  DOWN {st.median(d2):+.2f}   UP {st.median(u2):+.2f}")
