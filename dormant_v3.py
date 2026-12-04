"""FROZEN_dormant_v3.md - detector (outcome-blind) and the forward score.

python3.12 dormant_v3.py                                   -> fires on the 60-case working set
python3.12 dormant_v3.py --trades T.csv --oi O.csv         -> fires on another set (same schema as WS_*)
python3.12 dormant_v3.py --trades T.csv --oi O.csv --score -> the frozen forward score (needs gap/segment)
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
LO, HI, HI_WIDE = 0.20, 0.70, 0.75
PASS_FIRES = 37

def bs_call(S, X, T, v):
    if v <= 0 or T <= 0: return max(S - X, 0.0)
    d1 = (math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T))
    return S * norm.cdf(d1) - X * math.exp(-R * T) * norm.cdf(d1 - v * math.sqrt(T))
def call_delta(S, X, T, v):
    return norm.cdf((math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T)))
def implied_vol(P, S, X, T):
    if not (max(S - X * math.exp(-R * T), 0.0) < P < S): return None
    try: return brentq(lambda v: bs_call(S, X, T, v) - P, 1e-4, 10.0)
    except ValueError: return None

def spacing_table(oi):
    sp = {}
    for (s, e), g in oi[oi.side == "C"].groupby(["sym", "expiry"]):
        k = np.sort(g.strike.unique()); d = np.round(np.diff(k), 4); d = d[d > 0]
        if len(d): sp[(s, e)] = pd.Series(d).mode().min()
    return sp

def order_delta(r, sp):
    T = (pd.Timestamp(r.expiry) - pd.Timestamp(r.date)).days / 365
    if T <= 0 or not (r.spot_at_trade > 0): return None, None
    v = implied_vol(r.price, r.spot_at_trade, r.strike, T)
    if v is None: return None, None
    dl = call_delta(r.spot_at_trade, r.strike, T, v); hi = HI
    step = sp.get((r.sym, r.expiry))
    if step:
        base = round(r.spot_at_trade / step) * step
        grid = [base + i * step for i in range(-40, 41) if base + i * step > 0]
        if not any(LO <= call_delta(r.spot_at_trade, k, T, v) <= HI for k in grid): hi = HI_WIDE
    return dl, hi

def fires(trades, oi):
    t = trades.copy(); t["sec"] = pd.to_datetime(t.ts)
    # a-e
    q = t[(t.side == "C") & (t.legs == "SINGLE") & (t.quote_src == "REAL") & (t.aggr == "LONG")
          & (t.premium >= 1000) & (t.lots >= 2) & (t.sessions_before.between(1, 5))].copy()
    sp = spacing_table(oi)
    dh = [order_delta(r, sp) for r in q.itertuples()]
    q["delta"] = [d for d, _ in dh]; q["hi"] = [h for _, h in dh]
    q = q[[(d is not None) and (LO <= d <= h) for d, h in dh]]
    # g. closed later: a later sale AT THE BID, same contract, same lots, before the anchor
    s = t[(t.side == "C") & (t.aggr == "SHORT")][["sym", "anchor", "expiry", "strike", "lots", "sec", "date"]]
    m = q.reset_index().merge(s, on=["sym", "anchor", "expiry", "strike", "lots"], suffixes=("", "_s"))
    closed = set(m[(m.sec_s > m.sec) & (m.date_s < m.anchor)]["index"])
    # h. offsetting leg: same second, another contract of the same stock, put BOUGHT or call SOLD
    o = t[["sym", "anchor", "sec", "expiry", "strike", "side", "aggr"]]
    m = q.reset_index().merge(o, on=["sym", "anchor", "sec"], suffixes=("", "_o"))
    m = m[~((m.expiry == m.expiry_o) & (m.strike == m.strike_o) & (m.side == m.side_o))]
    offset = set(m[((m.side_o == "P") & (m.aggr_o == "LONG")) | ((m.side_o == "C") & (m.aggr_o == "SHORT"))]["index"])
    q = q[~q.index.isin(closed | offset)]
    # f. dormant at the first qualifying order
    oi2 = oi[oi.open_interest.notna() & (oi.open_interest > 0)]
    oig = {k: g.sort_values("date")[["date", "open_interest"]].values for k, g in oi2.groupby(K)}
    first = q.groupby(K + ["anchor"]).date.min().rename("d0").reset_index()
    def dorm(r):
        s_ = oig.get((r.sym, r.expiry, r.strike, r.side), np.empty((0, 2)))
        own = [v for d, v in s_ if d == r.d0]; prev = [v for d, v in s_ if d < r.d0][-5:]
        return bool(own) and len(prev) >= 3 and max(own + list(prev)) <= 40
    first["dorm"] = first.apply(dorm, axis=1) if len(first) else []
    z = q.merge(first, on=K + ["anchor"]); z = z[z.dorm]
    c = z.groupby(["sym", "anchor"]).agg(total=("premium", "sum"), orders=("premium", "size"),
                                         contracts=("strike", "nunique"), days=("date", "nunique"))
    return c[c.total > 5000], dict(qualifying=len(q) + len(closed | offset), closed=len(closed),
                                   offset=len(offset), dormant_orders=len(z))

def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

T = pd.read_csv(arg("--trades", H + "WS_trades.csv"))
O = pd.read_csv(arg("--oi", H + "WS_oi.csv"))
blind = T.drop(columns=[c for c in ("gap", "segment") if c in T.columns])   # OUTCOME-BLIND
f, info = fires(blind, O)
ncases = T.groupby(["sym", "anchor"]).ngroups
print(f"cases {ncases} | {info}")
print(f"FIRES {len(f)} ({len(f)/ncases:.0%}) on {f.reset_index().anchor.nunique() if len(f) else 0} dates")
print(f.sort_values("total", ascending=False).to_string() if len(f) else "")

if "--score" in sys.argv:
    cases = T.groupby(["sym", "anchor"])[["gap", "segment"]].first()
    cases["fire"] = cases.index.isin(f.index)
    up = cases.segment.isin(["UP10", "UP_SOME"]).values; fire = cases.fire.values
    n = fire.sum()
    if n < PASS_FIRES:
        print(f"\n{n} fires - the frozen score waits for {PASS_FIRES}. Nothing to read yet."); sys.exit()
    # the score uses the FIRST 37 fires in anchor-date order (ties: symbol)
    order = cases[cases.fire].reset_index().sort_values(["anchor", "sym"]).head(PASS_FIRES)
    keep = cases.index.isin(list(zip(order.sym, order.anchor)))
    last = order.anchor.max()
    pool = cases.index.get_level_values("anchor") <= last
    up_p, fire_p = up[pool], keep[pool]
    obs = up_p[fire_p].mean(); base = up_p.mean()
    rng = np.random.default_rng(20261122)
    perm = np.array([rng.permutation(up_p)[fire_p].mean() for _ in range(100_000)])
    p = (perm >= obs - 1e-12).mean()
    print(f"\nFROZEN SCORE: first {PASS_FIRES} fires, {up_p[fire_p].sum()} went UP = {obs:.1%}; "
          f"base (all cases to {last}) {base:.1%}; one-sided permutation p = {p:.4f}")
    print("  PASS" if p < 0.05 else "  FAIL - stop the direction work on earnings")
