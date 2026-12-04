"""Which features survive the liquidity-controlled test? Sweep everything.

mb34 - volume share beyond 1.12 moneyness - held LR ~3.0 both raw and with the
fake pool's liquidity bias removed. sb3_oi looked comparable raw (1.76) and
collapsed to 0.48 once names had to appear in BOTH groups. That control is the
only filter today that has reliably separated real effects from sampling
artifacts, so this applies it to every feature at once instead of one guess at
a time.

Feature sources, all of them:
  quantile-bucket crossings from mine_objective (volume, open interest, counts)
  virgin-strike shares  - volume in contracts holding little prior OI
  per-expiry smile residual - prints above the chain's own fitted line
  stock-side realised volatility
  SEC filing counts in the 90 days before - the only non-option dimension

Reported: LR at a 5% FPR on the liquidity-controlled test set, bootstrapped.
A feature passes only if the 95% interval EXCLUDES 1.0. The expected number of
false passes is printed alongside, because sweeping ~150 features at a 5%
interval will produce several by chance and the count is what tells you whether
the survivors mean anything.

Usage:  python3.12 study/spoor/survivors.py
"""
import json
import math
import pathlib
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M
import virgin_strikes as V
import iv_over_rv as R
from smile_residual import iv as solve_iv

H = pathlib.Path(__file__).parent
D = H / "data"


def qedges(v, nq=5):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    q = np.quantile(v, np.linspace(0, 1, nq + 1))
    out = [-np.inf]
    for x in q[1:-1]:
        if x > out[-1]:
            out.append(x)
    return out + [np.inf]


def smile(g):
    gg = g[(g.sessions_before.between(1, 6)) & (g.dte >= 7) & (g.volume > 0)
           & (g.close >= 0.03)]
    if gg.empty:
        return {}
    up, tot, n = [], 0.0, 0
    for _, ch in gg.groupby(["date", "expiry"]):
        pts = []
        for px, S, K, d, v, m in zip(ch.close, ch.spot, ch.strike, ch.dte,
                                     ch.volume, ch.moneyness):
            x = solve_iv(px, S, K, d / 365.0)
            if x and 0.05 < x < 3.0:
                pts.append((m, x, v))
        if len(pts) < 4:
            continue
        X = np.array([p[0] for p in pts]); Y = np.array([p[1] for p in pts])
        A = np.vstack([np.ones_like(X), X]).T
        try:
            b, *_ = np.linalg.lstsq(A, Y, rcond=None)
        except Exception:
            continue
        res = Y - A @ b
        n += 1
        for (m, x, v), rr in zip(pts, res):
            tot += v
            if rr > 0:
                up.append((rr, v))
    if tot <= 0:
        return {}
    return {"sm_paid_up": sum(r * v for r, v in up) / tot,
            "sm_up_share": sum(v for _, v in up) / tot,
            "sm_nfit": float(n)}


def filings(sym, anchor, fil):
    out = {}
    rows = fil.get(sym)
    if not isinstance(rows, list) or not anchor:
        return out
    try:
        a = date.fromisoformat(anchor)
    except ValueError:
        return out
    lo = (a - timedelta(days=90)).isoformat()
    c = {}
    for rec in rows:
        try:
            form, item, dt = str(rec[0]).upper().strip(), rec[1], str(rec[2])
        except (TypeError, IndexError):
            continue
        if not (lo <= dt < anchor):
            continue
        c["fil_all"] = c.get("fil_all", 0) + 1
        if form == "4":
            c["fil_f4"] = c.get("fil_f4", 0) + 1
        if form == "144":
            c["fil_f144"] = c.get("fil_f144", 0) + 1
        if form.startswith(("SC 13D", "SCHEDULE 13D")):
            c["fil_13d"] = c.get("fil_13d", 0) + 1
        if form.startswith(("SC 13G", "SCHEDULE 13G")):
            c["fil_13g"] = c.get("fil_13g", 0) + 1
        if form.startswith("8-K") and item:
            for x in str(item).split(","):
                x = x.strip().replace(".", "_")
                if x:
                    c[f"fil_item{x}"] = c.get(f"fil_item{x}", 0) + 1
    return {k: float(v) for k, v in c.items()}


