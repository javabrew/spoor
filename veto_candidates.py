"""Two candidate vetoes for the primary delta rule (outcome-blind count), 2026-11-21.
V1 CALL WRITING: one-leg calls SOLD at the bid (aggr SHORT), $1K+, 2+ lots, sessions 1-5, on the
   fire's own dormant contracts OR the adjacent listed strike each side (same expiry).
   Veto if written $ > the fire's qualifying call $.
V2 BEAR PUT SPREADS: two put legs, same second, same expiry, same lots, different strikes;
   bearish when the HIGHER strike was bought (aggr LONG) or the LOWER strike sold (aggr SHORT);
   higher strike |delta| 0.25-0.65; dte 1-35; sessions 1-5. $ = net debit x lots x 100.
   Veto if bearish spread $ > the fire's qualifying call $.
"""
import sys, math
sys.argv = ["x"]
ns = {}; exec(open("dormant_delta_veto.py").read().split("out = fd.copy()")[0], ns)
import numpy as np, pandas as pd
t, zd, fd, put_delta = ns["t"], ns["zd"], ns["fd"], ns["put_delta"]
sp = ns["ns"]["spacing_table"](pd.read_csv("WS_oi.csv"))
w = t[t.sessions_before.between(1, 5)]
out = fd[["total"]].copy()
# ---- V1
targets = {}
for r in zd.itertuples():
    step = sp.get((r.sym, r.expiry), 0)
    for k in {r.strike, r.strike - step, r.strike + step}:
        targets.setdefault((r.sym, r.anchor), set()).add((r.expiry, round(k, 4)))
c = w[(w.side=="C") & (w.legs=="SINGLE") & (w.quote_src=="REAL") & (w.aggr=="SHORT") & (w.premium>=1000) & (w.lots>=2)]
c = c[[ (r.sym, r.anchor) in targets and (r.expiry, round(r.strike, 4)) in targets[(r.sym, r.anchor)] for r in c.itertuples()]]
out["calls_written"] = c.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
out["V1_VETO"] = out.calls_written > out.total
# ---- V2 (computed on ALL 60 cases for a base rate)
p = w[(w.side=="P") & (w.dte.between(1, 35))]
legs = p.merge(p, on=["sym","anchor","ts","expiry","lots"], suffixes=("_h","_l"))
legs = legs[legs.strike_h > legs.strike_l]
bear = legs[(legs.aggr_h=="LONG") | (legs.aggr_l=="SHORT")].copy()
bear["pd_h"] = [put_delta(type("R", (), {"expiry": r.expiry, "date": r.date_h, "spot_at_trade": r.spot_at_trade_h,
                 "strike": r.strike_h, "price": r.price_h})()) for r in bear.itertuples()]
bear = bear[bear.pd_h.between(0.25, 0.65)]
bear["debit"] = (bear.price_h - bear.price_l).clip(lower=0) * bear.lots * 100
cases = t.groupby(["sym","anchor"]).size().index
bs = bear.groupby(["sym","anchor"]).debit.sum().reindex(cases).fillna(0)
out["bear_spreads"] = bs.reindex(out.index).fillna(0)
out["V2_VETO"] = out.bear_spreads > out.total
print(out.round(0).to_string())
print(f"\nV1 call writing vetoes {out.V1_VETO.sum()} of {len(out)}")
print(f"V2 bear put spreads vetoes {out.V2_VETO.sum()} of {len(out)}")
print(f"   bear put spreads present (any $) in {(bs > 0).sum()} of {len(bs)} cases; among fires {(out.bear_spreads > 0).sum()} of {len(out)}")
print(f"   spread legs found: {len(legs)} pairs, bearish {len((legs.aggr_h=='LONG') | (legs.aggr_l=='SHORT'))}, bearish+near-money {len(bear)}")
own = set(map(tuple, zd[["sym","anchor","expiry","strike"]].values))
c_own = c[[ (r.sym, r.anchor, r.expiry, r.strike) in own for r in c.itertuples()]]
out["written_same_contract"] = c_own.groupby(["sym","anchor"]).premium.sum().reindex(out.index).fillna(0)
print("\nV1 on the SAME contracts only (no adjacent strikes):")
print(out[["total","written_same_contract"]].round(0).to_string())
print(f"vetoes {(out.written_same_contract > out.total).sum()} of {len(out)}")
