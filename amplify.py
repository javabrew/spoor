"""AMPLIFICATION: the same tilt, two weeks out, getting stronger into week one.

The user: "Something amplifies from 2 weeks to a final week..."

That is a TRAJECTORY, and it is the one shape nothing here has tested. The
anomaly detector looked for a single out-of-character session and found nothing.
The weekly tests compared levels. Neither can see a tilt that is PRESENT at two
weeks, POINTS THE SAME WAY, and INTENSIFIES - which is what accumulation by
someone who already knows would look like, and what a one-off hedge would not.

Per case, nothing compared across cases until the end:
    tilt_d  = (net puts bought - net calls bought) / total flow, that session
    w2      = sessions T-6 .. T-10        w1 = sessions T-1 .. T-5
    t2, t1  = DOLLAR-WEIGHTED mean tilt in each week

AMPLIFY requires all three:
    sign(t1) == sign(t2)      present in BOTH weeks, same direction
    |t1| >= A x |t2|          intensifying, not steady
    |t1| >= FLOOR             big enough to be a position, not drift

Direction = that shared sign. Put-heavy -> DOWN, call-heavy -> UP. No
amplification means NO TRADE and is excluded, never guessed.

Also reported: the strict version, where the tilt holds ONE sign on at least
CONSEC of the final five sessions - a build, not two noisy halves that happen
to average the same way.

The control arm decides it. Every previous detector died there.

Usage:  python3.12 study/spoor/amplify.py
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


def build(src):
    ev = defaultdict(lambda: {"b": [], "eq": ([], []), "pre": "", "gap": 0.0})
    for r in csv.DictReader(open(src)):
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
    out = {}
    for key, e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        pre = date.fromisoformat(e["pre"])
        agg = defaultdict(lambda: [0.0, 0.0, 0.0])
        for ts, d, side, k, av, bv, c in e["b"]:
            if d > pre or not t:
                continue
            i = bisect.bisect_right(t, ts) - 1
            if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
                continue
            sp = cl[i]
            if not ((k < sp) if side == "P" else (k > sp)):
                continue
            aq, bq = av * c * 100, bv * c * 100
            s = agg[d]
            s[0 if side == "P" else 1] += aq - bq
            s[2] += aq + bq
        days = sorted(d for d in agg if agg[d][2] > 0)
        if len(days) < 10:
            continue
        out[key] = (days, {d: (agg[d][0] - agg[d][1]) for d in days},
                    {d: agg[d][2] for d in days}, e["gap"])
    return out


def wk(net, size, ds):
    tot = sum(size[d] for d in ds)
    return (sum(net[d] for d in ds) / tot) if tot > 0 else None


def fire(C, A, FLOOR, consec=0):
    out = {}
    for key, (days, net, size, gap) in C.items():
        w1, w2 = days[-5:], days[-10:-5]
        if len(w2) < 3:
            continue
        t1, t2 = wk(net, size, w1), wk(net, size, w2)
        if t1 is None or t2 is None or t1 == 0 or t2 == 0:
            continue
        if (t1 > 0) != (t2 > 0):
            continue
        if abs(t1) < A * abs(t2) or abs(t1) < FLOOR:
            continue
        if consec:
            s = [1 if net[d] > 0 else -1 for d in w1 if size[d] > 0]
            run = mx = 0; want = 1 if t1 > 0 else -1
            for x in s:
                run = run + 1 if x == want else 0
                mx = max(mx, run)
            if mx < consec:
                continue
        out[key] = t1
    return out


M = build(H / "panel_earn5.csv")
K = build(H / "panel_ctrl5.csv")
print(f"  movers {len(M)}, controls {len(K)}  (10+ sessions)\n")
print(f"  {'A':>4}{'floor':>7}{'cons':>5}{'fires':>7}{'correct':>9}{'hit':>7}"
      f"{'binom p':>9}{'ctrl':>9}{'LR+':>7}   detail")
res = []
for A in (1.0, 1.5, 2.0, 3.0):
    for FLOOR in (0.0, 0.05, 0.10):
        for cons in (0, 3):
            hm = fire(M, A, FLOOR, cons)
            hk = fire(K, A, FLOOR, cons)
            f = len(hm)
            if f < 5:
                continue
            c = 0; det = []
            for key, t1 in hm.items():
                gap = M[key][3]
                ok = (t1 > 0 and gap < 0) or (t1 < 0 and gap > 0)
                c += ok; det.append(f"{key[0]}{'+' if ok else '-'}")
            p = sum(math.comb(f, i) for i in range(c, f + 1)) / 2 ** f
            lr = ((f / len(M)) / (len(hk) / len(K))) if hk else float("inf")
            res.append((p, f, c, A, FLOOR, cons, len(hk), lr))
            print(f"  {A:>4.1f}{FLOOR:>7.2f}{cons:>5}{f:>7}{c:>9}{100*c/f:>6.0f}%"
                  f"{p:>9.3f}{len(hk):>5}/{len(K):<3}"
                  f"{(f'{lr:.2f}' if hk else 'inf'):>7}   {' '.join(det[:7])}")
if res:
    res.sort()
    p, f, c, A, FLOOR, cons, nk, lr = res[0]
    print(f"\n  best: A {A} floor {FLOOR} consec {cons} -> {c}/{f} = "
          f"{100*c/f:.0f}%, binom p {p:.3f}, LR+ {lr:.2f}")
    print(f"  {len(res)} cells; best-of-{len(res)} is worth about "
          f"{min(1.0, p*len(res)):.2f} after the search.")
