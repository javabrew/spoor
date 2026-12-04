"""HU: delta-weighted SIGNED option order imbalance.

The user: "Also Hu is very interesting". It is, and it is a different channel
from everything we have tested.

The mechanism: when a customer buys options, the dealer who sold them hedges in
the STOCK. Informed call buying forces dealers to buy stock; informed put
buying forces them to sell. So the informative quantity is not option volume -
it is the DELTA-EQUIVALENT STOCK EXPOSURE the option flow creates, scaled by
how much stock actually trades.

    for each option bar:
        signed_vol = ask_volume - bid_volume      (buyer- minus seller-initiated)
        delta      = Black-Scholes delta          (calls > 0, puts < 0)
        shares     = signed_vol * delta * 100
    HU = sum(shares) / median daily stock dollar volume in shares

A customer buying CALLS gives positive shares; buying PUTS gives negative.
PREDICTION, stated before running: NEGATIVE Hu precedes DOWN, so AUC for DOWN
should be BELOW 0.5.

Why this differs from our 24 nulls: we weighted flow by PREMIUM, which
overweights expensive near-money contracts and is closer to a vega weight.
DELTA is the correct weight for a directional bet - it is literally the stock
exposure. A deep OTM lottery ticket gets almost no weight; a near-money block
gets nearly all of it.
"""
import csv, json, math, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date
import numpy as np

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"
MEAS_LO, MEAS_HI = 1, 7
R = 0.04


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def N(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def delta(S, K, T, iv, side):
    if S <= 0 or K <= 0 or T <= 0 or iv <= 0:
        return None
    d1 = (math.log(S / K) + (R + iv * iv / 2) * T) / (iv * math.sqrt(T))
    return N(d1) if side == "C" else N(d1) - 1.0


eqd = json.loads(pathlib.Path("data/equity_daily.json").read_text())
net = defaultdict(float); gross = defaultdict(float)
grp = {}; anchors = {}
for r in csv.DictReader(open(PANEL)):
    sd = r["side"]
    if sd not in ("P", "C"):
        continue
    sb = int(r["sessions_before"])
    if sb < MEAS_LO or sb > MEAS_HI:
        continue
    a, b = f(r["ask_volume"], 0.0), f(r["bid_volume"], 0.0)
    if a is None or b is None:
        continue
    S, K = f(r["spot"], 0.0) or 0.0, f(r["strike"], 0.0) or 0.0
    iv, dte = f(r["iv"], 0.0) or 0.0, f(r["dte"], 0.0) or 0.0
    if not (0.03 < iv < 6) or dte <= 0:
        continue
    dl = delta(S, K, dte / 365.0, iv, sd)
    if dl is None:
        continue
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]; anchors[k] = r["anchor"]
    net[k] += (a - b) * dl * 100.0
    gross[k] += (a + b) * abs(dl) * 100.0


def stock_shares(sym, anchor, lo=8, hi=30):
    s = eqd.get(sym)
    if not s:
        return None
    A = date.fromisoformat(anchor); v = []
    for d, row in s.items():
        if not isinstance(row, list) or len(row) < 2 or not row[1]:
            continue
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            continue
        if lo <= (A - dd).days <= hi:
            v.append(float(row[1]))
    return st.median(v) if len(v) >= 3 else None


F = {}
for k in net:
    sh = stock_shares(k[0], anchors[k])
    if not sh or gross[k] <= 0:
        continue
    F[k] = dict(hu=net[k] / sh,                      # the published scaling
                tilt=net[k] / gross[k])              # net as a share of gross

ARMS = {"AMBUSH_DOWN": "DOWN", "AMBUSH_UP": "UP", "DOWN": "DOWN", "UP": "UP"}
ev = [k for k in F if grp[k] in ARMS]
print("  %s   %d event cases with delta and stock volume\n" % (PANEL, len(ev)))
print("  %-10s%8s%18s%16s" % ("outcome", "n", "median Hu", "median tilt"))
for out in ("DOWN", "UP"):
    ks = [k for k in ev if ARMS[grp[k]] == out]
    if ks:
        print("    %-8s%8d%18.5f%16.4f"
              % (out, len(ks), st.median([F[k]["hu"] for k in ks]),
                 st.median([F[k]["tilt"] for k in ks])))


def auc(s, t):
    o = np.argsort(s, kind="mergesort"); rk = np.empty(len(s)); rk[o] = np.arange(1, len(s) + 1)
    ss = s[o]; i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        if j > i:
            rk[o[i:j + 1]] = (i + 1 + j + 1) / 2
        i = j + 1
    n1 = t.sum()
    if n1 == 0 or n1 == len(t):
        return None
    return (rk[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(t) - n1))


def ci(v, y, seed=5, nb=4000):
    rnd = random.Random(seed); bs = []
    for _ in range(nb):
        ix = np.array([rnd.randrange(len(v)) for _ in range(len(v))])
        if 0 < y[ix].sum() < len(ix):
            a = auc(v[ix], y[ix])
            if a:
                bs.append(a)
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


print("\n  PREDICTION: NEGATIVE delta-equivalent demand precedes DOWN,")
print("  so AUC for DOWN should be BELOW 0.5\n")
for key, lab in (("hu", "Hu (delta-shares / stock volume)"), ("tilt", "net / gross delta")):
    ks = [k for k in ev if F[k].get(key) is not None]
    if len(ks) < 40:
        continue
    v = np.array([F[k][key] for k in ks])
    y = np.array([1.0 if ARMS[grp[k]] == "DOWN" else 0.0 for k in ks])
    a = auc(v, y); lo, hi = ci(v, y, seed=hash(key) % 997)
    print("    %-34s n=%d  AUC %.3f  [%.3f, %.3f]  %s%s"
          % (lab, len(ks), a, lo, hi,
             "AS PREDICTED" if a < 0.5 else "WRONG SIGN",
             "   SEPARATES" if (lo > 0.5 or hi < 0.5) else ""))
