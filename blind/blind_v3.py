"""Run FROZEN v3 (dormant_v3.py fires(), unchanged) on the blind cases. Outcome-blind."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import pandas as pd, numpy as np
H=_os.path.join(SPOOR_HOME, "")
ns={}; exec(open(H+"dormant_v3.py").read().split("def arg(")[0], ns)
r=pd.read_csv(H+"blind/blind_orders.csv")
q=pd.read_csv(H+"blind/blind_quotes.csv")
K=["sym","anchor","ts","expiry","strike","side"]
r=r.drop(columns=["bid","ask","aggr","lean","quote_src"]).merge(q[K+["bid","ask","aggr","lean"]],on=K,how="left")
r["quote_src"]=np.where(r.aggr.notna(),"REAL","")
r["legs"]=np.where(r.leg_type=="MULTI","SPREAD",np.where(r.leg_type=="SINGLE","SINGLE","UNKNOWN"))
oi=pd.read_csv(H+"blind/blind_oi.csv")
f,info=ns["fires"](r,oi)
print("cases",r.groupby(['sym','anchor']).ngroups,"|",info)
print(f"FIRES {len(f)} on {f.reset_index().anchor.nunique() if len(f) else 0} dates")
print(f.sort_values("total",ascending=False).to_string())
f.to_csv(H+"blind/blind_fires.csv")
r.to_csv(H+"blind/blind_trades_signed.csv",index=False)
