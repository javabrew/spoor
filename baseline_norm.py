"""Normalise against the name's OWN BASELINE weeks, not against week 2.

The user: "if volume naturally rises in the last week we should account for
that (in the denominator?)"

Partly already done. bear_share divides by the SAME week's total flow, so the
natural rise is in the denominator already - which is exactly why the share sat
at 0.49 in both DOWN and UP cases. There was no imbalance left once the level
was divided out.

What that does NOT do is separate "the earnings week is busy for everyone" from
"THIS name's earnings week is unusually busy". A week-2 comparison cannot,
because week 2 is already inside the pre-earnings ramp. So here the reference is
the name's own baseline:

    w1   = sessions  -1 .. -5     the final pre-release week
    w2   = sessions  -6 .. -10
    base = sessions -11 .. -15    the quiet reference

Three things reported:
  GROWTH     total OTM flow, w1 / base - the rise the user is asking about
  TILT       bear_share(w1) - bear_share(base) - directional, level removed
  PUT/CALL   each wing's net flow growth, and the difference between them

Direction is tested DOWN vs UP with AUC against the luck band and a 5,000-draw
permutation, never off a p-value alone.

Usage:  python3.12 study/spoor/baseline_norm.py [panel.csv] [oi_on]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")
OION = (sys.argv[2].lower() in ("1", "true", "on")) if len(sys.argv) > 2 else False

ev = defaultdict(lambda: {"b": [], "oi": defaultdict(dict),
                          "eq": ([], []), "pre": "", "gap": 0.0})
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if r["side"] == "EQ":
        if c > 0:
            e["eq"][0].append(ts); e["eq"][1].append(c)
        continue
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if c > 0 and (av + bv) > 0:
        e["b"].append((ts, d, r["expiry"], r["side"], k, av, bv, c))
for e in ev.values():
    z = sorted(zip(*e["eq"])) if e["eq"][0] else []
    e["eq"] = ([a for a, _ in z], [b for _, b in z])


def spot_at(e, ts):
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def oi_rose(e, side, exp, k, d):
    s2 = e["oi"].get((side, exp, k), {})
    ds = sorted(s2)
    nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
    return bool(nx and pv) and s2[nx[0]] - s2[pv[-1]] > 0


def panel(e):
    """per-session put/call ask and bid dollars, OTM, pre-release only"""
    pa, pb, ca, cb = (defaultdict(float) for _ in range(4))
    pre = date.fromisoformat(e["pre"])
    for ts, d, exp, side, k, av, bv, c in e["b"]:
        if d > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        if OION and not oi_rose(e, side, exp, k, d):
            continue
        if side == "P":
            pa[d] += av * c * 100; pb[d] += bv * c * 100
        else:
            ca[d] += av * c * 100; cb[d] += bv * c * 100
    days = sorted({d for m in (pa, pb, ca, cb) for d in m}
                  & {d for d in set(pa) | set(pb) | set(ca) | set(cb)})
    days = [d for d in sorted(set(pa) | set(pb) | set(ca) | set(cb))
            if (pa[d] + pb[d] + ca[d] + cb[d]) > 0 and d <= pre]
    if len(days) < 15:
        return None
    w1, base = days[-5:], days[-15:-10]
    def agg(ws):
        return (sum(pa[d] for d in ws), sum(pb[d] for d in ws),
                sum(ca[d] for d in ws), sum(cb[d] for d in ws))
    return agg(w1), agg(base)


def sh(a):
    pa, pb, ca, cb = a
    bear, bull = pa + cb, ca + pb
    return (bear / (bear + bull)) if bear + bull > 0 else None


def auc(a, b):
    a2 = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
        t += (len(a2) - r) + 0.5 * (r - l)
    return t / (len(a) * len(b))


def test(lbl, dn, up, seed=5):
    if len(dn) < 8 or len(up) < 8:
        print(f"    {lbl:<28} too few ({len(dn)} vs {len(up)})")
        return
    a = auc(dn, up)
    fl = 0.5 + 1.96 * math.sqrt((0.25 + (len(dn)-1)/12 + (len(up)-1)/12)
                                / (len(dn) * len(up)))
    pool = dn + up; rnd = random.Random(seed); null = []
    for _ in range(5000):
        rnd.shuffle(pool)
        null.append(auc(pool[:len(dn)], pool[len(dn):]))
    p = sum(1 for q in null if q >= a) / len(null)
    print(f"    {lbl:<28} AUC {a:.3f}  luck {fl:.3f}  perm p {p:.3f}   "
          f"median DOWN {st.median(dn):+.3f}  UP {st.median(up):+.3f}")


rows = []
for key, e in ev.items():
    q = panel(e)
    if q is None:
        continue
    w1, base = q
    s1, sb = sh(w1), sh(base)
    if s1 is None or sb is None:
        continue
    t1, tb = sum(w1), sum(base)
    pn1, pnb = w1[0] - w1[1], base[0] - base[1]       # put net (bought - sold)
    cn1, cnb = w1[2] - w1[3], base[2] - base[3]       # call net
    rows.append(dict(sym=key[0], gap=e["gap"], growth=t1 / tb if tb else None,
                     tilt=s1 - sb, s1=s1, sb=sb,
                     pnet=(pn1 - pnb) / tb if tb else None,
                     cnet=(cn1 - cnb) / tb if tb else None))
rows = [r for r in rows if r["growth"] and r["pnet"] is not None]
dn = [r for r in rows if r["gap"] < 0]; up = [r for r in rows if r["gap"] > 0]

print(f"  source {SRC.name}   OI clause {'ON' if OION else 'OFF'}")
print(f"  {len(ev)} cases, {len(rows)} with 15+ sessions "
      f"({len(dn)} down, {len(up)} up)\n")
if not rows:
    sys.exit(0)
g = [r["growth"] for r in rows]
print(f"  GROWTH - total OTM flow, final week / baseline week")
print(f"    median {st.median(g):.2f}x    above 1.0 in "
      f"{sum(1 for x in g if x > 1)}/{len(g)} cases")
print(f"    median DOWN {st.median([r['growth'] for r in dn]):.2f}x    "
      f"UP {st.median([r['growth'] for r in up]):.2f}x")
print(f"\n  DIRECTION TESTS - does it separate DOWN from UP?")
# GROWTH WAS NOT IN THIS LIST ON THE FIRST RUN. It was added after seeing
# DOWN 8.18x against UP 4.57x in the descriptive table above, so it is an
# EXPLORATORY test found by looking, not a pre-registered one. Treat its
# p-value as a pointer to a follow-up, never as evidence on its own.
import math as _m
test("GROWTH w1/base  (post hoc)",
     [_m.log(r["growth"]) for r in dn], [_m.log(r["growth"]) for r in up])
test("tilt  bear share w1-base", [r["tilt"] for r in dn], [r["tilt"] for r in up])
test("put net growth / baseline", [r["pnet"] for r in dn], [r["pnet"] for r in up])
test("call net growth (inverted)", [-r["cnet"] for r in dn], [-r["cnet"] for r in up])
test("put net minus call net",
     [r["pnet"] - r["cnet"] for r in dn], [r["pnet"] - r["cnet"] for r in up])
