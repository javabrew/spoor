"""The user's five metrics, as a DIRECTIONAL filter, scored by likelihood ratio.

  OI STICKY RATIO   sum(positive dOI) / sum(volume)   opened and HELD
  OI VELOCITY       (OI at end - OI at start) / mean OI
  VOL/OI            mean(volume / standing OI)        LOW = quiet accumulation
  DEEP OTM SHARE    premium at >=10% OTM / wing total
  IV DRIFT          (IV end - IV start) / IV start

Each is computed PER WING over the pre-event span, then the wings are compared.
The direction call is PARAMETER-FREE: whichever wing looks more like someone
accumulating, that is the call. Put wing -> DOWN, call wing -> UP. Nothing is
fitted, so there is no threshold to overfit; the only judgement was which
direction each metric should point, and that was fixed before seeing results:

    sticky    higher  = more accumulation
    velocity  higher  = faster build
    vol/OI    LOWER   = quieter, the user's point about loud bursts
    deep OTM  higher  = less explicable as hedging
    IV drift  reported both ways - the sign was never agreed

LR+ = P(calls DOWN | is DOWN) / P(calls DOWN | is UP), with a bootstrap CI.
43 cases, so the CI is what matters, not the point estimate.

Usage:  python3.12 study/spoor/cand43_score.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
rows = list(csv.DictReader(open(H / "cand43.csv")))
cases = defaultdict(lambda: defaultdict(list))
meta = {}
for r in rows:
    k = (r["sym"], r["anchor"])
    meta[k] = (float(r["gap"]), float(r["spot"]), r["pre_end"])
    try:
        d = r["date"]; strike = float(r["strike"])
        v = float(r["volume"] or 0); oi = float(r["open_interest"] or 0)
        c = float(r["close"] or 0)
        iv = float(r["iv"]) if r["iv"] else None
    except (TypeError, ValueError):
        continue
    if d > r["pre_end"]:
        continue
    cases[k][(r["side"], r["expiry"], strike)].append((d, v, oi, c, iv))


def wing_metrics(case, side, spot):
    sticky_n = sticky_d = 0.0
    oi_first = oi_last = 0.0
    volos, ivs_first, ivs_last = [], [], []
    deep = tot = 0.0
    for (sd, exp, k), ser in case.items():
        if sd != side:
            continue
        ser.sort()
        m = (spot - k) / spot if sd == "P" else (k - spot) / spot
        if m <= 0:
            continue
        for i in range(1, len(ser)):
            doi = ser[i][2] - ser[i - 1][2]
            if doi > 0:
                sticky_n += doi
        sticky_d += sum(x[1] for x in ser)
        oi_first += ser[0][2]; oi_last += ser[-1][2]
        for d, v, oi, c, iv in ser:
            if oi > 0 and v > 0:
                volos.append(v / oi)
            p = v * c * 100
            tot += p
            if m >= 0.10:
                deep += p
        f = [x[4] for x in ser if x[4]]
        if len(f) >= 2:
            ivs_first.append(f[0]); ivs_last.append(f[-1])
    mo = (oi_first + oi_last) / 2
    return dict(
        sticky=(sticky_n / sticky_d) if sticky_d > 0 else None,
        velocity=((oi_last - oi_first) / mo) if mo > 0 else None,
        volOI=st.median(volos) if volos else None,
        deep=(deep / tot) if tot > 0 else None,
        ivdrift=((st.mean(ivs_last) - st.mean(ivs_first)) / st.mean(ivs_first))
        if ivs_first and st.mean(ivs_first) > 0 else None)


out = []
for k, case in cases.items():
    gap, spot, pre = meta[k]
    p = wing_metrics(case, "P", spot)
    c = wing_metrics(case, "C", spot)
    out.append(dict(sym=k[0], anchor=k[1], gap=gap, P=p, C=c))

dn = [x for x in out if x["gap"] < 0]; up = [x for x in out if x["gap"] > 0]
print(f"  {len(out)} cases scored: {len(dn)} DOWN, {len(up)} UP")
print(f"  always-guess-{'UP' if len(up)>=len(dn) else 'DOWN'} baseline: "
      f"{100*max(len(dn),len(up))/len(out):.0f}%\n")

SPECS = (("sticky",   "hi"), ("velocity", "hi"),
         ("volOI",    "lo"), ("deep",     "hi"), ("ivdrift", "hi"))


def call_down(x, f, better):
    a, b = x["P"].get(f), x["C"].get(f)
    if a is None or b is None or a == b:
        return None
    return (a > b) if better == "hi" else (a < b)


def lr_with_ci(calls, seed=3):
    """calls = list of (said_down, is_down)"""
    q = [c for c in calls if c[0] is not None]
    if len(q) < 8:
        return None
    def lr(s):
        d = [c for c in s if c[1]]; u = [c for c in s if not c[1]]
        if not d or not u:
            return None
        sens = sum(1 for c in d if c[0]) / len(d)
        fpr = sum(1 for c in u if c[0]) / len(u)
        if fpr == 0:
            fpr = 0.5 / len(u)
        return sens / fpr if sens > 0 else 0.0
    pt = lr(q)
    rnd = random.Random(seed); bs = []
    for _ in range(2000):
        s = [q[rnd.randrange(len(q))] for _ in q]
        v = lr(s)
        if v is not None:
            bs.append(v)
    bs.sort()
    return pt, len(q), bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


print(f"  {'metric':<14}{'n':>4}{'says DOWN':>11}{'LR+':>8}{'95% CI':>18}")
votes = defaultdict(list)
for f, better in SPECS:
    calls = [(call_down(x, f, better), x["gap"] < 0) for x in out]
    for x, c in zip(out, calls):
        if c[0] is not None and f != "ivdrift":
            votes[(x["sym"], x["anchor"])].append(1 if c[0] else -1)
    r = lr_with_ci(calls)
    if not r:
        print(f"  {f:<14}  too few"); continue
    pt, n, lo, hi = r
    nd = sum(1 for c in calls if c[0])
    print(f"  {f:<14}{n:>4}{nd:>11}{pt:>8.2f}   [{lo:>5.2f}, {hi:>6.2f}]")

print()
maj = []
for x in out:
    v = votes.get((x["sym"], x["anchor"]), [])
    if len(v) < 3:
        maj.append((None, x["gap"] < 0)); continue
    maj.append((sum(v) > 0, x["gap"] < 0))
r = lr_with_ci(maj)
if r:
    pt, n, lo, hi = r
    nd = sum(1 for c in maj if c[0])
    print(f"  {'4-METRIC VOTE':<14}{n:>4}{nd:>11}{pt:>8.2f}   [{lo:>5.2f}, {hi:>6.2f}]")
    c = sum(1 for s, d in maj if s is not None and s == d)
    print(f"\n  vote hit rate {c}/{n} = {100*c/n:.0f}%  vs baseline "
          f"{100*max(len(dn),len(up))/len(out):.0f}%  -> edge "
          f"{100*c/n - 100*max(len(dn),len(up))/len(out):+.0f} points")
