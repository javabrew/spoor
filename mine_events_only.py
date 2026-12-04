"""Events only. No non-events, no likelihood ratio. Which deals PAY?

The user: "I don't need non-events at all. I want a test across all data with
events."

Right, and it fixes the defect that has contaminated the whole day. The fake
pool was sampled from names with deep price history, so it is systematically
more liquid than the deal targets - which produced LR<1 in 16 of 16 dollar-size
cells, an anti-predictive gate, and several 'findings' that were sampling
artifacts. Removing it removes all of that.

With events only there is no sensitivity or false-positive rate. The outcome
becomes the PAYOFF, which is the economically relevant quantity anyway, because
we already measured that firing does not select for payoff - fired deals
returned 1.51x against 2.54x for missed ones.

  QUESTION  among deals, does anything observable BEFORE the announcement
            predict how much the trade returns?
  SAMPLE    382 events with post-anchor prices, from panel_mine_post.csv.
            The earlier version of this had 84.
  OUTCOME   equal-dollar return of the cheap band bought at session 1 and sold
            at the first print at or after the anchor; contracts that never
            print again are marked to ZERO, not dropped.
  FEATURES  mechanically generated from quantile buckets, as in
            mine_objective.py. Nothing hand-picked.
  TEST      rank events by each feature on TRAIN (anchors before 2026), then
            on the 2026 events check whether the top quintile actually paid
            more. A feature that ranks deals usefully will survive; one fitted
            to train noise will not.

Usage:  python3.12 study/spoor/mine_events_only.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import mine_oos as M

H = pathlib.Path(__file__).parent
PANEL = H / "panel_mine_post.csv"
NQ = 5
# PRICE CAP AS A FRACTION OF SPOT, not an absolute dollar amount.
# The absolute $2.00 cap made every event a DIFFERENT trade: on a $15 stock a
# $2 call is near the money, on a $150 stock it is far out of it. That
# correlated 0.85 with share price and manufactured about a third of the
# cross-event payoff variation. Measured 2026-10-25.
PX_FRAC, MNY_LO, MNY_HI, DTE_MIN = 0.015, 1.00, 1.60, 21


def qedges(v, nq):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    q = np.quantile(v, np.linspace(0, 1, nq + 1))
    out = [-np.inf]
    for x in q[1:-1]:
        if x > out[-1]:
            out.append(x)
    return out + [np.inf]


def main():
    df = pd.read_csv(PANEL, low_memory=False)
    for c in ("volume", "open_interest", "close", "spot", "moneyness",
              "strike", "dte", "sessions_before"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df.group == "POS"]
    it = df.groupby(["sym", "anchor"])["items"].first()
    pre = df[(df.volume > 0) & (df.dte >= 7) & (df.sessions_before.between(1, 20))]
    tr_rows = pre[pre.anchor < "2026-01-01"]
    EM = qedges(tr_rows.moneyness, NQ)
    EP = qedges(tr_rows.close, NQ)
    ED = qedges(tr_rows.dte, NQ)
    ES = [-np.inf, 3.5, 6.5, 10.5, np.inf]
    pre = pre.assign(mb=np.digitize(pre.moneyness, EM[1:-1]),
                     pb=np.digitize(pre.close, EP[1:-1]),
                     db=np.digitize(pre.dte, ED[1:-1]),
                     sb=np.digitize(pre.sessions_before, ES[1:-1]))
    # realised payoff per event
    pay = {}
    for (sym, anchor), g in df.groupby(["sym", "anchor"]):
        rr = []
        for con, ser in g.groupby("contract"):
            s1 = ser[ser.sessions_before == 1]
            if s1.empty:
                continue
            px = float(s1.close.iloc[0]); v = float(s1.volume.iloc[0])
            m = float(s1.moneyness.iloc[0]); d = int(s1.dte.iloc[0])
            sp_ = float(s1.spot.iloc[0])
            if v <= 0 or sp_ <= 0 or not (0 < px <= PX_FRAC * sp_):
                continue
            if not (MNY_LO <= m < MNY_HI):
                continue
            if d < DTE_MIN:
                continue
            post = ser[ser.sessions_before <= 0].sort_values(
                "sessions_before", ascending=False)
            ex = 0.0
            for _, row in post.iterrows():
                if float(row.close) > 0:
                    ex = float(row.close)
                    break
            rr.append(ex / px)
        if rr:
            pay[(sym, anchor)] = float(np.mean(rr))
    print(f"  {len(pay)} events with a measurable payoff "
          f"(was 84 before this collection)\n")
    recs = []
    for (sym, anchor), g in pre.groupby(["sym", "anchor"]):
        if (sym, anchor) not in pay:
            continue
        tv = g.volume.sum()
        if tv < 20:
            continue
        oi = max(g.open_interest.fillna(0).sum(), 1.0)
        f = {}
        for a in ("mb", "pb", "db", "sb"):
            for i in range(NQ):
                m = g[a] == i
                f[f"{a}{i}"] = g.volume[m].sum() / tv
                f[f"{a}{i}_oi"] = g.open_interest[m].fillna(0).sum() / oi
        for a, b in (("mb", "sb"), ("pb", "sb"), ("db", "sb")):
            for i in range(NQ):
                for j in range(NQ):
                    m = (g[a] == i) & (g[b] == j)
                    f[f"{a}{i}{b}{j}"] = g.volume[m].sum() / tv
        bs = g.groupby("sb").volume.sum().to_dict()
        for i in range(4):
            for j in range(4):
                if i < j:
                    f[f"ratio_{i}_{j}"] = (bs.get(i, 0) + 1) / (bs.get(j, 0) + 1)
        f["spot_log"] = math.log10(max(g.spot.median(), 1e-9) + 1)
        f["tot_log"] = math.log10(tv + 1)
        f["ncon"] = float(len(set(zip(g.strike, g.expiry))))
        f["nsess"] = float(g.sessions_before.nunique())
        f["oi_log"] = math.log10(max(g.open_interest.max(), 0) + 1)
        f.update(sym=sym, anchor=anchor, payoff=pay[(sym, anchor)],
                 itm=str(it.get((sym, anchor), "")))
        recs.append(f)
    A = pd.DataFrame(recs)
    cols = [c for c in A.columns if c not in ("sym", "anchor", "payoff", "itm")]
    A[cols] = A[cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    A["earn"] = A["itm"].fillna("").astype(str).str.contains("2.02")
    NE = A[~A.earn]
    print(f"  {len(A)} events, {len(NE)} non-earnings")
    print(f"  payoff: mean {A.payoff.mean():.2f}x  median {A.payoff.median():.2f}x"
          f"   >2x {(A.payoff>2).mean():.0%}   >5x {(A.payoff>5).mean():.0%}")
    print(f"  non-earnings only: mean {NE.payoff.mean():.2f}x  "
          f"median {NE.payoff.median():.2f}x\n")
    for lbl, D in (("ALL EVENTS", A), ("NON-EARNINGS EVENTS", NE)):
        tr = D[D.anchor < "2026-01-01"]
        te = D[D.anchor >= "2026-01-01"]
        if len(tr) < 40 or len(te) < 25:
            print(f"  {lbl}: too small ({len(tr)}/{len(te)})")
            continue
        def spear(a, b):
            ra = pd.Series(a).rank().values
            rb = pd.Series(b).rank().values
            if np.std(ra) == 0 or np.std(rb) == 0:
                return 0.0
            return float(np.corrcoef(ra, rb)[0, 1])
        rank = sorted(((abs(spear(tr[c], tr.payoff)), spear(tr[c], tr.payoff), c)
                       for c in cols), reverse=True)
        print(f"  {lbl}   train {len(tr)} events, test {len(te)}")
        print(f"  {'feature':<16}{'train rho':>11}{'test rho':>10}"
              f"{'top-20% payoff':>16}{'rest':>8}{'ratio':>8}")
        print("  " + "-" * 72)
        base = te.payoff.mean()
        for _, rho, c in rank[:10]:
            s = te[c].values * (1 if rho > 0 else -1)
            k = max(int(0.2 * len(te)), 5)
            idx = np.argsort(-s)[:k]
            top = te.payoff.values[idx].mean()
            rest = np.delete(te.payoff.values, idx).mean()
            print(f"  {c:<16}{rho:>+11.3f}{spear(te[c], te.payoff):>+10.3f}"
                  f"{top:>15.2f}x{rest:>7.2f}x{top/max(rest,1e-9):>8.2f}")
        print(f"  {'(all test events)':<16}{'':>11}{'':>10}{base:>15.2f}x\n")


if __name__ == "__main__":
    main()
