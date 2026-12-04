"""OTM flow along the EVENT TIME LINE - no weekly bins.

The user: "Even that 'directional information is absent from 5-minute OTM option
flow' is overstatement. Look closely at OTM options along the time line."

Right. Everything so far binned into 5-session weeks and then drew a conclusion
about "flow". A signal localised to ONE session, or to a few hours of one
session, cannot survive a 5-day average - it gets divided by the four quiet days
around it. The tested claim was only ever about weekly aggregates.

So this holds the time line intact:
  - per SESSION OFFSET from the release (T-1 is the last pre-release session)
  - per HOUR within the final sessions
and at each point tests whether the OTM directional tilt separates DOWN from UP.

TILT at a point = [ (put ask$ - put bid$) - (call ask$ - call bid$) ] / total$
i.e. net puts bought minus net calls bought, scaled by the flow at that same
point, so the level cancels where it stands rather than across a week.

15 offsets and 7 hours are many looks, so the luck band is printed at every
point and the whole profile is shown. A single spike without a neighbour is
noise; a signal should build toward T-1.

Usage:  python3.12 study/spoor/timeline.py [panel.csv]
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

ev = defaultdict(lambda: {"b": [], "eq": ([], []), "pre": "", "gap": 0.0})
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if c <= 0:
        continue
    if r["side"] == "EQ":
        e["eq"][0].append(ts); e["eq"][1].append(c); continue
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
    except (TypeError, ValueError):
        continue
    if av + bv > 0:
        e["b"].append((ts, d, r["side"], k, av, bv, c))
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


def auc(a, b):
    a2 = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
        t += (len(a2) - r) + 0.5 * (r - l)
    return t / (len(a) * len(b))


def rep(lbl, a, b, extra="", seed=4):
    if len(a) < 7 or len(b) < 7:
        print(f"    {lbl:<12} too thin ({len(a)}/{len(b)})")
        return
    v = auc(a, b)
    fl = 0.5 + 1.96 * math.sqrt((0.25 + (len(a)-1)/12 + (len(b)-1)/12)
                                / (len(a) * len(b)))
    pool = a + b; rnd = random.Random(seed); null = []
    for _ in range(3000):
        rnd.shuffle(pool)
        null.append(auc(pool[:len(a)], pool[len(a):]))
    p = sum(1 for q in null if q >= v) / len(null)
    flag = "  <<<" if v > fl else ""
    print(f"    {lbl:<12}{len(a):>4}v{len(b):<4} AUC {v:.3f}  luck {fl:.3f}"
          f"  p {p:.3f}{extra}{flag}")


# per case: session offset -> (net_put, net_call, total); and hour within T-1/T-2
S = {}
Hh = {}
for key, e in ev.items():
    pre = date.fromisoformat(e["pre"])
    byd = defaultdict(lambda: [0.0, 0.0, 0.0])
    byh = defaultdict(lambda: [0.0, 0.0, 0.0])
    for ts, d, side, k, av, bv, c in e["b"]:
        if d > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        aq, bq = av * c * 100, bv * c * 100
        slot = byd[d]
        slot[0 if side == "P" else 1] += aq - bq
        slot[2] += aq + bq
    days = sorted(byd)
    if len(days) < 11:
        continue
    S[key] = ({-(len(days) - i): byd[d] for i, d in enumerate(days)}, e["gap"])
    # intraday on the last two sessions
    last2 = set(days[-2:])
    for ts, d, side, k, av, bv, c in e["b"]:
        if d not in last2:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        aq, bq = av * c * 100, bv * c * 100
        lbl = (days[-1] == d, ts.hour)
        slot = byh[lbl]
        slot[0 if side == "P" else 1] += aq - bq
        slot[2] += aq + bq
    Hh[key] = (byh, e["gap"])

print(f"  source {SRC.name}   {len(S)} cases with 11+ sessions")
print(f"  TILT = (net puts bought - net calls bought) / total flow, AT THAT POINT")
print(f"\n  BY SESSION OFFSET   (T-1 = last pre-release session)")
print(f"    {'offset':<12}{'n':>8} {'':<17}{'medians D / U':>22}")
for off in range(-1, -12, -1):
    dn, up = [], []
    for key, (prof, gp) in S.items():
        v = prof.get(off)
        if not v or v[2] <= 0:
            continue
        (dn if gp < 0 else up).append((v[0] - v[1]) / v[2])
    if len(dn) < 7 or len(up) < 7:
        continue
    rep(f"T{off}", dn, up,
        extra=f"   {st.median(dn):+.3f} / {st.median(up):+.3f}")
print(f"\n  BY HOUR, final session (T-1) then T-2   (ET, 9=open hour)")
for islast, nm in ((True, "T-1"), (False, "T-2")):
    for hr in range(9, 16):
        dn, up = [], []
        for key, (byh, gp) in Hh.items():
            v = byh.get((islast, hr))
            if not v or v[2] <= 0:
                continue
            (dn if gp < 0 else up).append((v[0] - v[1]) / v[2])
        if len(dn) < 7 or len(up) < 7:
            continue
        rep(f"{nm} {hr:02d}h", dn, up,
            extra=f"   {st.median(dn):+.3f} / {st.median(up):+.3f}")
