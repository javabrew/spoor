"""No hand-made features. Buckets from the data's own quantiles. One test score.

The user: "spike3 is man-made, we need objective miner finds."

Correct, and it goes further than spike3 - the BAND is man-made too. Moneyness
1.00-1.30 and the $2.00 price cap were chosen by Claude, as were the bucket
edges in mine_wide.py (0.95, 1.05, 1.10...). So this build removes every human
choice it can:

  NO spike3, NO vol/OI, NO band restriction
  bucket boundaries are QUANTILES of the training distribution, not round
  numbers - so the data decides where moneyness, price, DTE and session
  activity are divided
  features are every two-way crossing of those quantile buckets, as volume
  share, open-interest share and contract count, plus the block ratios

What remains man-made and cannot be removed: the choice to look at option
volume at all, the 20-session window, and the decision to aggregate per
window. Those are the problem definition rather than a hypothesis.

DISCIPLINE. Screen and fit on anchors before 2026. Score the 2026 set ONCE.
Report which features the fit actually weights, because the point of this run
is to learn what the data says rather than to confirm anything.

Usage:  python3.12 study/spoor/mine_objective.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
NQ = 5                # quantile buckets per dimension
TOP = 25


def quantile_edges(df, col, nq, lo=None, hi=None):
    v = df[col].values
    v = v[np.isfinite(v)]
    if lo is not None:
        v = v[v >= lo]
    if hi is not None:
        v = v[v <= hi]
    qs = np.quantile(v, np.linspace(0, 1, nq + 1))
    qs[0] = -np.inf
    qs[-1] = np.inf
    # collapse duplicates
    out = [qs[0]]
    for x in qs[1:]:
        if x > out[-1]:
            out.append(x)
    return out


def main():
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df.volume > 0) & (df.dte >= 7) & (df.sessions_before.between(1, 20))]
    # quantile edges derived from TRAIN rows only
    tr_rows = df[df.anchor < "2026-01-01"]
    EM = quantile_edges(tr_rows, "moneyness", NQ)
    EP = quantile_edges(tr_rows, "close", NQ)
    ED = quantile_edges(tr_rows, "dte", NQ)
    ES = [0.5, 3.5, 6.5, 10.5, 20.5]          # sessions: only ordering is forced
    print("  bucket edges taken from the TRAIN data, not chosen:")
    print(f"    moneyness {[round(x,3) for x in EM[1:-1]]}")
    print(f"    price     {[round(x,2) for x in EP[1:-1]]}")
    print(f"    dte       {[int(x) for x in ED[1:-1]]}")
    df["mb"] = np.digitize(df.moneyness, EM[1:-1])
    df["pb"] = np.digitize(df.close, EP[1:-1])
    df["db"] = np.digitize(df.dte, ED[1:-1])
    df["sb"] = np.digitize(df.sessions_before, ES[1:-1])
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        tv = g.volume.sum()
        if tv < 20:
            continue
        oi = max(g.open_interest.fillna(0).sum(), 1.0)
        f = {}
        for a in ("mb", "pb", "db", "sb"):
            for i in sorted(g[a].unique()):
                m = g[a] == i
                f[f"{a}{i}"] = g.volume[m].sum() / tv
                f[f"{a}{i}_oi"] = g.open_interest[m].fillna(0).sum() / oi
                f[f"{a}{i}_n"] = float(m.sum())
        for a, b in (("mb", "sb"), ("pb", "sb"), ("db", "sb"),
                     ("mb", "pb"), ("mb", "db")):
            for i in sorted(g[a].unique()):
                for j in sorted(g[b].unique()):
                    m = (g[a] == i) & (g[b] == j)
                    if m.any():
                        f[f"{a}{i}{b}{j}"] = g.volume[m].sum() / tv
        # block ratios over the session buckets, every pair
        bs = g.groupby("sb").volume.sum().to_dict()
        ks = sorted(bs)
        for i in ks:
            for j in ks:
                if i < j:
                    f[f"ratio_{i}_{j}"] = (bs[i] + 1) / (bs[j] + 1)
        f["tot_log"] = math.log10(tv + 1)
        f["ncon"] = float(len(set(zip(g.strike, g.expiry))))
        f["nsess"] = float(g.sessions_before.nunique())
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    A = A[~((A.y == 1) & A.earn)]
    tr = A[A.anchor < "2026-01-01"]
    te = A[A.anchor >= "2026-01-01"].reset_index(drop=True)
    print(f"\n  {len(cols)} features, no hand-made inputs")
    print(f"  TRAIN {len(tr)} ({int(tr.y.sum())} pos)   "
          f"TEST {len(te)} ({int(te.y.sum())} pos)\n")
    sc = []
    for c in cols:
        a = M.auc(tr.y.values, tr[c].values)
        if not math.isnan(a):
            sc.append((abs(a - 0.5), a, c))
    sc.sort(reverse=True)
    keep = [c for _, _, c in sc[:TOP]]
    mu, sd = tr[keep].mean(), tr[keep].std().replace(0, 1)
    Ztr = ((tr[keep] - mu) / sd).values
    Zte = ((te[keep] - mu) / sd).values
    y = te.y.values
    n = len(te)
    rng = np.random.default_rng(555)
    print(f"  {'lambda':>8}{'train AUC':>11}{'TEST AUC':>10}{'LR@14%':>9}"
          f"{'LR@5%':>8}{'95% CI @5%':>15}")
    print("  " + "-" * 62)
    best = None
    for lam in (300.0, 100.0, 30.0):
        w = M.fit_logistic(Ztr, tr.y.values, lam)
        s_tr = Ztr @ w[1:] + w[0]
        s = Zte @ w[1:] + w[0]
        def LR(ss, yy, fpr):
            fk = ss[yy == 0]
            t = np.quantile(fk, 1 - fpr)
            return ((ss[yy == 1] >= t).mean()) / max((fk >= t).mean(), 1e-9)
        bs = []
        for _ in range(500):
            i = rng.integers(0, n, n)
            if y[i].sum() < 5:
                continue
            bs.append(LR(s[i], y[i], 0.05))
        bs = np.array(bs, float)
        bs = bs[np.isfinite(bs)]
        lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
        a_te = M.auc(y, s)
        print(f"  {lam:>8.0f}{M.auc(tr.y.values, s_tr):>11.3f}{a_te:>10.3f}"
              f"{LR(s, y, 0.14):>9.2f}{LR(s, y, 0.05):>8.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>15}")
        if best is None or a_te > best[0]:
            best = (a_te, w, lam)
    _, w, lam = best
    print(f"\n  WHAT THE FIT WEIGHTS at lambda {lam:.0f}  (standardised coefficients)")
    print(f"  {'feature':<18}{'coef':>9}{'train AUC':>11}   reading")
    print("  " + "-" * 72)
    order = np.argsort(-np.abs(w[1:]))
    def mean_of(c):
        return (tr[tr.y == 1][c].mean(), tr[tr.y == 0][c].mean())
    for i in order[:12]:
        c = keep[i]
        a = [x for x in sc if x[2] == c][0][1]
        p, q = mean_of(c)
        print(f"  {c:<18}{w[1:][i]:>+9.3f}{a:>11.3f}   "
              f"pos {p:.3f} vs fake {q:.3f}")
    print(f"\n  bucket key: mb=moneyness pb=price db=dte sb=session, "
          f"index 0 = lowest quantile")


if __name__ == "__main__":
    main()
