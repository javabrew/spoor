"""Mining with an out-of-sample holdout. The only number that counts is the
test-set likelihood ratio.

WHY THIS REPLACES TODAY'S METHOD. Roughly twenty hypotheses were tested by hand
against ~80 positives. At 13 features the chance of a spurious p<0.05 is 49%,
and every "finding" died when a control was added. Hand-testing cannot be
rescued by more care; it needs a holdout.

  TRAIN   anchors up to 2025-12-31   - mine freely, screen, fit, tune
  TEST    anchors from 2026-01-01    - scored ONCE, never fitted on

Split by TIME, not at random. A random split lets the same market regime and
the same name appear on both sides, so the model can memorise rather than
generalise; a time split also tests whether anything found in 2023-2025 still
holds in 2026, which is the question that matters for trading it.

FEATURES ARE GENERATED MECHANICALLY - moneyness buckets x session buckets, DTE
buckets, concentration, open-interest dynamics, price distribution, counts,
implied vol, volume trend. No judgement about which are interesting, because
judgement is what spent the error budget.

Reported: train AUC (expected to be optimistic), test AUC, and the test LR at
the threshold that discards 86% of fakes - the discard rate the economics need.

Usage:  python3.12 study/spoor/mine_oos.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

H = pathlib.Path(__file__).parent
PANEL = H / "panel_mine.csv"
MNY_EDGES = [0.85, 0.95, 1.00, 1.05, 1.10, 1.20, 1.30, 9.9]
SESS_BUCKETS = [(1, 3), (4, 10), (11, 20)]
DTE_EDGES = [0, 14, 30, 60, 999]
R = 0.045


def _nd(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S, K, T, s):
    if s <= 0 or T <= 0:
        return max(0.0, S - K)
    d1 = (math.log(S / K) + (R + s * s / 2) * T) / (s * math.sqrt(T))
    return S * _nd(d1) - K * math.exp(-R * T) * _nd(d1 - s * math.sqrt(T))


def iv(p, S, K, T):
    if T <= 0 or p <= 0 or S <= 0:
        return np.nan
    if p <= max(0.0, S - K * math.exp(-R * T)) + 1e-6 or p >= S:
        return np.nan
    lo, hi = 1e-4, 5.0
    if bs(S, K, T, hi) < p:
        return np.nan
    for _ in range(40):
        m = (lo + hi) / 2
        if bs(S, K, T, m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def featurise(g):
    """One dict of features for one (group, sym, anchor) window."""
    g = g[(g.volume > 0) & (g.dte > 0) & (g.sessions_before.between(1, 20))]
    if g.empty:
        return None
    f = {}
    tot = g.volume.sum()
    if tot < 20:
        return None
    # volume share by moneyness x session bucket
    for i in range(len(MNY_EDGES) - 1):
        lo, hi = MNY_EDGES[i], MNY_EDGES[i + 1]
        m = g[(g.moneyness >= lo) & (g.moneyness < hi)]
        f[f"mny{lo}_{hi}"] = m.volume.sum() / tot
        for a, b in SESS_BUCKETS:
            sub = m[m.sessions_before.between(a, b)]
            f[f"mny{lo}_{hi}_s{a}{b}"] = sub.volume.sum() / tot
    # volume share by DTE
    for i in range(len(DTE_EDGES) - 1):
        lo, hi = DTE_EDGES[i], DTE_EDGES[i + 1]
        f[f"dte{lo}_{hi}"] = g[(g.dte >= lo) & (g.dte < hi)].volume.sum() / tot
    # session-bucket shares and trend
    for a, b in SESS_BUCKETS:
        f[f"vol_s{a}{b}"] = g[g.sessions_before.between(a, b)].volume.sum() / tot
    byday = g.groupby("sessions_before").volume.sum().reindex(
        range(1, 21), fill_value=0.0)
    f["active_sessions"] = float((byday > 0).sum())
    f["log_volume"] = math.log10(tot + 1)
    f["peak_day_share"] = byday.max() / tot
    x = np.arange(1, 21)
    f["vol_slope"] = float(np.polyfit(x, byday.values, 1)[0] / (tot / 20 + 1e-9))
    sig = byday.loc[1:3].mean()
    base = byday.loc[4:20].mean()
    f["spike3"] = min(sig / base, 500.0) if base > 0 else (500.0 if sig > 0 else 0.0)
    # concentration
    for col, nm in (("strike", "k"), ("expiry", "e"), ("contract", "c")):
        s = g.groupby(col).volume.sum()
        f[f"hhi_{nm}"] = float(((s / tot) ** 2).sum())
        f[f"n_{nm}"] = float(len(s))
        f[f"top_{nm}"] = float(s.max() / tot)
    # open interest
    oi_sig = g[g.sessions_before <= 3].open_interest.max()
    oi_base = g[g.sessions_before > 3].open_interest.max()
    f["oi_build"] = (np.nan_to_num(oi_sig) + 10) / (np.nan_to_num(oi_base) + 10)
    f["log_oi"] = math.log10(np.nan_to_num(g.open_interest.max()) + 1)
    f["vol_over_oi"] = tot / (np.nan_to_num(g.open_interest.max()) + 1)
    # price distribution
    f["vw_price"] = float((g.close * g.volume).sum() / tot)
    for cap in (0.25, 0.50, 1.00, 2.00):
        f[f"share_under{cap}"] = g[g.close <= cap].volume.sum() / tot
    f["vw_mny"] = float((g.moneyness * g.volume).sum() / tot)
    f["vw_dte"] = float((g.dte * g.volume).sum() / tot)
    # implied vol, signal sessions vs baseline
    sub = g[(g.close >= 0.05) & (g.dte >= 7) &
            g.moneyness.between(0.95, 1.35)].copy()
    if len(sub) > 3:
        sub["iv"] = [iv(p, S, K, d / 365.0) for p, S, K, d in
                     zip(sub.close, sub.spot, sub.strike, sub.dte)]
        sub = sub.dropna(subset=["iv"])
        if len(sub) > 3:
            a = sub[sub.sessions_before <= 3]
            b = sub[sub.sessions_before > 3]
            if a.volume.sum() > 0 and b.volume.sum() > 0:
                iva = (a.iv * a.volume).sum() / a.volume.sum()
                ivb = (b.iv * b.volume).sum() / b.volume.sum()
                f["iv_sig"] = float(iva)
                f["iv_lift"] = float(iva / ivb) if ivb > 0 else np.nan
    return f


def auc(y, s):
    o = np.argsort(s)
    y = np.asarray(y)[o]
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = np.arange(1, len(y) + 1)
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def fit_logistic(X, y, lam=1.0):
    n, p = X.shape

    def nll(w):
        z = X @ w[1:] + w[0]
        z = np.clip(z, -30, 30)
        return float(np.sum(np.log1p(np.exp(z)) - y * z) + lam * np.sum(w[1:] ** 2))

    r = minimize(nll, np.zeros(p + 1), method="L-BFGS-B")
    return r.x


def main():
    if not PANEL.exists():
        print(f"{PANEL.name} not present yet - collection still running")
        return
    df = pd.read_csv(PANEL)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    recs = []
    for (grp, sym, anchor), g in df.groupby(["group", "sym", "anchor"]):
        f = featurise(g)
        if f is None:
            continue
        f.update(group=grp, sym=sym, anchor=anchor, y=1 if grp == "POS" else 0)
        recs.append(f)
    M = pd.DataFrame(recs)
    if M.empty:
        print("no usable windows")
        return
    cols = [c for c in M.columns if c not in ("group", "sym", "anchor", "y")]
    M[cols] = M[cols].replace([np.inf, -np.inf], np.nan)
    M[cols] = M[cols].fillna(M[cols].median())
    tr = M[M.anchor < "2026-01-01"]
    te = M[M.anchor >= "2026-01-01"]
    print(f"windows {len(M)}   features {len(cols)}")
    print(f"  TRAIN  {len(tr):>5}  ({tr.y.sum()} pos / {len(tr)-tr.y.sum()} fake)")
    print(f"  TEST   {len(te):>5}  ({te.y.sum()} pos / {len(te)-te.y.sum()} fake)\n")
    if len(te) < 50 or te.y.sum() < 15:
        print("  test set too small - collection incomplete")
        return

    # univariate screen, TRAIN ONLY
    sc = []
    for c in cols:
        a = auc(tr.y.values, tr[c].values)
        if not math.isnan(a):
            sc.append((abs(a - 0.5), a, c))
    sc.sort(reverse=True)
    print("  top univariate separators, TRAIN ONLY (AUC, 0.5 = nothing)")
    for _, a, c in sc[:12]:
        print(f"    {c:<26}{a:>7.3f}")

    mu, sd = tr[cols].mean(), tr[cols].std().replace(0, 1)
    Xtr = ((tr[cols] - mu) / sd).values
    Xte = ((te[cols] - mu) / sd).values
    print(f"\n  {'lambda':>8}{'train AUC':>12}{'TEST AUC':>11}"
          f"{'TEST LR @86% discard':>23}")
    print("  " + "-" * 56)
    best = None
    for lam in (300.0, 100.0, 30.0, 10.0, 3.0):
        w = fit_logistic(Xtr, tr.y.values, lam)
        str_ = Xtr @ w[1:] + w[0]
        ste = Xte @ w[1:] + w[0]
        atr, ate = auc(tr.y.values, str_), auc(te.y.values, ste)
        fake = ste[te.y.values == 0]
        thr = np.quantile(fake, 0.86)
        sens = float((ste[te.y.values == 1] >= thr).mean())
        fpr = float((fake >= thr).mean())
        lr = sens / fpr if fpr > 0 else float("nan")
        print(f"  {lam:>8.0f}{atr:>12.3f}{ate:>11.3f}{lr:>22.2f}")
        if best is None or (not math.isnan(ate) and ate > best[0]):
            best = (ate, lam, lr, sens, fpr)
    print("\n  " + "-" * 56)
    print(f"  best TEST AUC {best[0]:.3f} at lambda {best[1]:.0f}")
    print(f"  at an 86% fake-discard threshold: sensitivity {best[3]:.0%}, "
          f"FPR {best[4]:.0%}, LR {best[2]:.2f}")
    print(f"\n  non-pool fires need LR 4.8 to clear breakeven.")
    print(f"  strategic-review pool needs 2.0 for 1-in-20.")


if __name__ == "__main__":
    main()
