"""Split blind_orders_FULL.csv into what Claude may read and a SEALED outcome file.
Removed from the readable file: gap, segment, and anything at or after the anchor session."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import pandas as pd, pathlib
B=pathlib.Path(_os.path.join(SPOOR_HOME, "blind"))
d=pd.read_csv(B/"blind_orders_FULL.csv")
leak=[c for c in d.columns if c in ("gap","segment","anchor_close","multiple","ret","outcome","band","pnl_per_5k")]
d.groupby(["sym","anchor"])[[c for c in ("gap","segment") if c in d.columns]].first().to_csv(B/"SEALED_outcomes.csv")
r=d.drop(columns=leak)
r=r[r.date<r.anchor]
r.to_csv(B/"blind_orders.csv",index=False)
print("dropped columns:",leak,"| readable rows",len(r),"| cases",r.groupby(['sym','anchor']).ngroups)
print("columns kept:",list(r.columns))
