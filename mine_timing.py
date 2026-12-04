"""Temporal dynamics, generated mechanically. Does activity accelerate?

The user: "concentration of trades at ask somewhere, or bursts more often as we
get closer, or whatever miner finds."

The ask-side half needs intraday bars, which are still collecting. This is the
burst-timing half, and like mine_wide.py it generates the features
combinatorially rather than from a hypothesis:

  BURSTS      a session whose volume is >= k x the window's own median, for
              k in 2, 3, 5, 10 - so "burst" is not one arbitrary threshold
  WHERE       burst counts in sessions 1-3, 4-6, 7-10, 11-20, and every ratio
              between those blocks, which is what "more often as we get closer"
              actually means
  ACCELERATION ratio of ratios: (1-3 / 4-6) divided by (4-6 / 7-10), so a
              window whose activity is compounding scores high and one that is
              merely busy does not
  SHAPE       slope of volume across the window, position of the peak session,
              Gini and HHI of the daily distribution, longest run of active
              sessions, gap since the last burst
  CROSSED     each of the above computed separately inside the cheap band
              (price <= $0.50) and the near-money band, because the earlier
              work suggests they behave differently

Nothing here is privileged. Train ranks, 2026 scores once.

Usage:  python3.12 study/spoor/mine_timing.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
BLOCKS = [(1, 3), (4, 6), (7, 10), (11, 20)]
KS = (2, 3, 5, 10)
SUBSETS = (("all", None), ("chp", (0.0, 0.50)), ("nm", (0.50, 2.00)))


def block_feats(byday, pre):
    f = {}
    v = np.array([byday.get(s, 0.0) for s in range(1, 21)], float)
    tot = v.sum()
    if tot <= 0:
        return f
    med = np.median(v[v > 0]) if (v > 0).any() else 0.0
    sums = {}
    for i, (lo, hi) in enumerate(BLOCKS):
        seg = v[lo - 1:hi]
        sums[i] = seg.sum()
        f[f"{pre}_blk{i}"] = seg.sum() / tot
        f[f"{pre}_blk{i}_act"] = float((seg > 0).sum()) / (hi - lo + 1)
    # every block ratio - "more often as we get closer"
    for i in range(len(BLOCKS)):
        for j in range(i + 1, len(BLOCKS)):
            f[f"{pre}_r{i}{j}"] = (sums[i] + 1) / (sums[j] + 1)
    # acceleration: is the ratio itself growing
    f[f"{pre}_accel"] = ((sums[0] + 1) / (sums[1] + 1)) / \
                        max((sums[1] + 1) / (sums[2] + 1), 1e-9)
    # bursts at several thresholds
    for k in KS:
        b = (v >= k * med) if med > 0 else (v > 0)
        f[f"{pre}_nb{k}"] = float(b.sum())
        for i, (lo, hi) in enumerate(BLOCKS):
            f[f"{pre}_nb{k}_blk{i}"] = float(b[lo - 1:hi].sum())
        early = b[6:].sum(); late = b[:6].sum()
        f[f"{pre}_burst_ratio{k}"] = (late + 1) / (early + 1)
        idx = np.where(b)[0]
        f[f"{pre}_last_burst{k}"] = float(idx.min() + 1) if len(idx) else 21.0
    # shape
    x = np.arange(1, 21)
    f[f"{pre}_slope"] = float(np.polyfit(x, v, 1)[0] / (tot / 20 + 1e-9))
    f[f"{pre}_peak_at"] = float(np.argmax(v) + 1)
    f[f"{pre}_peak_share"] = float(v.max() / tot)
    p = np.sort(v / tot)
    n = len(p)
    f[f"{pre}_gini"] = float((2 * np.arange(1, n + 1) - n - 1).dot(p) / n)
    f[f"{pre}_hhi"] = float(((v / tot) ** 2).sum())
    run = best = 0
    for z in v:
        run = run + 1 if z > 0 else 0
        best = max(best, run)
    f[f"{pre}_maxrun"] = float(best)
    f[f"{pre}_nactive"] = float((v > 0).sum())
    return f


def featurise(g):
    g = g[(g.volume > 0) & (g.dte >= 7) & (g.sessions_before.between(1, 20))]
    if g.empty or g.volume.sum() < 20:
        return None
    out = {}
    for name, rng in SUBSETS:
        sub = g if rng is None else g[(g.close > rng[0]) & (g.close <= rng[1])]
        if sub.empty:
            continue
        byday = sub.groupby("sessions_before").volume.sum().to_dict()
        out.update(block_feats(byday, name))
    return out or None


def main():
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        f = featurise(g)
        if f is None:
            continue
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
    print(f"  {len(cols)} timing features, generated combinatorially")
    print(f"  TRAIN {len(tr)} ({int(tr.y.sum())} pos)   "
          f"TEST {len(te)} ({int(te.y.sum())} pos)\n")
    rank = []
    for c in cols:
        a = M.auc(tr.y.values, tr[c].values)
        if not math.isnan(a):
            rank.append((abs(a - 0.5), a, c))
    rank.sort(reverse=True)
    y = te.y.values
    n = len(te)
    rng = np.random.default_rng(909)

    def lr(c, idx, fpr):
        s = te[c].values.astype(float)[idx]
        yy = y[idx]
        if M.auc(tr.y.values, tr[c].values) < 0.5:
            s = -s
        fk = s[yy == 0]
        if yy.sum() < 5 or len(fk) < 15:
            return float("nan")
        t = np.quantile(fk, 1 - fpr)
        return ((s[yy == 1] >= t).mean()) / max((fk >= t).mean(), 1e-9)

    print(f"  {'#':>3}{'feature':<22}{'train AUC':>11}{'dir':>5}"
          f"{'TEST LR@14%':>13}{'TEST LR@5%':>12}{'95% CI @5%':>15}")
    print("  " + "-" * 84)
    for i, (_, a, c) in enumerate(rank[:16], 1):
        bs = np.array([lr(c, rng.integers(0, n, n), 0.05) for _ in range(400)], float)
        bs = bs[np.isfinite(bs)]
        lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
        print(f"  {i:>3}{c:<22}{a:>11.3f}{('+' if a > 0.5 else '-'):>5}"
              f"{lr(c, np.arange(n), 0.14):>13.2f}{lr(c, np.arange(n), 0.05):>12.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>15}")
    print(f"\n  ACCELERATION and BURST-TIMING features specifically:")
    print(f"  {'feature':<24}{'rank':>6}{'train AUC':>11}{'TEST LR@5%':>12}")
    print("  " + "-" * 54)
    pos = {c: i for i, (_, _, c) in enumerate(rank, 1)}
    for c in sorted(cols):
        if ("accel" in c or "burst_ratio" in c or c.endswith(("_r01", "_r02", "_r12"))):
            a = [x for x in rank if x[2] == c]
            if a:
                print(f"  {c:<24}{pos[c]:>6}{a[0][1]:>11.3f}"
                      f"{lr(c, np.arange(n), 0.05):>12.2f}")


if __name__ == "__main__":
    main()
