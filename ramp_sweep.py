"""Is "RAMP is dead" a threshold artefact? Sweep every knob and show the surface.

The user: "I don't trust this Verdict maybe we have bugs in calculations."

The audit already cleared the pipeline: 0 duplicate bars, 2 traces lost to a
missing later-day OI row, 3 to a stale spot. What it did NOT clear is that the
$25k trace floor rejects 127,976 of 144,330 put legs and the span floors cut 25
of 50 cases. So this reports the WHOLE surface rather than one point, including
the un-normalised variants, and prints the raw n1/n2/p1/p2 so the arithmetic is
visible rather than asserted.

Reporting the whole surface is not p-hacking. Picking a cell off it would be.

Usage:  python3.12 study/spoor/ramp_sweep.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")

ev = defaultdict(lambda: {"b": defaultdict(list), "oi": defaultdict(dict),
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
        v = float(r["volume"] or 0); bv = float(r["bid_volume"] or 0)
        av = float(r["ask_volume"] or 0); o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if v > 0 and c > 0 and av + bv > 0:
        e["b"][(ts, r["expiry"], r["side"])].append((k, v, (av - bv) / (av + bv), c))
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


def counts(e, side, md, need_oi=True):
    """per-session trace count and OTM premium, pre-release only"""
    per, prem = defaultdict(int), defaultdict(float)
    pre = date.fromisoformat(e["pre"])
    for (ts, exp, sd), legs in e["b"].items():
        if sd != side or ts.date() > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        d = ts.date()
        for k, v, imb, c in legs:
            if not ((k < sp) if side == "P" else (k > sp)):
                continue
            prem[d] += v * c * 100
            if v * c * 100 < md or imb < 0.50:
                continue
            if [1 for k2, v2, i2, _ in legs
                if k2 != k and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            if need_oi:
                s2 = e["oi"].get((side, exp, k), {})
                ds = sorted(s2)
                nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
                if not (nx and pv) or s2[nx[0]] - s2[pv[-1]] <= 0:
                    continue
            per[d] += 1
    return per, prem


def weeks(e, side, md, need_oi=True):
    per, prem = counts(e, side, md, need_oi)
    pre = date.fromisoformat(e["pre"])
    sess = sorted(d for d in prem if prem[d] > 0 and d <= pre)
    if len(sess) < 10:
        return None
    w1, w2 = sess[-5:], sess[-10:-5]
    return (sum(per[d] for d in w1), sum(per[d] for d in w2),
            sum(prem[d] for d in w1), sum(prem[d] for d in w2))


def sign_p(v):
    a = sum(1 for z in v if z > 0); b = sum(1 for z in v if z < 0); n = a + b
    p = (sum(math.comb(n, i) for i in range(a, n + 1)) / 2 ** n) if n else 1.0
    return a, n, p


VARIANTS = (
    ("normalised  n/$1M  w1-w2", lambda n1, n2, p1, p2: n1 / p1 * 1e6 - n2 / p2 * 1e6),
    ("raw count   n1 - n2      ", lambda n1, n2, p1, p2: n1 - n2),
    ("log ratio   ln(n1/n2)    ", lambda n1, n2, p1, p2:
        math.log((n1 + 0.5) / (n2 + 0.5))),
)

print(f"  source {SRC.name}   {len(ev)} cases\n")
for md in (5000, 10000, 25000, 50000, 100000):
    for floor in (0, 250000):
        for oi in (True, False):
            sc = {}
            for key, e in ev.items():
                for side in "PC":
                    w = weeks(e, side, md, oi)
                    if w is None:
                        continue
                    n1, n2, p1, p2 = w
                    if p1 < floor or p2 < floor:
                        continue
                    sc[(key, side)] = w
            print(f"  trace>=${md:>7,}  span>=${floor:>7,}  OI clause "
                  f"{'ON ' if oi else 'OFF'}   cases scored "
                  f"{len({k for k, _ in sc})}")
            for vname, f in VARIANTS:
                out = []
                for lbl, pick in (("DOWN", lambda g: g < 0), ("UP", lambda g: g > 0)):
                    for side in "PC":
                        v = [f(*sc[(k, side)]) for k in ev
                             if (k, side) in sc and pick(ev[k]["gap"])]
                        a, n, p = sign_p(v)
                        out.append(f"{lbl}/{side} {a:>2}/{n:<2} p={p:<5.3f}")
                print(f"      {vname}  " + "  ".join(out))
            print()
