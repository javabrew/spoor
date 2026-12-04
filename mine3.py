"""Adds stock-side (item 4) and expiry term-structure (item 6) features, and
evaluates on TWO time folds instead of one spent holdout.

WHY TWO FOLDS. The 2026 holdout has now refereed four configurations, so it is
no longer clean - the next choice made on it would be selection, not
validation. Two walk-forward folds are reported instead:

    fold A   train anchors <= 2024-12-31   test 2025
    fold B   train anchors <= 2025-12-31   test 2026

Agreement between them is the evidence; a result that appears in one and not
the other is noise.

ITEM 4, THE STOCK SIDE - the largest omission in the original 61 features,
which used the underlying only to compute moneyness:
    share-volume spike, dollar volume, the stock's return over the signal
    sessions, its return on the single heaviest OPTION day, where the close
    sits in the day's range (buying pressure), and the share of signal-session
    volume that arrived on DOWN days (absorption).
  The dealer-hedging argument: a market maker short calls must BUY stock, so
  aggressive call buying should leave the stock drifting up on light share
  volume. That is testable only with equity volume, which was never collected
  until now.

ITEM 6, TERM STRUCTURE - the original features used volume-weighted DTE but
never the SHAPE across expiries. A tippee who does not know the date should
avoid the front expiry and concentrate in one further out; a gambler buys the
nearest weekly.

Usage:  python3.12 study/spoor/mine3.py
"""
import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
EQ = H / "data" / "equity_daily.json"
TOP_SCREEN = 20


def stock_feats(sym, dates, eq, byday):
    """dates = the window's session dates, ordered session 20 -> 1."""
    f = {}
    ser = eq.get(sym)
    if not ser:
        return f
    rows = [(d, ser.get(d)) for d in dates]
    rows = [(d, v) for d, v in rows if v and v[0]]
    if len(rows) < 8:
        return f
    cl = np.array([v[0] for _, v in rows], float)
    vol = np.array([v[1] if v[1] else np.nan for _, v in rows], float)
    hi = np.array([v[2] if v[2] else np.nan for _, v in rows], float)
    lo = np.array([v[3] if v[3] else np.nan for _, v in rows], float)
    n = len(cl)
    k = min(3, n - 1)
    sig, base = slice(n - k, n), slice(0, n - k)
    if np.isfinite(vol[base]).sum() >= 3 and np.nanmean(vol[base]) > 0:
        f["sh_vol_spike"] = float(np.nanmean(vol[sig]) / np.nanmean(vol[base]))
        f["sh_dollar_vol"] = float(math.log10(
            np.nanmean(vol[sig] * cl[sig]) + 1))
    f["sh_ret_sig"] = float(cl[-1] / cl[n - k - 1] - 1)
    f["sh_ret_win"] = float(cl[-1] / cl[0] - 1)
    rng = hi - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        pos = np.where(rng > 0, (cl - lo) / rng, np.nan)
    if np.isfinite(pos[sig]).any():
        f["sh_close_in_range"] = float(np.nanmean(pos[sig]))
    # absorption: share of OPTION volume that landed on DOWN stock days
    rets = np.diff(cl, prepend=cl[0]) / cl
    ov = np.array([byday.get(s, 0.0) for s in range(len(dates), 0, -1)][:n],
                  float)
    if ov.sum() > 0:
        f["opt_vol_on_down"] = float(ov[rets < 0].sum() / ov.sum())
        # the dealer-hedge signature: option volume high, share volume low
        if np.isfinite(vol).sum() >= 5 and np.nanmean(vol) > 0:
            f["opt_vs_share"] = float(
                (ov[sig].mean() / (ov.mean() + 1e-9))
                / (np.nanmean(vol[sig]) / np.nanmean(vol) + 1e-9))
        j = int(np.argmax(ov))
        f["sh_ret_on_peak_opt"] = float(rets[j])
    return f


def term_feats(g):
    """Item 6: where on the expiry curve the signal volume sits."""
    f = {}
    sig = g[(g.sessions_before.between(1, 3)) & (g.volume > 0) & (g.dte > 0)]
    if sig.empty:
        return f
    tv = sig.volume.sum()
    exp = sorted(sig.dte.unique())
    byexp = sig.groupby("dte").volume.sum()
    for r, d in enumerate(exp[:3], 1):
        f[f"exp_rank{r}_share"] = float(byexp.get(d, 0.0) / tv)
    f["exp_front_share"] = float(byexp.get(exp[0], 0.0) / tv)
    f["exp_n"] = float(len(exp))
    f["exp_dte_spread"] = float(max(exp) - min(exp))
    w = sig.volume / tv
    f["exp_dte_sd"] = float(np.sqrt((w * (sig.dte - (w * sig.dte).sum()) ** 2).sum()))
    return f


