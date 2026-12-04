# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import pandas as pd, numpy as np, math
SP = _os.path.join(SPOOR_SCRATCH, "")
o = pd.read_csv(SP + "pool_opt.csv"); px = pd.read_csv(SP + "pool_px.csv")
cal = sorted(px[px.sym == "SPY"].date.unique())
m = o.symbol.str.extract(r"^\.([A-Z]+)(\d{6})([CP])([\d.]+)$"); o["tk"], o["exp"], o["cp"], o["K"] = m[0], pd.to_datetime(m[1], format="%y%m%d"), m[2], m[3].astype(float)
o = o[(o.vol.fillna(0) > 0) & o.close.notna()]
N = {"SLGC":"2023-01-09","WWE":"2023-01-11","VRAY":"2023-04-13","NWLI":"2023-05-16","X":"2023-08-14","EDR":"2023-10-25","AMPS":"2024-10-15",
     "PDCO":"2024-12-05","SAGE":"2025-01-27","ELME":"2025-02-13","PGRE":"2025-05-19"}
def spot(tk, d):
    g = o[(o.tk == tk) & (o.date == d)]
    c = g[g.cp == "C"].set_index(["exp", "K"]).close; p = g[g.cp == "P"].set_index(["exp", "K"]).close
    j = c.index.intersection(p.index); ests = []
    for (e, K) in j:
        t = (e - pd.Timestamp(d)).days / 365
        ests.append(c[(e, K)] - p[(e, K)] + K * math.exp(-0.05 * t))
    if not ests: return None, 0, None
    s0 = np.median(ests); near = [x for x, (e, K) in zip(ests, j) if abs(K / s0 - 1) < 0.25] or ests
    return float(np.median(near)), len(near), float(np.std(near) / max(np.median(near), 1e-9)) if len(near) > 1 else None
for tk, T in N.items():
    d0 = [d for d in cal if d < T][-1]; d1 = [d for d in cal if d > T][0]
    a = spot(tk, d0); b = spot(tk, d1)
    print(f"{tk:5} T {T}  pre {d0}: {a[0] and round(a[0],2)} (n={a[1]}, disp {a[2] and round(a[2],3)})   entry {d1}: {b[0] and round(b[0],2)} (n={b[1]}, disp {b[2] and round(b[2],3)})")
print("--- nearby days")
for tk, T in list(N.items()) + [("WWE", "2023-01-06")]:
    i = max(k for k, d in enumerate(cal) if d < T)
    for d in cal[i-3:i+5]:
        s = spot(tk, d)
        if s[0]: print(f"  {tk:5} T {T} {d}: {s[0]:.2f} n={s[1]}")
