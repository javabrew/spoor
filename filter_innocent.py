"""DOWN vs an INNOCENT control, as a filter with a confusion matrix.

The control the user asked for: NOT earnings-with-no-move, and not UP gaps.
Random (stock, session) windows that are innocent by construction -
ambush_draw.py required, for every control anchor:
    - no 8-K filing within +-3 days
    - no big move anywhere in the 28 sessions before or 10 sessions after
    - price-matched to the positives, one anchor per company

POSITIVES  AMBUSH_DOWN - unscheduled down gaps (no 8-K, no earnings)
CONTROL    CTRL        - innocent windows, gap 0.0% by construction

panel_signed.csv has no `count` column, so clip and cnt are unavailable:
7 features here, not 9. sessions_before == 0 is the ANCHOR day and is dropped.
"""
import math, random, csv, sys
import numpy as np
from collections import defaultdict

PANEL = sys.argv[1] if len(sys.argv) > 1 else "panel_signed.csv"


def f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


CON = defaultdict(dict); grp = {}
for r in csv.DictReader(open(PANEL)):
    sb = int(r["sessions_before"])
    if sb == 0:                                   # anchor day: never a feature
        continue
    oi = f(r["open_interest"])
    k = (r["sym"], r["anchor"]); grp[k] = r["grp"]
    CON[(r["sym"], r["anchor"], r["contract"])][sb] = dict(
        oi=(oi if oi > 0 else None),              # <=0 is MISSING, not zero
        v=f(r["volume"]), a=f(r["bid_volume" if 0 else "ask_volume"]),
        b=f(r["bid_volume"]), K=f(r["strike"]), side=r["side"],
        spot=f(r["spot"]), dte=f(r["dte"]), c=f(r["close"]), iv=f(r["iv"]))

ALL = []
for (sym, anch, con), days in CON.items():
    if next(iter(days.values()))["side"] != "P":
        continue
    for sb, rr in days.items():
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1:
            continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"] / tt < 0.65:         # bought, not sold
            continue
        nxt = days.get(sb - 1)                     # OI lags one session
        if not nxt or nxt["oi"] is None or rr["oi"] is None:
            continue
        if nxt["oi"] - rr["oi"] <= 0:              # must be a BUILD
            continue
        prem = rr["v"] * rr["c"] * 100
        if prem < 5000 or not (1 <= sb <= 20):
            continue
        ALL.append(dict(case=(sym, anch), prem=prem, ask=rr["a"] / tt,
                        iv=rr["iv"], prior=rr["oi"] / max(nxt["oi"], 1),
                        otm=(1 - rr["K"] / rr["spot"]) * 100 if rr["spot"] else 0.0,
                        dte=rr["dte"], sb=float(sb)))

case = {}
for t in ALL:
    if t["case"] not in case or t["prem"] > case[t["case"]]["prem"]:
        case[t["case"]] = t
rows = [v for v in case.values() if grp[v["case"]] in ("AMBUSH_DOWN", "CTRL")]
y = np.array([1.0 if grp[r["case"]] == "AMBUSH_DOWN" else 0.0 for r in rows])
REAL = ["prem", "ask", "iv", "prior", "otm", "dte", "sb"]
HEAVY = {"prem"}
rnd = random.Random(42)
for i, r in enumerate(rows):
    d = float(y[i])
    r["p_perfect"] = d
    r["p_strong"] = d + rnd.gauss(0, 0.55)
    r["p_none"] = rnd.gauss(0, 1.0)


def design(keys):
    X = np.array([[math.log1p(max(r[k], 0.0)) if k in HEAVY else float(r[k])
                   for k in keys] for r in rows])
    X = (X - X.mean(0)) / np.where(X.std(0) == 0, 1, X.std(0))
    return np.hstack([X, np.ones((len(X), 1))])


def fit(X, t, iters=1500, lr=0.6, l2=1e-4):
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        g = X.T @ (1 / (1 + np.exp(-np.clip(X @ w, -30, 30))) - t) / len(X)
        g[:-1] += l2 * w[:-1]
        w -= lr * g
    return w


def at_n(X, t, n):
    s = X @ fit(X, t)
    fr = s >= np.sort(s)[-n]
    return int(fr.sum()), int((fr & (t == 1)).sum())


nP, nN = int(y.sum()), int((1 - y).sum())
tot = len(rows)
print("  %s" % PANEL)
print("  %d cases with a qualifying pre-event put PURCHASE (ask>=65%%, OI build, >=$5k)" % tot)
print("    POSITIVES  AMBUSH_DOWN  %4d  (of %d collected)" % (nP, sum(1 for k in grp if grp[k] == "AMBUSH_DOWN")))
print("    CONTROL    CTRL         %4d  (of %d collected)  innocent by construction"
      % (nN, sum(1 for k in grp if grp[k] == "CTRL")))
print("    a filter firing at random is right %.1f%% of the time\n" % (100 * nP / tot))