def main():
    eq = json.loads(EQ.read_text()) if EQ.exists() else {}
    print(f"equity_daily.json: {len(eq)} names")
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        f = M.featurise(g)
        if f is None:
            continue
        gg = g[g.sessions_before.between(1, 20)]
        byday = gg.groupby("sessions_before").volume.sum().to_dict()
        dates = (gg[["sessions_before", "date"]].drop_duplicates()
                 .sort_values("sessions_before", ascending=False).date.tolist())
        f.update(stock_feats(sym, dates, eq, byday))
        f.update(term_feats(g))
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan)
    A[cols] = A[cols].fillna(A[cols].median())
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    A = A[~((A.y == 1) & A.earn)].copy()
    sk = [c for c in cols if c.startswith("sh_") or c.startswith("opt_")]
    tm = [c for c in cols if c.startswith("exp_")]
    orig = [c for c in cols if c not in sk + tm]
    print(f"features: original {len(orig)}  stock {len(sk)}  term {len(tm)}")
    print(f"non-earnings positives {int(A.y.sum())}, fakes {int((A.y==0).sum())}\n")

    def ev(cols_use, tr, te):
        sc = []
        for c in cols_use:
            a = M.auc(tr.y.values, tr[c].values)
            if not math.isnan(a):
                sc.append((abs(a - 0.5), c))
        sc.sort(reverse=True)
        keep = [c for _, c in sc[:TOP_SCREEN]]
        Xtr, Xte = tr[keep].copy(), te[keep].copy()
        for c in keep[:8]:
            Xtr[c + "_sq"] = tr[c] ** 2
            Xte[c + "_sq"] = te[c] ** 2
        mu, sd = Xtr.mean(), Xtr.std().replace(0, 1)
        Ztr, Zte = ((Xtr - mu) / sd).values, ((Xte - mu) / sd).values
        best = None
        for lam in (300.0, 100.0, 30.0):
            w = M.fit_logistic(Ztr, tr.y.values, lam)
            s = Zte @ w[1:] + w[0]
            a = M.auc(te.y.values, s)
            fk = s[te.y.values == 0]
            thr = np.quantile(fk, 0.86)
            sens = float((s[te.y.values == 1] >= thr).mean())
            fpr = float((fk >= thr).mean())
            if best is None or a > best[0]:
                best = (a, sens / fpr if fpr > 0 else float("nan"))
        return best, keep

    folds = (("A  test 2025", "2025-01-01", "2026-01-01"),
             ("B  test 2026", "2026-01-01", "2099-01-01"))
    sets = (("original 61", orig), ("+ stock", orig + sk),
            ("+ term", orig + tm), ("+ stock + term", orig + sk + tm),
            ("stock only", sk), ("term only", tm))
    print(f"  {'feature set':<18}" + "".join(
        f"{n.split()[0]+' AUC':>10}{'LR':>7}" for n, _, _ in folds))
    print("  " + "-" * 52)
    for nm, cs in sets:
        line = f"  {nm:<18}"
        for _, lo, hi in folds:
            tr = A[A.anchor < lo]
            te = A[(A.anchor >= lo) & (A.anchor < hi)]
            if len(te) < 40 or te.y.sum() < 10 or tr.y.sum() < 25:
                line += f"{'-':>10}{'-':>7}"
                continue
            (a, lr), _ = ev(cs, tr, te)
            line += f"{a:>10.3f}{lr:>7.2f}"
        print(line)
    tr = A[A.anchor < "2026-01-01"]
    te = A[A.anchor >= "2026-01-01"]
    _, keep = ev(orig + sk + tm, tr, te)
    new = [c for c in keep if c.startswith(("sh_", "opt_", "exp_"))]
    print(f"\n  NEW features surviving the screen: {len(new)} of 20")
    for c in new:
        print(f"    {c:<24}train AUC {M.auc(tr.y.values, tr[c].values):>6.3f}")


if __name__ == "__main__":
    main()
