"""Mechanically generated features, nothing privileged. Let the data rank them.

The user: "If we mine, would the miner tell you spike3 is good, maybe not.
Unknown properties of the data, this is what we are looking for."

Every feature tested today was one Claude designed, which means the search only
ever covered Claude's hypotheses - and every one of them landed at the same
LR 2-3, probably because they were all restatements of option volume. This
builds the feature set COMBINATORIALLY instead:

  moneyness x session, moneyness x DTE, session x DTE, price x session,
  moneyness x price - as volume shares, open-interest shares, contract counts
  and early/late ratios.

~300 features, none of them chosen because they sounded meaningful. spike3 and
vol/OI are included as two rows among the rest, with no special status, so the
ranking says whether the production detector is even competitive.

DISCIPLINE. Univariate ranking is computed on TRAIN only (anchors before 2026).
The top rows are then scored ONCE on 2026. A train rank with a collapsing test
score is the normal outcome of mining and is reported rather than hidden.

Usage:  python3.12 study/spoor/mine_wide.py
"""
import csv
import math
import pathlib
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
MNY = [(0, 0.95), (0.95, 1.00), (1.00, 1.05), (1.05, 1.10),
       (1.10, 1.20), (1.20, 1.40), (1.40, 9.9)]
SESS = [(1, 2), (3, 4), (5, 6), (7, 10), (11, 20)]
DTE = [(7, 21), (22, 45), (46, 90), (91, 999)]
PX = [(0, 0.25), (0.25, 1.00), (1.00, 2.00), (2.00, 1e9)]


def tag(lo, hi, p=2):
    f = f"{{:.{p}f}}"
    return f"{f.format(lo)}-{f.format(hi)}" if hi < 1e8 else f"{f.format(lo)}+"


