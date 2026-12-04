"""FROZEN_dormant_delta_veto.md - primary delta rule + loose BEARISH VETO.

A delta-rule fire is CANCELLED when bearish dollars > the fire's qualifying call dollars,
same case, sessions 1-5. Bearish dollars =
  (a) one-leg PUTS bought at the ask, |delta| 0.25-0.65, no same-second same-lots companion,
      premium >= $1,000, lots >= 2, ANY strike (dormant or busy), no lot cap
  (b) one-leg CALLS sold at the bid on the SAME contracts the fire's buying came from,
      premium >= $1,000, lots >= 2
python3.12 dormant_delta_veto.py           -> blind (no outcomes)
python3.12 dormant_delta_veto.py --score   -> description on the 60 (in-sample)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, math
sys_argv = sys.argv[:]; sys.argv = ["x"]
src = open(_os.path.join(SPOOR_HOME, "dormant_delta.py")).read().split('if "--compare"')[0]
ns = {}; exec(src, ns); sys.argv = sys_argv
import numpy as np, pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm
t, q, dormant_first, fires_from, R = ns["t"], ns["q"], ns["dormant_first"], ns["fires_from"], ns["R"]

zd = dormant_first(q[q.in_delta]); fd = fires_from(zd)
def put_delta(r):
    T = (pd.Timestamp(r.expiry) - pd.Timestamp(r.date)).days / 365
    S, X, P = r.spot_at_trade, r.strike, r.price
    if T <= 0 or not S > 0: return None
    def px(v):
        d1 = (math.log(S/X) + (R + v*v/2)*T) / (v*math.sqrt(T))
        return X*math.exp(-R*T)*norm.cdf(-(d1 - v*math.sqrt(T))) - S*norm.cdf(-d1)
    if not (max(X*math.exp(-R*T) - S, 0) < P < X): return None
    try: v = brentq(lambda v: px(v) - P, 1e-4, 10.0)
    except ValueError: return None
    d1 = (math.log(S/X) + (R + v*v/2)*T) / (v*math.sqrt(T))
    return abs(norm.cdf(d1) - 1)
w = t[t.sessions_before.between(1, 5) & t.set_index(["sym","anchor"]).index.isin(fd.index)]
p = w[(w.side=="P") & (w.legs=="SINGLE") & (w.quote_src=="REAL") & (w.aggr=="LONG") & (w.premium>=1000) & (w.lots>=2)].copy()
allo = t[["sym","anchor","ts","expiry","strike","side","lots"]]
m = p.reset_index().merge(allo, on=["sym","anchor","ts","lots"], suffixes=("","_o"))
m = m[~((m.expiry==m.expiry_o)&(m.strike==m.strike_o)&(m.side==m.side_o))]
p = p[~p.index.isin(m["index"])]
p["pdelta"] = [put_delta(r) for r in p.itertuples()]
p = p[p.pdelta.between(0.25, 0.65)]
fired_contracts = set(map(tuple, zd[["sym","anchor","expiry","strike"]].values))
c = w[(w.side=="C") & (w.legs=="SINGLE") & (w.quote_src=="REAL") & (w.aggr=="SHORT") & (w.premium>=1000) & (w.lots>=2)]
c = c[[ (r.sym, r.anchor, r.expiry, r.strike) in fired_contracts for r in c.itertuples()]]
out = fd.copy()
out["bear_puts"] = p.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
out["bear_callsold"] = c.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
out["bearish"] = out.bear_puts + out.bear_callsold
out["VETO"] = out.bearish > out.total
print(out.sort_values("total", ascending=False).round(0).to_string())
print(f"\nfires {len(out)}  vetoed {out.VETO.sum()}  kept {(~out.VETO).sum()}")
if "--score" in sys.argv:
    seg = t.groupby(["sym","anchor"]).segment.first() if "segment" in t else pd.read_csv(_os.path.join(SPOOR_HOME, "WS_trades.csv")).groupby(["sym","anchor"]).segment.first()
    out["segment"] = seg.reindex(out.index)
    print("\nDESCRIPTION (in-sample):"); print(out[["total","bearish","VETO","segment"]].to_string())
    k = out[~out.VETO]
    print(f"kept: {len(k)} fires, up {k.segment.isin(['UP10','UP_SOME']).sum()}, down {k.segment.isin(['DN_SOME','DOWN10']).sum()}")

# ---- SYMMETRIC version: same filters both wings, all strikes ----
cc = w[(w.side=="C") & (w.legs=="SINGLE") & (w.quote_src=="REAL") & (w.aggr=="LONG") & (w.premium>=1000) & (w.lots>=2)].copy()
cc = cc[cc.index.isin(q.index[q.in_delta]) | False]          # call delta 0.25-0.65 from the frozen calc
m2 = cc.reset_index().merge(allo, on=["sym","anchor","ts","lots"], suffixes=("","_o"))
m2 = m2[~((m2.expiry==m2.expiry_o)&(m2.strike==m2.strike_o)&(m2.side==m2.side_o))]
cc = cc[~cc.index.isin(m2["index"])]
out["calls_all"] = cc.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
out["puts_all"] = out.bear_puts
out["VETO_SYM"] = out.puts_all > out.calls_all
print("\nSYMMETRIC: near-money one-leg buys at the ask, ALL strikes, calls vs puts")
print(out[["total","calls_all","puts_all","VETO_SYM"]].round(0).to_string())
print(f"vetoed {out.VETO_SYM.sum()} of {len(out)}")

# ---- FULLY SYMMETRIC: identical filters both wings (no lot cap on either) ----
sp = ns["spacing_table"](pd.read_csv(_os.path.join(SPOOR_HOME, "WS_oi.csv")))
c3 = w[(w.side=="C") & (w.legs=="SINGLE") & (w.quote_src=="REAL") & (w.aggr=="LONG") & (w.premium>=1000) & (w.lots>=2)].copy()
c3["cdelta"] = [ns["order_delta"](r, sp)[0] for r in c3.itertuples()]
c3 = c3[c3.cdelta.between(0.25, 0.65)]
m3 = c3.reset_index().merge(allo, on=["sym","anchor","ts","lots"], suffixes=("","_o"))
m3 = m3[~((m3.expiry==m3.expiry_o)&(m3.strike==m3.strike_o)&(m3.side==m3.side_o))]
c3 = c3[~c3.index.isin(m3["index"])]
out["calls_sym"] = c3.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
out["VETO_FULL"] = out.puts_all > out.calls_sym
print("\nFULLY SYMMETRIC (no lot cap either wing):")
print(out[["total","calls_sym","puts_all","VETO_FULL"]].round(0).to_string())
print(f"vetoed {out.VETO_FULL.sum()} of {len(out)}")

# ---- BASE RATE across ALL 60 cases (outcome-blind) ----
W = t[t.sessions_before.between(1, 5) & (t.legs=="SINGLE") & (t.quote_src=="REAL") & (t.aggr=="LONG") & (t.premium>=1000) & (t.lots>=2)].copy()
mm = W.reset_index().merge(allo, on=["sym","anchor","ts","lots"], suffixes=("","_o"))
mm = mm[~((mm.expiry==mm.expiry_o)&(mm.strike==mm.strike_o)&(mm.side==mm.side_o))]
W = W[~W.index.isin(mm["index"])]
W["d"] = [ (ns["order_delta"](r, sp)[0] if r.side=="C" else put_delta(r)) for r in W.itertuples()]
W = W[W.d.between(0.25, 0.65)]
g = W.pivot_table(index=["sym","anchor"], columns="side", values="premium", aggfunc="sum").fillna(0)
g = g.reindex(t.groupby(["sym","anchor"]).size().index).fillna(0)
print(f"\nALL 60 cases: puts > calls (near-money buys at ask) in {(g.P > g.C).sum()} of {len(g)} = {(g.P > g.C).mean():.0%}")
print(f"  among the 7 fires: {out.VETO_FULL.sum()} of 7 = {out.VETO_FULL.mean():.0%}")

# ---- USER BAND 2026-11-21: |delta| 0.20-0.45 on the comparison, both wings ----
WB = W.copy()   # W has deltas for all near-money one-leg at-ask buys; recompute without the 0.25-0.65 cut
WB = t[t.sessions_before.between(1, 5) & (t.legs=="SINGLE") & (t.quote_src=="REAL") & (t.aggr=="LONG") & (t.premium>=1000) & (t.lots>=2)].copy()
WB = WB[~WB.index.isin(mm["index"])]
WB["d"] = [ (ns["order_delta"](r, sp)[0] if r.side=="C" else put_delta(r)) for r in WB.itertuples()]
WB = WB[WB.d.between(0.20, 0.45)]
gb = WB.pivot_table(index=["sym","anchor"], columns="side", values="premium", aggfunc="sum").fillna(0)
gb = gb.reindex(t.groupby(["sym","anchor"]).size().index).fillna(0)
gb["VETO"] = gb.P > gb.C
f7 = gb.loc[out.index]
print("\nBAND |delta| 0.20-0.45, both wings:")
print(f7.round(0).to_string())
print(f"fires vetoed {f7.VETO.sum()} of 7  |  ALL 60 cases puts > calls: {gb.VETO.sum()} = {gb.VETO.mean():.0%}")
