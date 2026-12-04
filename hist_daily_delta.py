"""SPEC_hist_daily_delta.md - the one frozen historical run.

python3.12 hist_daily_delta.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import math, numpy as np, pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

H = _os.path.join(SPOOR_HOME, "")
R = 0.04
LO, HI, HI_WIDE = 0.20, 0.70, 0.75

def bs_call(S, X, T, v):
    d1 = (math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T))
    return S * norm.cdf(d1) - X * math.exp(-R * T) * norm.cdf(d1 - v * math.sqrt(T))
def call_delta(S, X, T, v):
    return norm.cdf((math.log(S / X) + (R + v * v / 2) * T) / (v * math.sqrt(T)))
def implied_vol(P, S, X, T):
    if not (max(S - X * math.exp(-R * T), 0.0) < P < S): return None
    try: return brentq(lambda v: bs_call(S, X, T, v) - P, 1e-4, 10.0)
    except ValueError: return None

cols = ["grp", "sym", "anchor", "gap", "side", "expiry", "strike", "date", "sessions_before", "half",
        "spot", "count", "volume", "vwap", "ask_volume", "open_interest"]
d = pd.read_csv(H + "panel_sched.csv", usecols=cols)
d = d[(d.side == "C") & (d.half == "PRE")]
cases = d.groupby(["sym", "anchor"]).agg(grp=("grp", "first"), gap=("gap", "first"))
print(f"cases {len(cases)}: {cases.grp.value_counts().to_dict()}")

K = ["sym", "anchor", "expiry", "strike"]
oi = d[d.open_interest.notna() & (d.open_interest > 0)]
OIG = {k: g.sort_values("date")[["date", "open_interest"]].values for k, g in oi.groupby(K)}
sp = {}
for k, g in d.groupby(["sym", "anchor", "expiry"]):
    s = np.sort(g.strike.unique()); df_ = np.round(np.diff(s), 4); df_ = df_[df_ > 0]
    if len(df_): sp[k] = pd.Series(df_).mode().min()

w = d[d.sessions_before.between(0, 4) & (d.volume > 0)].copy()

# ---- CHECK 1: ask_volume coverage by arm (traded call rows in the window)
w["has_ask"] = w.ask_volume.notna()
cov = w.groupby("grp").has_ask.mean()
print("\nCHECK 1 ask_volume coverage, traded call rows T-1..T-5:", (100 * cov).round(1).to_dict())
gapdiff = abs(cov.get("EARN_GAP_UP", np.nan) - cov.get("EARN_GAP_DOWN", np.nan)) * 100
print(f"  UP vs DOWN difference {gapdiff:.1f} pt" + ("   ** FLAG: > 5 pt **" if gapdiff > 5 else "   (within 5 pt)"))

w["usd"] = w.ask_volume.fillna(0) * w.vwap * 100
w["clip"] = w.volume / w["count"].where(w["count"] > 0)
q = w[(w.usd >= 1000) & (w["clip"] >= 2)].copy()

def row_delta(r):
    T = (pd.Timestamp(r.expiry) - pd.Timestamp(r.date)).days / 365
    if T <= 0 or not (r.spot > 0) or not (r.vwap > 0): return None, None
    v = implied_vol(r.vwap, r.spot, r.strike, T)
    if v is None: return None, None
    dl = call_delta(r.spot, r.strike, T, v); hi = HI
    if HI < dl <= HI_WIDE:
        step = sp.get((r.sym, r.anchor, r.expiry))
        if step:
            base = round(r.spot / step) * step
            grid = [base + i * step for i in range(-40, 41) if base + i * step > 0]
            if not any(LO <= call_delta(r.spot, k, T, v) <= HI for k in grid): hi = HI_WIDE
    return dl, hi
dh = [row_delta(r) for r in q.itertuples()]
q["delta"] = [a for a, _ in dh]; q["hi"] = [b for _, b in dh]
print(f"\ncontract-days passing size+ask: {len(q)}, delta abstains {q.delta.isna().sum()}, widened to 0.75: {(q.hi == HI_WIDE).sum()}")

def fires(qq, lo=LO, use_hi=True, hi_fixed=None):
    if hi_fixed is not None: m = qq.delta.notna() & qq.delta.between(lo, hi_fixed)
    else: m = qq.delta.notna() & (qq.delta >= lo) & (qq.delta <= qq.hi)
    z = qq[m]
    first = z.groupby(K).date.min().rename("d0").reset_index()
    def dorm(r):
        s = OIG.get((r.sym, r.anchor, r.expiry, r.strike), np.empty((0, 2)))
        own = [v for dd, v in s if dd == r.d0]; prev = [v for dd, v in s if dd < r.d0][-5:]
        return bool(own) and len(prev) >= 3 and max(own + list(prev)) <= 40
    first["dorm"] = first.apply(dorm, axis=1) if len(first) else []
    zz = z.merge(first, on=K); zz = zz[zz.dorm]
    tot = zz.groupby(["sym", "anchor"]).usd.sum()
    return tot[tot > 5000], zz

f, zz = fires(q)
cases["fire"] = cases.index.isin(f.index)
cases["year"] = cases.index.get_level_values("anchor").str[:4]
print(f"\nCHECK 2 fires: {cases.fire.sum()} of {len(cases)} cases; dormant qualifying contract-days {len(zz)}")
print("  by arm:", cases.groupby("grp").fire.agg(["sum", "size"]).assign(rate=lambda x: (100 * x["sum"] / x["size"]).round(1)).to_dict("index"))
print("  by year:", cases.groupby("year").fire.sum().to_dict())
gp = cases[cases.grp != "EARN_QUIET"].copy()
gp["up"] = gp.grp == "EARN_GAP_UP"
fd = gp[gp.fire].reset_index()
print(f"  gapped fires on {fd.anchor.nunique()} distinct anchor dates")

# ---- PRE-SPECIFIED SCORE
up = gp.up.values; fire = gp.fire.values
base = up.mean(); obs = up[fire].mean()
rng = np.random.default_rng(20261122)
perm = np.array([rng.permutation(up)[fire].mean() for _ in range(100_000)])
p = (perm >= obs - 1e-12).mean()
dates = gp.reset_index().anchor.values
ud = np.unique(dates); idx = {a: np.where(dates == a)[0] for a in ud}
bs = []
for _ in range(10_000):
    ii = np.concatenate([idx[a] for a in rng.choice(ud, len(ud))])
    ff = fire[ii]
    if ff.sum(): bs.append(up[ii][ff].mean())
lo95, hi95 = np.percentile(bs, [2.5, 97.5])
print(f"\nPRE-SPECIFIED: gapped fires that gapped UP {up[fire].sum()}/{fire.sum()} = {obs:.1%}   base {base:.1%}"
      f"   permutation p = {p:.4f}   date-bootstrap 95% CI [{lo95:.1%}, {hi95:.1%}]")
print("  COUNTS AS POSITIVE" if (p < 0.05 and lo95 > base) else "  does NOT count as positive (needs p < 0.05 AND CI lower bound > base)")

# ---- DESCRIPTION ONLY
print("\nDESCRIPTION ONLY")
def share(ff):
    g = gp.copy(); g["f"] = g.index.isin(ff.index); return g.up[g.f].sum(), g.f.sum()
a, b = share(fires(q, lo=0.25, hi_fixed=0.65)[0]); print(f"  delta 0.25-0.65: {a}/{b} up = {a/max(b,1):.1%}")
a, b = share(fires(q[q["clip"] <= 49])[0]); print(f"  avg clip <= 49:  {a}/{b} up = {a/max(b,1):.1%}")
print(f"  mean gap: fires {cases[cases.fire].gap.mean():+.2f}%  non-fires {cases[~cases.fire].gap.mean():+.2f}%")
print("  gapped up share of fires by year:", gp[gp.fire].groupby(gp[gp.fire].year).up.agg(['sum','size']).to_dict('index'))
