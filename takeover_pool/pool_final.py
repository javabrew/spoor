# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, numpy as np, pandas as pd
SP = _os.path.join(SPOOR_SCRATCH, "")
px = pd.read_csv(SP + "pool_px.csv"); P = {s: g.set_index("date").close.sort_index() for s, g in px.groupby("sym")}
def last(s, d): x = P[s][P[s].index <= d]; return x.iloc[-1]
def first_after(s, d): x = P[s][P[s].index > d]; return x.iloc[0]
dx = {r["tk"]: r for r in json.load(open(SP + "pool_ret_dx.json"))}
R = []
for tk, r in dx.items():
    if "entry" in r and r.get("entry"):
        R.append(dict(tk=tk, T=r["T"], pre=float(r["pre"]), entry=float(r["entry"]), exit=float(r["exit"]), how="market 12m", spy=float(r["spy"])))
# option-parity names: (tk, T, pre, entry, exit, how, spy-window end)
def spy(T, end): return last("SPY", end) / first_after("SPY", T) - 1
add = [("WWE","2023-01-06",70.89,87.79, last("TKO","2024-01-06"), "1 TKO share at 12m", "2024-01-06"),
       ("SLGC","2023-01-09",2.59,3.20, 1.11*last("LAB","2024-01-09"), "1.11 LAB at 12m", "2024-01-09"),
       ("VRAY","2023-04-13",3.07,1.34, 0.0, "bankrupt Jul 2023 -> 0", "2024-04-13"),
       ("X","2023-08-14",22.60,30.34, 55.00, "deal $55, closed Jun 2025", "2025-06-18"),
       ("EDR","2023-10-25",18.11,22.17, 27.50, "deal $27.50, closed Mar 2025", "2025-03-24"),
       ("AMPS","2024-10-15",None,3.64, 5.00, "deal $5.00, closed Apr 2025", "2025-04-15"),
       ("PDCO","2024-12-05",21.73,22.86, 31.35, "deal $31.35, closed Apr 2025", "2025-04-21"),
       ("SAGE","2025-01-27",6.92,7.33, 8.50, "deal $8.50 (+CVR ignored)", "2025-08-01"),
       ("PGRE","2025-05-19",None,5.38, 6.60, "deal $6.60", "2025-12-15")]
for tk, T, pre, en, ex, how, end in add:
    R.append(dict(tk=tk, T=T, pre=pre, entry=en, exit=float(ex), how=how, spy=spy(T, end)))
D = pd.DataFrame(R).sort_values("T")
D["jump"] = D.entry / D.pre - 1; D["ret"] = D.exit / D.entry - 1; D["xs"] = D.ret - D.spy
pd.set_option("display.width", 200)
print(D[["tk","T","pre","entry","jump","exit","how","ret","spy","xs"]].round(3).to_string(index=False))
rng = np.random.default_rng(1)
for col in ("ret", "xs"):
    v = D[col].values; bs = [rng.choice(v, len(v)).mean() for _ in range(20000)]
    print(f"{col}: n={len(v)} mean {v.mean():+.1%}  median {np.median(v):+.1%}  95% [{np.percentile(bs,2.5):+.1%}, {np.percentile(bs,97.5):+.1%}]  wins {(v>0).mean():.0%}")
print("jump: mean", f"{D.jump.mean():+.1%}", "median", f"{D.jump.median():+.1%}", "n", D.jump.notna().sum())
D.to_csv(SP + "pool_final.csv", index=False)