Xr = design(REAL)
print("  HARNESS CHECK - plant as an 8th feature, 40 fires")
for p in ("p_perfect", "p_strong", "p_none"):
    nf, tp = at_n(design(REAL + [p]), y, min(40, tot))
    print("    %-10s %3d fires  %3d true / %3d false   precision %.0f%%"
          % (p, nf, tp, nf - tp, 100 * tp / nf))

print("\n  BEST CHEATING FILTER on the 7 real pre-event features")
print("  (weights fitted to the answer; threshold set to fire a fixed number of times)\n")
print("    fires   true   false   precision    noise median / 95th     lift    p")
rs = random.Random(9)
for n in (10, 20, 40, 70, 100, 150, nP):
    if n > tot:
        continue
    nf, tp = at_n(Xr, y, n)
    nn = []
    sh = y.copy()
    for _ in range(100):
        rs.shuffle(sh)
        nn.append(at_n(Xr, sh, n)[1] / n)
    nn = np.sort(np.array(nn))
    pv = (int((nn >= tp / nf).sum()) + 1) / (len(nn) + 1)
    print("    %5d  %5d   %5d      %5.1f%%      %5.1f%% / %5.1f%%        %4.2fx  %.2f"
          % (nf, tp, nf - tp, 100 * tp / nf, 100 * nn[50], 100 * nn[95],
             (tp / nf) / (nP / tot), pv))

# ---- accounting against the FULL collected population ---------------------
# The "qualifying put purchase" requirement is itself the first stage of the
# filter, and it does not survive equally in the two arms. A case with no
# qualifying purchase is a case the filter does NOT fire on, so it belongs in
# the denominator as a true negative, not excluded from it.
TOTP = sum(1 for k in grp if grp[k] == "AMBUSH_DOWN")
TOTN = sum(1 for k in grp if grp[k] == "CTRL")
print("\n\n  STAGE 1 alone - does the case even HAVE a qualifying put purchase?")
print("    DOWN     %3d of %3d   %.0f%%" % (nP, TOTP, 100 * nP / TOTP))
print("    CONTROL  %3d of %3d   %.0f%%" % (nN, TOTN, 100 * nN / TOTN))
print("    precision %.1f%%  vs %.1f%% base  ->  lift %.2fx"
      % (100 * nP / (nP + nN), 100 * TOTP / (TOTP + TOTN),
         (nP / (nP + nN)) / (TOTP / (TOTP + TOTN))))

print("\n  STAGE 1 + 2 - against all %d collected cases (%d DOWN, %d innocent)"
      % (TOTP + TOTN, TOTP, TOTN))
print("  base rate: a random fire is a true positive %.1f%% of the time\n"
      % (100 * TOTP / (TOTP + TOTN)))
print("    fires   true   false   precision   recall   FP rate    lift    noise 95th")
rs2 = random.Random(21)
for n in (10, 20, 40, 70, 100, nP):
    if n > tot:
        continue
    nf, tp = at_n(Xr, y, n)
    fp = nf - tp
    nn = []
    sh = y.copy()
    for _ in range(100):
        rs2.shuffle(sh)
        nn.append(at_n(Xr, sh, n)[1] / n)
    nn = np.sort(np.array(nn))
    print("    %5d  %5d   %5d     %6.1f%%  %5.1f%%    %5.1f%%    %4.2fx      %5.1f%%"
          % (nf, tp, fp, 100 * tp / nf, 100 * tp / TOTP, 100 * fp / TOTN,
             (tp / nf) / (TOTP / (TOTP + TOTN)), 100 * nn[95]))
print("\n  recall is of all %d DOWN events; FP rate is of all %d innocent windows"
      % (TOTP, TOTN))

# ---- what the filter is worth at the TRUE base rate ------------------------
# The 269 controls were drawn price-matched, one anchor per company - not at the
# frequency innocent windows actually occur. So the 27.7% base rate above is
# constructed and every precision figure inherits it. Recall and FP rate are
# the base-rate-invariant quantities; re-derive precision from those.
# True ambush frequency: ~0.9 big unscheduled down gaps per 100 case-windows.
TRUE_B = 0.009
print("\n\n  AT THE TRUE BASE RATE (%.1f big unscheduled down gaps per 100 windows)"
      % (100 * TRUE_B))
print("  precision = b*recall / (b*recall + (1-b)*FPrate)\n")
print("    fires   recall   FP rate   precision at true base rate")
for n in (10, 20, 40, 70, 100):
    if n > tot:
        continue
    nf, tp = at_n(Xr, y, n)
    fp = nf - tp
    rec = tp / TOTP
    fpr = max(fp, 1) / TOTN            # 0 observed FPs is not FPR 0; floor at 1
    pr = TRUE_B * rec / (TRUE_B * rec + (1 - TRUE_B) * fpr)
    note = "  (FP floored at 1)" if fp == 0 else ""
    print("    %5d   %5.1f%%    %5.2f%%        %5.1f%%%s"
          % (nf, 100 * rec, 100 * fpr, 100 * pr, note))
print("\n  a tradeable filter needs ~20-30%% here; firing at random gives %.1f%%"
      % (100 * TRUE_B))
