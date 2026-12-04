"""Did someone print ABOVE the chain's own smile - i.e. pay up?

The user: "stocks with some weird ask filled slightly OTM calls". A buyer who
expects 20x does not work the order; they lift whatever is offered. A buyer with
no information bids under the mid and waits. So the signature is a trade struck
at a price the rest of the chain says is too high.

NO QUOTES ARE NEEDED. Historical option quotes do not exist on this feed (the
TimeAndSale probe returned nothing), but the CROSS-SECTION of the chain is its
own reference: solve implied vol for every contract that traded that day, fit
the smile across moneyness, and the residual says whether a given print sits
above or below its own chain.

  resid = contract IV  -  fitted IV at that moneyness
  paid_up = volume-weighted MEAN POSITIVE residual over the signal sessions

WHY THIS IS NOT THE EARLIER IV WORK. iv_sig is the IV LEVEL and mostly reflects
company size - large stable names run 35%, small caps 50%, and POS/FAKE differ
in size. iv_over_rv divided that out and came back flat. This is a WITHIN-NAME,
WITHIN-DAY residual, so both confounds are gone by construction.

THE LIMITATION, stated because it bounds what this can show: a daily close is a
last trade at an unknown time of day. Two contracts' closes can be hours apart,
so if the underlying moved intraday the residual picks up timing rather than
aggression. Intraday bars fix it and are collecting now; this is the daily
version.

Usage:  python3.12 study/spoor/smile_residual.py
"""
import csv
import math
import pathlib
import statistics as st
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
R = 0.045
MIN_CHAIN = 4          # traded contracts needed to fit a smile
SIG = 3


def _nd(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def iv(p, S, K, T):
    if T <= 0 or p <= 0 or S <= 0 or K <= 0:
        return None
    if p <= max(0.0, S - K * math.exp(-R * T)) + 1e-6 or p >= S:
        return None
    def bs(s):
        if s <= 0:
            return max(0.0, S - K)
        d1 = (math.log(S / K) + (R + s * s / 2) * T) / (s * math.sqrt(T))
        return S * _nd(d1) - K * math.exp(-R * T) * _nd(d1 - s * math.sqrt(T))
    lo, hi = 1e-4, 5.0
    if bs(hi) < p:
        return None
    for _ in range(45):
        m = (lo + hi) / 2
        if bs(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def main():
    rows = defaultdict(lambda: defaultdict(list))
    items = {}
    with (H / M.PANEL.name).open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0); K = float(r["strike"])
                S = float(r["spot"])
            except (TypeError, ValueError):
                continue
            if not (1 <= s <= 20) or d < 7 or v <= 0 or px < 0.03:
                continue
            if not (0.90 <= m <= 1.60):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            rows[k][(s, r["date"])].append((m, px, S, K, d, v))
    recs = []
    for k, days in rows.items():
        up, dn, w = [], [], []
        nfit = 0
        for (s, dt), chain in days.items():
            if len(chain) < MIN_CHAIN:
                continue
            pts = []
            for m, px, S, K, d, v in chain:
                x = iv(px, S, K, d / 365.0)
                if x and 0.05 < x < 3.0:
                    pts.append((m, x, v))
            if len(pts) < MIN_CHAIN:
                continue
            X = np.array([p[0] for p in pts])
            Y = np.array([p[1] for p in pts])
            V = np.array([p[2] for p in pts])
            # straight line in moneyness is enough for 4-10 points
            A = np.vstack([np.ones_like(X), X]).T
            try:
                beta, *_ = np.linalg.lstsq(A, Y, rcond=None)
            except Exception:
                continue
            res = Y - A @ beta
            nfit += 1
            if s <= SIG:
                for rr, vv in zip(res, V):
                    (up if rr > 0 else dn).append((rr, vv))
                    w.append(vv)
        if not w or nfit < 2:
            continue
        tv = sum(w)
        f = {
            "paid_up": sum(r * v for r, v in up) / tv,
            "paid_down": sum(-r * v for r, v in dn) / tv,
            "net_resid": (sum(r * v for r, v in up) - sum(-r * v for r, v in dn)) / tv,
            "up_share": sum(v for _, v in up) / tv,
            "max_resid": max([r for r, _ in up], default=0.0),
            "n_fit_days": float(nfit),
        }
        f.update(group=k[0], sym=k[1], anchor=k[2], itm=str(items.get(k, "")),
                 y=1 if k[0] == "POS" else 0)
        recs.append(f)
    import pandas as pd
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan)
    A[cols] = A[cols].fillna(A[cols].median())
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    NE = A[~((A.y == 1) & A.earn)]
    E = A[(A.y == 1) & A.earn]
    print(f"  {int(NE.y.sum())} non-earnings positives, {int((NE.y==0).sum())} fakes, "
          f"{len(E)} earnings  (smile fitted on >= {MIN_CHAIN} traded strikes)\n")
    print(f"  {'feature':<14}{'POS':>10}{'FAKE':>10}{'EARN':>10}{'E same?':>10}")
    print("  " + "-" * 56)
    for c in cols:
        p, f_, e = (NE[NE.y == 1][c].median(), NE[NE.y == 0][c].median(),
                    E[c].median() if len(E) else float("nan"))
        same = "yes" if (e == e and ((e > f_) == (p > f_))) else "no"
        print(f"  {c:<14}{p:>10.4f}{f_:>10.4f}{e:>10.4f}{same:>10}")
    te = NE[NE.anchor >= "2025-01-01"].reset_index(drop=True)
    y = te.y.values
    n = len(te)
    rng = np.random.default_rng(66)

    def lr(c, idx, fpr):
        s = te[c].values.astype(float)[idx]
        yy = y[idx]
        if M.auc(y, te[c].values.astype(float)) < 0.5:
            s = -s
        fk = s[yy == 0]
        if yy.sum() < 5 or len(fk) < 20:
            return float("nan")
        thr = np.quantile(fk, 1 - fpr)
        se = (s[yy == 1] >= thr).mean(); fp = (fk >= thr).mean()
        return se / fp if fp > 0 else float("nan")

    print(f"\n  {'feature':<14}" + "".join(
        f"{f'LR@{int(t*100)}%':>11}{'95% CI':>15}" for t in (0.14, 0.05)))
    print("  " + "-" * 66)
    for c in cols:
        line = f"  {c:<14}"
        for t in (0.14, 0.05):
            pt = lr(c, np.arange(n), t)
            bs = np.array([lr(c, rng.integers(0, n, n), t) for _ in range(500)], float)
            bs = bs[~np.isnan(bs)]
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
            line += f"{pt:>11.2f}{f'{lo:.2f}-{hi:.2f}':>15}"
        print(line)


if __name__ == "__main__":
    main()
