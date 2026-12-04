"""Do the events-only findings also separate events from NON-events?

The three findings came from two different questions, and only the first was a
detection test:

  from deals-vs-nondeals mining:  volume beyond ~1.27 moneyness
  from events-ONLY mining:        open interest and volume in long-dated
                                  expiries during the EARLIEST sessions
                                  (sb3_oi, db4sb3)

The second pair was found by asking which deals PAY, with no non-events in the
sample at all. So they are validated as payoff selectors and completely
untested as detectors. A feature can rank deals by size and still fire just as
often on quiet names - in which case it tells you what to buy once you have a
candidate, and nothing about finding one.

This runs them against the fakes, with the one control that has mattered all
day: the fake pool was sampled from names with deep price history, so it is
more liquid than the deal targets. Restricting to names that appear in BOTH
groups removes that, and every result is reported both ways.

Quantile edges are taken from the TRAIN rows only. Train ranks nothing here -
the features were already chosen - so the 2026 set is a clean read.

Usage:  python3.12 study/spoor/validate_vs_fakes.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent


def qedges(v, nq=5):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    q = np.quantile(v, np.linspace(0, 1, nq + 1))
    out = [-np.inf]
    for x in q[1:-1]:
        if x > out[-1]:
            out.append(x)
    return out + [np.inf]


def main():
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df.volume > 0) & (df.dte >= 7) & (df.sessions_before.between(1, 20))]
    tr_rows = df[df.anchor < "2026-01-01"]
    EM, ED = qedges(tr_rows.moneyness), qedges(tr_rows.dte)
    ES = [-np.inf, 3.5, 6.5, 10.5, np.inf]
    print(f"  moneyness edges {[round(x,3) for x in EM[1:-1]]}")
    print(f"  dte edges       {[int(x) for x in ED[1:-1]]}\n")
    df = df.assign(mb=np.digitize(df.moneyness, EM[1:-1]),
                   db=np.digitize(df.dte, ED[1:-1]),
                   sb=np.digitize(df.sessions_before, ES[1:-1]))
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        tv = g.volume.sum()
        if tv < 20:
            continue
        oi = max(g.open_interest.fillna(0).sum(), 1.0)
        f = {
            "mb4": g.volume[g.mb == 4].sum() / tv,
            "mb34": g.volume[g.mb >= 3].sum() / tv,
            "sb3_oi": g.open_interest[g.sb == 3].fillna(0).sum() / oi,
            "db4sb3": g.volume[(g.db == 4) & (g.sb == 3)].sum() / tv,
            "db4": g.volume[g.db == 4].sum() / tv,
            "sb3": g.volume[g.sb == 3].sum() / tv,
        }
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = ["mb4", "mb34", "sb3_oi", "db4sb3", "db4", "sb3"]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    NE = A[~((A.y == 1) & A.earn)]
    both = set(NE[NE.y == 1].sym) & set(NE[NE.y == 0].sym)
    rng = np.random.default_rng(2026)

    def report(D, lbl):
        te = D[D.anchor >= "2026-01-01"].reset_index(drop=True)
        tr = D[D.anchor < "2026-01-01"]
        if len(te) < 40 or te.y.sum() < 10:
            print(f"  {lbl}: too small ({len(te)}, {int(te.y.sum())} pos)")
            return
        y = te.y.values
        n = len(te)
        print(f"\n  {lbl}")
        print(f"    train {len(tr)} ({int(tr.y.sum())} pos)   "
              f"test {n} ({int(y.sum())} pos)")
        print(f"    {'feature':<10}{'POS':>9}{'FAKE':>9}{'LR@14%':>9}"
              f"{'LR@5%':>8}{'95% CI @5%':>15}")
        print("    " + "-" * 60)
        for c in cols:
            s0 = te[c].values.astype(float)
            flip = M.auc(tr.y.values, tr[c].values) < 0.5

            def lr(idx, fpr):
                s = s0[idx] * (-1 if flip else 1)
                yy = y[idx]
                fk = s[yy == 0]
                if yy.sum() < 5 or len(fk) < 15:
                    return float("nan")
                t = np.quantile(fk, 1 - fpr)
                return ((s[yy == 1] >= t).mean()) / max((fk >= t).mean(), 1e-9)
            bs = np.array([lr(rng.integers(0, n, n), 0.05) for _ in range(500)],
                          float)
            bs = bs[np.isfinite(bs)]
            lo, hi = (np.percentile(bs, [2.5, 97.5]) if len(bs) else (np.nan, np.nan))
            print(f"    {c:<10}{te[te.y==1][c].median():>9.3f}"
                  f"{te[te.y==0][c].median():>9.3f}"
                  f"{lr(np.arange(n),0.14):>9.2f}{lr(np.arange(n),0.05):>8.2f}"
                  f"{f'{lo:.2f}-{hi:.2f}':>15}")
    report(NE, "ALL WINDOWS")
    report(NE[NE.sym.isin(both)], "NAMES IN BOTH GROUPS (liquidity controlled)")
    print(f"\n  a feature that ranks deals by payoff but has LR ~1 here is a")
    print(f"  TRADE-SELECTION rule, not a detector.")


if __name__ == "__main__":
    main()