def main():
    eq = json.loads((D / "equity_daily.json").read_text())
    fil = json.loads((D / "filings.json").read_text())
    df = pd.read_csv(M.PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    live = df[(df.volume > 0) & (df.dte >= 7) & (df.sessions_before.between(1, 20))]
    tr_rows = live[live.anchor < "2026-01-01"]
    EM, EP, ED = (qedges(tr_rows.moneyness), qedges(tr_rows.close),
                  qedges(tr_rows.dte))
    ES = [-np.inf, 3.5, 6.5, 10.5, np.inf]
    live = live.assign(mb=np.digitize(live.moneyness, EM[1:-1]),
                       pb=np.digitize(live.close, EP[1:-1]),
                       dbk=np.digitize(live.dte, ED[1:-1]),
                       sb=np.digitize(live.sessions_before, ES[1:-1]))
    recs = []
    for (grp, sym, anchor), g in live.groupby(["group", "sym", "anchor"]):
        tv = g.volume.sum()
        if tv < 20:
            continue
        oi = max(g.open_interest.fillna(0).sum(), 1.0)
        f = {}
        for a in ("mb", "pb", "dbk", "sb"):
            for i in range(5):
                m = g[a] == i
                f[f"{a}{i}"] = g.volume[m].sum() / tv
                f[f"{a}{i}_oi"] = g.open_interest[m].fillna(0).sum() / oi
        f["mb34"] = g.volume[g.mb >= 3].sum() / tv
        f["mb234"] = g.volume[g.mb >= 2].sum() / tv
        for a in ("mb", "pb", "dbk"):
            for i in range(5):
                for j in range(4):
                    m = (g[a] == i) & (g.sb == j)
                    f[f"{a}{i}s{j}"] = g.volume[m].sum() / tv
        bs = g.groupby("sb").volume.sum().to_dict()
        for i in range(4):
            for j in range(4):
                if i < j:
                    f[f"rat{i}{j}"] = (bs.get(i, 0) + 1) / (bs.get(j, 0) + 1)
        f["tot_log"] = math.log10(tv + 1)
        f["ncon"] = float(len(set(zip(g.strike, g.expiry))))
        f["nsess"] = float(g.sessions_before.nunique())
        vf = V.featurise(g)
        if vf:
            f.update({f"v_{k}": x for k, x in vf.items()})
        f.update(smile(g))
        gg = g[g.sessions_before.between(4, 20)]
        dts = (gg[["sessions_before", "date"]].drop_duplicates()
               .sort_values("sessions_before", ascending=False).date.tolist())
        cc, pkv = R.rv_from([eq.get(sym, {}).get(d) for d in dts
                             if eq.get(sym, {}).get(d)])
        f["st_rv"] = cc
        f["st_rv_park"] = pkv
        f.update(filings(sym, anchor, fil))
        f.update(group=grp, sym=sym, anchor=anchor,
                 itm=str(g["items"].iloc[0]) if "items" in g else "",
                 y=1 if grp == "POS" else 0)
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("group", "sym", "anchor", "y", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    NE = A[~((A.y == 1) & A.earn)]
    both = set(NE[NE.y == 1].sym) & set(NE[NE.y == 0].sym)
    LC = NE[NE.sym.isin(both)]
    tr = LC[LC.anchor < "2026-01-01"]
    te = LC[LC.anchor >= "2026-01-01"].reset_index(drop=True)
    y = te.y.values
    n = len(te)
    print(f"  {len(cols)} features swept")
    print(f"  liquidity-controlled: train {len(tr)} ({int(tr.y.sum())} pos), "
          f"test {n} ({int(y.sum())} pos)\n")
    rng = np.random.default_rng(31337)
    out = []
    for c in cols:
        if tr[c].std() == 0:
            continue
        flip = M.auc(tr.y.values, tr[c].values) < 0.5
        s0 = te[c].values.astype(float) * (-1 if flip else 1)

        def lr(idx):
            s = s0[idx]; yy = y[idx]
            fk = s[yy == 0]
            if yy.sum() < 5 or len(fk) < 10:
                return float("nan")
            t = np.quantile(fk, 0.95)
            return ((s[yy == 1] >= t).mean()) / max((fk >= t).mean(), 1e-9)
        pt = lr(np.arange(n))
        if not np.isfinite(pt):
            continue
        bs = np.array([lr(rng.integers(0, n, n)) for _ in range(500)], float)
        bs = bs[np.isfinite(bs)]
        if len(bs) < 100:
            continue
        lo, hi = np.percentile(bs, [2.5, 97.5])
        out.append((lo, pt, hi, c, flip))
    out.sort(reverse=True)
    passed = [o for o in out if o[0] > 1.0]
    print(f"  SURVIVORS - 95% CI lower bound above 1.0, at a 5% FPR")
    print(f"  {'feature':<16}{'dir':>5}{'LR@5%':>8}{'95% CI':>16}"
          f"{'POS':>9}{'FAKE':>9}")
    print("  " + "-" * 66)
    for lo, pt, hi, c, flip in passed[:14]:
        print(f"  {c:<16}{('low' if flip else 'high'):>5}{pt:>8.2f}"
              f"{f'{lo:.2f}-{hi:.2f}':>16}"
              f"{te[te.y==1][c].median():>9.3f}{te[te.y==0][c].median():>9.3f}")
    print(f"\n  {len(passed)} of {len(out)} passed. Expected by chance at a 95%"
          f" interval: ~{0.025*len(out):.0f}")
    if len(passed) <= 0.025 * len(out):
        print(f"  -> that is at or below the chance rate. No reliable survivor.")
    else:
        print(f"  -> {len(passed)/(0.025*len(out)):.1f}x the chance rate.")


if __name__ == "__main__":
    main()
