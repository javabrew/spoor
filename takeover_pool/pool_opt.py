# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import sys, asyncio, json, math
from datetime import date, timedelta
import pandas as pd
sys.path.insert(0, SPOOR_HOME); sys.path.insert(0, FERDINAND_HOME)
from takeover_calls import candles
SP = _os.path.join(SPOOR_SCRATCH, "")
N = {"SLGC":("2023-01-09",3.5),"WWE":("2023-01-11",80),"VRAY":("2023-04-13",3),"NWLI":("2023-05-16",250),"X":("2023-08-14",28),
     "EDR":("2023-10-25",20),"AMPS":("2024-10-15",3),"PDCO":("2024-12-05",25),"SAGE":("2025-01-27",7),"ELME":("2025-02-13",16),"PGRE":("2025-05-19",4.5)}
def steps(p): return (0.5,1.0) if p < 10 else (1.0,2.5) if p < 60 else (5.0,10.0)
syms = {}
for t,(a,p) in N.items():
    a = date.fromisoformat(a)
    exps = [a + timedelta(days=i) for i in range(1, 110) if (a + timedelta(days=i)).weekday() == 4]
    exps = [e for e in exps if 15 <= e.day <= 21 or (e - a).days <= 21]
    ks = set()
    for s in steps(p):
        k = math.ceil(p*0.4/s)*s
        while k <= p*2.0: ks.add(round(k,2)); k += s
    for e in exps:
        for k in ks:
            for cp in "CP": syms[f".{t}{e:%y%m%d}{cp}{k:g}"] = t
print(len(syms), flush=True)
L = list(syms); rows = []
for i in range(0, len(L), 40):
    ch = L[i:i+40]; st = min(date.fromisoformat(N[syms[s]][0]) for s in ch) - timedelta(days=7)
    rows += asyncio.run(candles(ch, st, idle=3, cap=30))
    if i % 800 == 0: print(i, len(rows), flush=True)
pd.DataFrame(rows, columns=["symbol","date","close","vol","vwap","oi"]).drop_duplicates(["symbol","date"]).to_csv(SP+"pool_opt.csv", index=False)
print("done", len(rows))
