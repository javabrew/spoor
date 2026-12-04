"""Coverage of PLAY80's signable call candidates, for the quote-fill monitor."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, sys
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
Q=set()
for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
    if r.get("lean") not in (None,""):
        Q.add((r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],r["side"]))
P80={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_PLAY80_sealed.json"))}
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
O=defaultdict(lambda:{"prem":0.,"cond":set()})
for t in ("p1_ticks_clean.csv","p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv",
          "batch1_ticks_clean.csv","ticks_set_clean.csv"):
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        if (r["sym"],r["anchor"]) not in P80 or iso(r["date"])>=r["anchor"] or r["side"]!="C": continue
        k=(r["sym"],r["date"],r["ts"],r["expiry"],r["strike"],"C")
        d=O[k]; d["prem"]+=f(r["prem"]); d["cond"].add(r.get("cond",""))
cand=[k for k,v in O.items() if v["prem"]>=25000 and not ({x for x in v["cond"] if x} & (MULTI|NOAGG))]
got=sum(1 for k in cand if k in Q)
print("%d %d %d" % (got,len(cand),100*got//max(len(cand),1)))
