# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, sys, asyncio, math
from datetime import date, timedelta
import pandas as pd
sys.path.insert(0, SPOOR_HOME); sys.path.insert(0, FERDINAND_HOME)
from takeover_calls import candles
SP = _os.path.join(SPOOR_SCRATCH, "")
S = json.load(open(SP + "feas_sec.json"))
GUESS = {"WWE": 80, "NWLI": 250, "EDR": 20}
def third_fri(y, m):
    d = date(y, m, 15); return d + timedelta(days=(4 - d.weekday()) % 7)
# 1. stock candles
stk = asyncio.run(candles([o["tk"] for o in S], date(2022, 7, 1), idle=5, cap=60))
st = pd.DataFrame(stk, columns=["sym", "date", "close", "vol", "vwap", "oi"])
print("stock candles returned for:", sorted(st.sym.unique()))
# 2. option grid
syms = {}
for o in S:
    px = o.get("px_rough") or GUESS[o["tk"]]; a = date.fromisoformat(o["ann"])
    exps = []
    y, m = a.year, a.month
    while len(exps) < 2:
        f = third_fri(y, m)
        if f > a + timedelta(days=10): exps.append(f)
        m += 1
        if m == 13: y, m = y + 1, 1
    ks = set()
    for step in ((0.5, 1.0) if px < 10 else (1.0, 2.5) if px < 60 else (5.0, 10.0)):
        k = math.ceil(px * 0.6 / step) * step
        while k <= px * 1.5: ks.add(round(k, 2)); k += step
    for e in exps:
        for k in ks:
            for cp in "CP": syms[f".{o['tk']}{e:%y%m%d}{cp}{k:g}"] = o["tk"]
print("option symbols", len(syms), flush=True)
rows = []; L = list(syms)
by_start = {o["tk"]: date.fromisoformat(o["ann"]) - timedelta(days=5) for o in S}
for i in range(0, len(L), 40):
    ch = L[i:i+40]
    rows += asyncio.run(candles(ch, min(by_start[syms[s]] for s in ch), idle=3, cap=30))
k = pd.DataFrame(rows, columns=["symbol", "date", "close", "vol", "vwap", "oi"]).drop_duplicates(["symbol", "date"])
k.to_csv(SP + "feas_opt.csv", index=False)
for o in S:
    a = o["ann"]; g = k[k.symbol.str.startswith("." + o["tk"]) & (k.date > a)]
    if g.empty: print(f"{o['tk']:5} NO option candles after ann"); continue
    d1 = g.date.min(); g1 = g[(g.date == d1) & (g.vol.fillna(0) > 0)].copy()
    g1["key"] = g1.symbol.str.replace(r"[CP](?=[\d.]+$)", "|", regex=True)
    pairs = g1.groupby("key").symbol.count(); np_ = int((pairs == 2).sum())
    print(f"{o['tk']:5} ann {a} first day {d1}: traded contracts {len(g1)}, C+P pairs same strike {np_}")