def featurise(g):
    g = g[(g.volume > 0) & (g.dte >= 7) & (g.sessions_before.between(1, 20))]
    if g.empty:
        return None
    tv = g.volume.sum()
    if tv < 20:
        return None
    f = {}
    m, s, d, p, v, o = (g.moneyness.values, g.sessions_before.values,
                        g.dte.values, g.close.values, g.volume.values,
                        g.open_interest.fillna(0).values)
    oi_tot = max(o.sum(), 1.0)
    # all two-way crossings, mechanically
    for a, (alo, ahi) in enumerate(MNY):
        ma = (m >= alo) & (m < ahi)
        f[f"M{a}"] = v[ma].sum() / tv
        f[f"M{a}_oi"] = o[ma].sum() / oi_tot
        f[f"M{a}_n"] = float(ma.sum())
        for b, (blo, bhi) in enumerate(SESS):
            mb = ma & (s >= blo) & (s <= bhi)
            f[f"M{a}S{b}"] = v[mb].sum() / tv
        for c, (clo, chi) in enumerate(DTE):
            mc = ma & (d >= clo) & (d <= chi)
            f[f"M{a}D{c}"] = v[mc].sum() / tv
        for e, (elo, ehi) in enumerate(PX):
            me = ma & (p >= elo) & (p < ehi)
            f[f"M{a}P{e}"] = v[me].sum() / tv
    for b, (blo, bhi) in enumerate(SESS):
        mb = (s >= blo) & (s <= bhi)
        f[f"S{b}"] = v[mb].sum() / tv
        f[f"S{b}_oi"] = o[mb].sum() / oi_tot
        for c, (clo, chi) in enumerate(DTE):
            mc = mb & (d >= clo) & (d <= chi)
            f[f"S{b}D{c}"] = v[mc].sum() / tv
        for e, (elo, ehi) in enumerate(PX):
            me = mb & (p >= elo) & (p < ehi)
            f[f"S{b}P{e}"] = v[me].sum() / tv
    for c, (clo, chi) in enumerate(DTE):
        mc = (d >= clo) & (d <= chi)
        f[f"D{c}"] = v[mc].sum() / tv
    for e, (elo, ehi) in enumerate(PX):
        me = (p >= elo) & (p < ehi)
        f[f"P{e}"] = v[me].sum() / tv
    # early/late ratio inside every moneyness and price bucket
    early = (s >= 7)
    late = (s <= 6)
    for a, _ in enumerate(MNY):
        ma = (m >= MNY[a][0]) & (m < MNY[a][1])
        e_, l_ = v[ma & early].sum(), v[ma & late].sum()
        f[f"M{a}_ratio"] = (l_ + 1) / (e_ + 1)
    for e, _ in enumerate(PX):
        me = (p >= PX[e][0]) & (p < PX[e][1])
        a_, b_ = v[me & early].sum(), v[me & late].sum()
        f[f"P{e}_ratio"] = (b_ + 1) / (a_ + 1)
    f["TOT_log"] = math.log10(tv + 1)
    f["OI_log"] = math.log10(o.max() + 1)
    f["NCON"] = float(len(set(zip(g.strike.values, g.expiry.values))))
    # the production detector, as two ordinary rows
    band = (m >= 1.00) & (m < 1.30) & (p > 0) & (p <= 2.00)
    bd = defaultdict(float)
    for ss, vv in zip(s[band], v[band]):
        bd[ss] += vv
    sig = np.mean([bd.get(x, 0.0) for x in (1, 2, 3)])
    base = np.mean([bd.get(x, 0.0) for x in range(4, 21)])
    f["spike3"] = (sig / base) if base > 0 else (50.0 if sig > 0 else 0.0)
    pk = o[band].max() if band.any() else 0.0
    f["vol_over_oi"] = (sum(bd.get(x, 0.0) for x in (1, 2, 3)) / pk) if pk > 0 else 0.0
    return f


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
    print(f"  {len(cols)} mechanically generated features, nothing privileged")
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
    rng = np.random.default_rng(404)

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

    print(f"  TOP 18 BY TRAIN AUC, then scored on 2026")
    print(f"  {'#':>3}{'feature':<14}{'train AUC':>11}{'TEST LR@14%':>13}"
          f"{'TEST LR@5%':>12}{'95% CI @5%':>16}   meaning")
    print("  " + "-" * 104)
    MEAN = {}
    for a, (alo, ahi) in enumerate(MNY):
        MEAN[f"M{a}"] = f"mny {tag(alo,ahi)}"
    for b, (blo, bhi) in enumerate(SESS):
        MEAN[f"S{b}"] = f"sess {blo}-{bhi}"
    for c_, (clo, chi) in enumerate(DTE):
        MEAN[f"D{c_}"] = f"dte {clo}-{chi}"
    for e, (elo, ehi) in enumerate(PX):
        MEAN[f"P{e}"] = f"px {tag(elo,ehi)}"
    def explain(c):
        out = []
        import re
        for part in re.findall(r"[MSDP]\d", c):
            out.append(MEAN.get(part, part))
        sfx = ""
        if c.endswith("_oi"): sfx = " [open interest]"
        elif c.endswith("_n"): sfx = " [contract count]"
        elif c.endswith("_ratio"): sfx = " [late/early ratio]"
        return (" x ".join(out) + sfx) if out else c
    for i, (_, a, c) in enumerate(rank[:18], 1):
        pt14 = lr(c, np.arange(n), 0.14)
        pt5 = lr(c, np.arange(n), 0.05)
        bs = np.array([lr(c, rng.integers(0, n, n), 0.05) for _ in range(400)], float)
        bs = bs[np.isfinite(bs)]
        lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
        print(f"  {i:>3}{c:<14}{a:>11.3f}{pt14:>13.2f}{pt5:>12.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>16}   {explain(c)}")
    pos = {c: i for i, (_, _, c) in enumerate(rank, 1)}
    print(f"\n  WHERE THE PRODUCTION DETECTOR RANKS, out of {len(rank)}:")
    for c in ("spike3", "vol_over_oi"):
        if c in pos:
            a = [x for x in rank if x[2] == c][0][1]
            print(f"    {c:<14}rank {pos[c]:>4} of {len(rank)}   train AUC {a:.3f}"
                  f"   TEST LR@5% {lr(c, np.arange(n), 0.05):.2f}")


if __name__ == "__main__":
    main()
