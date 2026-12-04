"""SNARE, the untested half (2026-11-22). User: "test it, day after and hold to expiry".

Sell the near-ATM straddle at the T-1 close (strike nearest that day's spot, call AND put both
traded on T-1, real closes). Two exits:
  A. DAY AFTER   buy back the SAME contracts at the T+1 close (first POST session).
                 Expiry = earliest expiry AFTER T+1, so the legs are alive. Needs all legs traded on T+1.
  B. TO EXPIRY   expiry = earliest expiry ON OR AFTER the anchor; settle at intrinsic from the stock
                 close on the expiry date (last panel date <= expiry). No exit option prices needed.
Structures:
  NAKED   short straddle
  WINGS   + long call and long put at the strikes nearest spot*(1 +/- 1.5*implied move), traded on T-1
          (implied move = straddle credit / spot). Iron fly: max loss = wider wing distance - credit.
Units: P&L as % of spot (naked and wings) and, for WINGS, as % of max risk.
Weights: arms reweighted to the true earnings mix - UP10 11.3%, DOWN10 11.0%, QUIET 77.7%
(earnings-reaction-base-rates). Gross of costs; a cost line is shown separately.
Sanity: same contracts on both dates; worst case printed before any mean is believed.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import numpy as np, pandas as pd

H = _os.path.join(SPOOR_HOME, "")
cols = ["grp", "sym", "anchor", "side", "expiry", "strike", "date", "sessions_before", "half", "spot", "volume", "close"]
d = pd.read_csv(H + "panel_sched.csv", usecols=cols)
d = d[(d.volume > 0) & (d.close > 0)]
W = {"EARN_GAP_UP": 0.113, "EARN_GAP_DOWN": 0.110, "EARN_QUIET": 0.777}
ncase = d.groupby("grp")[["sym", "anchor"]].apply(lambda g: g.drop_duplicates().shape[0])

rows = []
for (sym, anc), g in d.groupby(["sym", "anchor"]):
    grp = g.grp.iloc[0]
    pre = g[g.sessions_before == 0]
    if pre.empty: continue
    t1 = pre.date.iloc[0]; s0 = pre.spot.iloc[0]
    post_dates = sorted(g[g.half == "POST"].date.unique())
    if not post_dates: continue
    tp1 = post_dates[0]
    spot_by = g.groupby("date").spot.first()
    for variant in ("A_dayafter", "B_expiry"):
        exps = sorted(pre.expiry.unique())
        exps = [e for e in exps if (e > tp1 if variant == "A_dayafter" else e >= anc)]
        done = False
        for e in exps[:2]:
            q = pre[pre.expiry == e]
            C = q[q.side == "C"].set_index("strike").close; P = q[q.side == "P"].set_index("strike").close
            both = sorted(set(C.index) & set(P.index))
            if not both: continue
            k = min(both, key=lambda x: abs(x - s0))
            if abs(k / s0 - 1) > 0.05: continue
            credit = C[k] + P[k]; im = credit / s0
            kc = [x for x in C.index if x > k]; kp = [x for x in P.index if x < k]
            wc = min(kc, key=lambda x: abs(x - s0 * (1 + 1.5 * im))) if kc else None
            wp = min(kp, key=lambda x: abs(x - s0 * (1 - 1.5 * im))) if kp else None
            o = dict(sym=sym, anchor=anc, grp=grp, variant=variant, expiry=e, k=k, s0=s0, credit=credit, im=im)
            if variant == "B_expiry":
                sd = spot_by[spot_by.index <= e]
                if sd.empty or sd.index[-1] < anc: continue
                s1 = sd.iloc[-1]
                o["naked"] = (credit - abs(s1 - k)) / s0
                if wc and wp:
                    debit = C[wc] + P[wp]
                    pay = -abs(s1 - k) + max(s1 - wc, 0) + max(wp - s1, 0)
                    o["wings"] = (credit - debit + pay) / s0
                    o["maxrisk"] = (max(wc - k, k - wp) - (credit - debit)) / s0
            else:
                x = g[(g.date == tp1) & (g.expiry == e)]
                Cx = x[x.side == "C"].set_index("strike").close; Px = x[x.side == "P"].set_index("strike").close
                if k not in Cx.index or k not in Px.index: o["missing_exit"] = True; rows.append(o); done = True; break
                o["naked"] = (credit - Cx[k] - Px[k]) / s0
                if wc and wp:
                    if wc in Cx.index and wp in Px.index:
                        debit = C[wc] + P[wp]
                        o["wings"] = (credit - debit - (Cx[k] + Px[k]) + (Cx[wc] + Px[wp])) / s0
                        o["maxrisk"] = (max(wc - k, k - wp) - (credit - debit)) / s0
                    else:
                        o["wing_exit_missing"] = True
            rows.append(o); done = True; break
r = pd.DataFrame(rows)
r.to_csv(H + "snare_hold_rows.csv", index=False)

print("cases in panel by arm:", ncase.to_dict())
for v, x in r.groupby("variant"):
    print(f"\n==================== {v} ====================")
    cov = x.groupby("grp").size() / ncase
    miss = x.assign(me=x["missing_exit"].fillna(False).astype(float)).groupby("grp").me.mean() if ("missing_exit" in x and v=="A_dayafter") else None
    print("  priced share by arm:", (100 * cov).round(0).to_dict(),
          "| exit missing (A only) by arm:", (100 * miss).round(0).to_dict() if miss is not None else "-")
    for struct in ("naked", "wings"):
        y = x[x[struct].notna()].copy()
        if y.empty: continue
        y["w"] = y.grp.map(W) / y.grp.map(y.groupby("grp").size())
        m = np.average(y[struct], weights=y.w); win = np.average(y[struct] > 0, weights=y.w)
        med = y[struct].median()
        line = (f"  {struct:6s} n={len(y):5d}  WEIGHTED mean {m:+.2%} of spot  win {win:.0%}  | unweighted median {med:+.2%}"
                f"  worst {y[struct].min():+.1%}  best {y[struct].max():+.1%}")
        if struct == "wings":
            rr = y.wings / y.maxrisk
            line += f"\n         as % of max risk: WEIGHTED mean {np.average(rr, weights=y.w):+.1%}  worst {rr.min():+.0%}"
        print(line)
        print("         by arm (mean % of spot):", y.groupby("grp")[struct].mean().mul(100).round(2).to_dict())
        print("         by year (weighted mean):", {yr: round(100 * np.average(z[struct], weights=z.w), 2)
                                                   for yr, z in y.groupby(y.anchor.str[:4])})
    y = x[x.naked.notna()]
    print(f"  median credit (implied move) {y.im.median():.1%} of spot; a cost of 5% of the credit per side "
          f"= {2 * 0.05 * y.im.median():.2%} of spot per trade")
