"""FROZEN_dormant_sum_v2.md - detector and the one pre-specified score.

python3.12 dormant_sum.py          -> fires only (outcome-blind)
python3.12 dormant_sum.py --score  -> the single frozen score
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, numpy as np, pandas as pd

H = _os.path.join(SPOOR_HOME, "")
K = ["sym", "expiry", "strike", "side"]

def fires(trades, oi):
    oi = oi[oi.open_interest.notna() & (oi.open_interest > 0)]
    oig = {k: g.sort_values("date")[["date", "open_interest"]].values for k, g in oi.groupby(K)}
    q = trades[(trades.side == "C") & (trades.legs == "SINGLE") & (trades.quote_src == "REAL")
               & (trades.aggr == "LONG") & (trades.premium >= 1000) & (trades.lots >= 2)
               & (trades.lots <= 49) & (trades.sessions_before.between(1, 5))
               & (trades.n_venues == 1) & (trades.otm_at_trade.between(-5, 10))]
    first = q.groupby(K + ["anchor"]).date.min().rename("d0").reset_index()
    def dormant(r):
        s = oig.get((r.sym, r.expiry, r.strike, r.side), np.empty((0, 2)))
        own = [v for d, v in s if d == r.d0]; prev = [v for d, v in s if d < r.d0][-5:]
        return bool(own) and len(prev) >= 3 and max(own + list(prev)) <= 40
    first["dorm"] = first.apply(dormant, axis=1)
    z = q.merge(first, on=K + ["anchor"]); z = z[z.dorm]
    case = z.groupby(["sym", "anchor"]).agg(total=("premium", "sum"), orders=("premium", "size"),
                                            contracts=("strike", "nunique"), days=("date", "nunique"))
    return case[(case.total > 5000) & (case.total <= 50000)]

t = pd.read_csv(H + "WS_trades.csv")
f = fires(t.drop(columns=["gap", "segment"]), pd.read_csv(H + "WS_oi.csv"))
print(f"FIRES {len(f)} of {t.groupby(['sym','anchor']).ngroups} cases, {f.reset_index().anchor.nunique()} anchor dates")
if "--score" not in sys.argv:
    sys.exit()

cases = t.groupby(["sym", "anchor"])[["gap", "segment"]].first()
cases["fire"] = cases.index.isin(f.index)
up = cases.segment.isin(["UP10", "UP_SOME"]).values
fire = cases.fire.values
obs = up[fire].mean()
rng = np.random.default_rng(20261121)
perm = np.array([rng.permutation(up)[fire].mean() for _ in range(100_000)])
p = (perm >= obs - 1e-12).mean()
print(f"\nDESCRIPTION (in-sample for v2): fires that went UP (UP10+UP_SOME) {up[fire].sum()}/{fire.sum()} = {obs:.0%}"
      f"   base {up.mean():.0%}   one-sided permutation p = {p:.3f}")
print("\nDESCRIPTION ONLY:")
fc = cases[cases.fire]
print("  bands of fires:", fc.segment.value_counts().to_dict(), "  base:", cases.segment.value_counts().to_dict())
print(f"  mean gap fires {fc.gap.mean():+.2f}%  non-fires {cases[~cases.fire].gap.mean():+.2f}%")
d = fc.reset_index().groupby("anchor").agg(n=("sym", "size"), up=("segment", lambda s: s.isin(["UP10", "UP_SOME"]).sum()))
print("  by anchor date (fires, of which up):"); print(d.to_string())
print("\n  each fire:"); print(f.join(cases[["gap", "segment"]]).sort_values("total", ascending=False).to_string())
