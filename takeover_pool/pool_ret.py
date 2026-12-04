# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import pandas as pd, numpy as np, json
from datetime import date, timedelta
SP = _os.path.join(SPOOR_SCRATCH, "")
px = pd.read_csv(SP + "pool_px.csv"); P = {s: g.set_index("date").close.sort_index() for s, g in px.groupby("sym")}
def at(s, d, side):   # side -1: last close strictly before d; +1: first close strictly after d; 0: last close <= d
    x = P[s]
    if side < 0: x = x[x.index < d]; return (x.index[-1], x.iloc[-1]) if len(x) else (None, None)
    if side > 0: x = x[x.index > d]; return (x.index[0], x.iloc[0]) if len(x) else (None, None)
    x = x[x.index <= d]; return (x.index[-1], x.iloc[-1]) if len(x) else (None, None)
# A-set names from 2023 on. sym = dxFeed symbol (USM -> AD). Exit rule: deal value if sold within 12m, else close at T+365.
A = [("SLGC","2023-01-09",None),("WWE","2023-01-11",None),("HPK","2023-01-23","HPK"),("MRCY","2023-01-31","MRCY"),("VRAY","2023-04-13",None),
     ("PINC","2023-05-09","PINC"),("NWLI","2023-05-16",None),("CSV","2023-06-29","CSV"),("USM","2023-08-04","AD"),("X","2023-08-14",None),
     ("EDR","2023-10-25",None),("ADPT","2023-11-09","ADPT"),("MDRX","2024-05-28",None),("TGLS","2024-06-25","TGLS"),("ANIK","2024-08-08","ANIK"),
     ("AMPS","2024-10-15",None),("IMXI","2024-11-08","IMXI"),("PDCO","2024-12-05",None),("MATW","2024-12-10","MATW"),("SAGE","2025-01-27",None),
     ("ELME","2025-02-13",None),("CHGG","2025-02-24","CHGG"),("GDOT","2025-03-10","GDOT"),("IRWD","2025-04-14","IRWD"),("PGRE","2025-05-19",None)]
out = []
for tk, T, s in A:
    e = (date.fromisoformat(T) + timedelta(days=365)).isoformat()
    r = dict(tk=tk, T=T)
    if s:
        r["d0"], r["pre"] = at(s, T, -1); r["d1"], r["entry"] = at(s, T, +1); r["dx"], r["exit"] = at(s, e, 0)
    r["spy"] = at("SPY", e, 0)[1] / at("SPY", T, +1)[1] - 1
    out.append(r)
json.dump(out, open(SP + "pool_ret_dx.json", "w"), default=str)
for r in out: print(r)
