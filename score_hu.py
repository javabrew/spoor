"""Score FROZEN_hu.md. Run ONCE, on cases absent from panel_signed.csv."""
import csv, json, math, pathlib, random, statistics as st
from collections import defaultdict
from datetime import date
import numpy as np

MEAS_LO, MEAS_HI, R = 1, 7, 0.04
seen = set()
for r in csv.DictReader(open("panel_signed.csv")):
    seen.add((r["sym"], r["anchor"]))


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


# panel_parts has no spot/dte columns: spot comes from the EQ rows at the same
# bar, dte from expiry minus trade date.
def ed(x):
    x = x.strip()
    return date.fromisoformat(x) if "-" in x else date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))


spot_at = defaultdict(dict); rows = defaultdict(list); grp = {}
for r in csv.DictReader(open("panel_parts.csv")):
    if r["grp"] not in ("AMBUSH_DOWN", "AMBUSH_UP"):
        continue
    k = (r["sym"], r["anchor"])
    if k in seen or r["date"] >= r["anchor"]:
        continue
    grp[k] = r["grp"]
    if r["side"] == "EQ":
        c = f(r["close"])
        if c:
            spot_at[k][r["ts"]] = c
        continue
    if r["side"] not in ("P", "C"):
        continue
    rows[k].append(r)

dates = defaultdict(set)
for k, rr in rows.items():
    for r in rr:
        dates[k].add(r["date"])
span = {}
for k, ds in dates.items():
    for i, d in enumerate(sorted(ds, reverse=True), start=1):
        span[(k, d)] = i

eqd = json.loads(pathlib.Path("data/equity_daily.json").read_text())


def stock_shares(sym, anchor, lo=8, hi=30):
    s = eqd.get(sym)
    if not s:
        return None
    A = date.fromisoformat(anchor); v = []
    for d, row in s.items():
        if isinstance(row, list) and len(row) > 1 and row[1]:
            try:
                dd = date.fromisoformat(d)
            except ValueError:
                continue
            if lo <= (A - dd).days <= hi:
                v.append(float(row[1]))
    return st.median(v) if len(v) >= 3 else None


F = {}
for k, rr in rows.items():
    net = gross = 0.0
    for r in rr:
        sb = span.get((k, r["date"]))
        if not sb or not (MEAS_LO <= sb <= MEAS_HI):
            continue
        S = spot_at[k].get(r["ts"])
        iv = f(r["iv"], 0.0) or 0.0
        K = f(r["strike"], 0.0) or 0.0
        if not S or not (0.03 < iv < 6) or K <= 0:
            continue
        try:
            dte = (ed(r["expiry"]) - date.fromisoformat(r["date"])).days
        except Exception:
            continue
        if dte <= 0:
            continue
        dl = delta(S, K, dte / 365.0, iv, r["side"])
        if dl is None:
            continue
        a, b = f(r["ask_volume"], 0.0), f(r["bid_volume"], 0.0)
        if a is None or b is None:
            continue
        net += (a - b) * dl * 100.0
        gross += (a + b) * abs(dl) * 100.0
    if gross <= 0:
        continue
    sh = stock_shares(*k)
    F[k] = dict(tilt=net / gross, hu=(net / sh) if sh else None)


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


def ci(v, y, seed=5, nb=6000):
    rnd = random.Random(seed); bs = []
    for _ in range(nb):
        ix = np.array([rnd.randrange(len(v)) for _ in range(len(v))])
        if 0 < y[ix].sum() < len(ix):
            a = auc(v[ix], y[ix])
            if a:
                bs.append(a)
    bs.sort()
    return bs[int(.025 * len(bs))], bs[int(.975 * len(bs))]


nd = sum(1 for k in F if grp[k] == "AMBUSH_DOWN")
print("  SCORING FROZEN_hu.md — cases absent from panel_signed.csv")
print("  %d cases: %d DOWN / %d UP\n" % (len(F), nd, len(F) - nd))
res = {}
for key, lab in (("tilt", "TILT = net/gross delta (clause 1)"),
                 ("hu", "published scaling net/stock vol (clause 2)")):
    ks = [k for k in F if F[k].get(key) is not None]
    if len(ks) < 40:
        print("    %-42s too few (%d)" % (lab, len(ks))); continue
    v = np.array([F[k][key] for k in ks])
    y = np.array([1.0 if grp[k] == "AMBUSH_DOWN" else 0.0 for k in ks])
    a = auc(v, y); lo, hi = ci(v, y, seed=hash(key) % 997)
    res[key] = (a, lo, hi)
    print("    %-42s n=%d  AUC %.3f  [%.3f, %.3f]" % (lab, len(ks), a, lo, hi))
print()
if "tilt" in res:
    a, lo, hi = res["tilt"]
    c1 = a < 0.5 and hi < 0.5
    c2 = ("hu" in res and res["hu"][0] < 0.5)
    print("    clause 1  AUC < 0.500 and CI excludes it : %s" % ("PASS" if c1 else "FAIL"))
    print("    clause 2  published scaling same sign    : %s" % ("PASS" if c2 else "FAIL"))
    print("\n    VERDICT: %s" % ("PASS" if (c1 and c2) else "FAIL"))
