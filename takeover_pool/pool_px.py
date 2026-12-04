# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, asyncio, json
from datetime import date
import pandas as pd
sys.path.insert(0, SPOOR_HOME); sys.path.insert(0, FERDINAND_HOME)
from takeover_calls import candles
SP = _os.path.join(SPOOR_SCRATCH, "")
TK = ["SPY","NCR","VYX","GFF","ARGO","ADMA","CIR","PLXP","MBI","SLGC","LAB","WWE","TKO","HPK","MRCY","VRAY","VRAYQ","PINC","NWLI","CSV",
      "USM","AD","X","EDR","ADPT","MDRX","TGLS","ANIK","AMPS","IMXI","PDCO","MATW","SAGE","ELME","CHGG","GDOT","IRWD","PGRE"]
rows = asyncio.run(candles(TK, date(2022, 6, 1), idle=6, cap=150))
df = pd.DataFrame(rows, columns=["sym","date","close","vol","vwap","oi"]).drop_duplicates(["sym","date"])
df.to_csv(SP + "pool_px.csv", index=False)
g = df.groupby("sym").date.agg(["min","max","count"])
print(g.to_string()); print("missing:", [t for t in TK if t not in g.index])
