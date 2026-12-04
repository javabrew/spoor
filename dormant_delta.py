"""FROZEN_dormant_delta.md - delta-bounded summed call rule (PRIMARY forward rule).

python3.12 dormant_delta.py            -> fires (outcome-blind)
python3.12 dormant_delta.py --compare  -> delta band vs percent band (-5..+10), outcome-blind
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, math, numpy as np, pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

H = _os.path.join(SPOOR_HOME, "")
K = ["sym", "expiry", "strike", "side"]
R = 0.04
LO, HI, HI_WIDE = 0.25, 0.65, 0.70

def bs_call(S, X, T, v):
    if v <= 0 or T <= 0: return max(S - X, 0.0)
    d1 = (math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T))
    return S * norm.cdf(d1) - X * math.exp(-R * T) * norm.cdf(d1 - v * math.sqrt(T))
def call_delta(S, X, T, v):
    d1 = (math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T))
    return norm.cdf(d1)
def implied_vol(P, S, X, T):
    lo_px = max(S - X * math.exp(-R * T), 0.0)
    if not (lo_px < P < S): return None
    try: return brentq(lambda v: bs_call(S, X, T, v) - P, 1e-4, 10.0)
    except ValueError: return None

def spacing_table(oi):
    sp = {}
    for (s, e), g in oi[oi.side == "C"].groupby(["sym", "expiry"]):
        k = np.sort(g.strike.unique())
        d = np.round(np.diff(k), 4); d = d[d > 0]
        if len(d): sp[(s, e)] = pd.Series(d).mode().min()
    return sp

def order_delta(r, sp):
    """(delta, upper edge to apply) or (None, None) when the order abstains."""
    T = (pd.Timestamp(r.expiry) - pd.Timestamp(r.date)).days / 365
    if T <= 0 or not (r.spot_at_trade > 0): return None, None
    v = implied_vol(r.price, r.spot_at_trade, r.strike, T)
    if v is None: return None, None
    dl = call_delta(r.spot_at_trade, r.strike, T, v)
    step = sp.get((r.sym, r.expiry))
    hi = HI
    if step:
        base = round(r.spot_at_trade / step) * step
        grid = [base + i * step for i in range(-40, 41) if base + i * step > 0]
        if not any(LO <= call_delta(r.spot_at_trade, k, T, v) <= HI for k in grid):
            hi = HI_WIDE
    return dl, hi

def qualifying(trades, oi):
    oi2 = oi[oi.open_interest.notna() & (oi.open_interest > 0)]
    oig = {k: g.sort_values("date")[["date", "open_interest"]].values for k, g in oi2.groupby(K)}
    q = trades[(trades.side == "C") & (trades.legs == "SINGLE") & (trades.quote_src == "REAL")
               & (trades.aggr == "LONG") & (trades.premium >= 1000) & (trades.lots >= 2)
               & (trades.lots <= 49) & (trades.sessions_before.between(1, 5))].copy()
    sp = spacing_table(oi)
    dh = [order_delta(r, sp) for r in q.itertuples()]
    q["delta"] = [d for d, _ in dh]; q["hi"] = [h for _, h in dh]
    q["in_delta"] = [(d is not None) and (LO <= d <= h) for d, h in dh]
    q["in_pct"] = q.otm_at_trade.between(-5, 10)
    def dormant_first(z):
        first = z.groupby(K + ["anchor"]).date.min().rename("d0").reset_index()
        def dorm(r):
            s = oig.get((r.sym, r.expiry, r.strike, r.side), np.empty((0, 2)))
            own = [v for d, v in s if d == r.d0]; prev = [v for d, v in s if d < r.d0][-5:]
            return bool(own) and len(prev) >= 3 and max(own + list(prev)) <= 40
        first["dorm"] = first.apply(dorm, axis=1) if len(first) else []
        m = z.merge(first, on=K + ["anchor"]); return m[m.dorm]
    return q, dormant_first

def fires_from(z):
    c = z.groupby(["sym", "anchor"]).agg(total=("premium", "sum"), orders=("premium", "size"))
    return c[c.total > 5000]

t = pd.read_csv(H + "WS_trades.csv").drop(columns=["gap", "segment"])     # OUTCOME-BLIND
oi = pd.read_csv(H + "WS_oi.csv")
q, dormant_first = qualifying(t, oi)
zd = dormant_first(q[q.in_delta])          # the frozen rule: geometry applied BEFORE dormancy's "first order"
fd = fires_from(zd)
print(f"orders a-d: {len(q)}   delta abstains (IV not solvable): {q.delta.isna().sum()}   widened to 0.70: {(q.hi == HI_WIDE).sum()}")
print(f"DELTA RULE: orders in band {q.in_delta.sum()}, on dormant contracts {len(zd)}, FIRES {len(fd)} on {fd.reset_index().anchor.nunique()} dates")

if "--compare" in sys.argv:
    zp = dormant_first(q[q.in_pct]); fp = fires_from(zp)
    print(f"PCT  RULE: orders in band {q.in_pct.sum()}, on dormant contracts {len(zp)}, FIRES {len(fp)} on {fp.reset_index().anchor.nunique()} dates")
    print("\norders a-d, delta band vs percent band (-5..+10):")
    print(pd.crosstab(q.in_delta.map({True: "delta IN", False: "delta OUT"}), q.in_pct.map({True: "pct IN", False: "pct OUT"})))
    dis = q[q.in_delta != q.in_pct]
    print("\ndisagreements: where they sit (otm %, delta, implied vol from the trade):")
    dis = dis.assign(iv=[implied_vol(r.price, r.spot_at_trade, r.strike, (pd.Timestamp(r.expiry) - pd.Timestamp(r.date)).days / 365) for r in dis.itertuples()])
    for lab, g in dis.groupby("in_delta"):
        print(f"  {'delta IN / pct OUT' if lab else 'delta OUT / pct IN'}: {len(g)} orders | otm% median {g.otm_at_trade.median():+.1f} "
              f"[{g.otm_at_trade.min():+.1f}, {g.otm_at_trade.max():+.1f}] | delta median {g.delta.median():.2f} | IV median {g.iv.median():.0%}")
    both = sorted(set(fd.index) | set(fp.index))
    print("\nfires (no outcomes):")
    for k in both:
        print(f"  {k[0]:5s} {k[1]}  delta {'FIRE' if k in fd.index else '-':4s}  pct {'FIRE' if k in fp.index else '-'}")
