# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, sys
from datetime import date, timedelta
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get
J = lambda u: json.loads(_get(u))
S = json.load(open(_os.path.join(SPOOR_SCRATCH, "feas_sec.json")))
for o in S:
    sub = J(f"https://data.sec.gov/submissions/CIK{o['cik'].zfill(10)}.json")["filings"]["recent"]
    a = date.fromisoformat(o["ann"])
    k = [(fd, it) for fm, fd, it in zip(sub["form"], sub["filingDate"], sub["items"])
         if fm == "8-K" and "1.01" in (it or "") and a - timedelta(days=120) <= date.fromisoformat(fd) <= date.fromisoformat(o["sale"])]
    pre = [x for x in k if x[0] <= o["ann"]]
    print(f"{o['tk']:5} ann {o['ann']}  sale {o['sale']}  1.01 8-Ks: {[x[0] for x in k]}  {'<-- 1.01 ON/BEFORE ann' if pre else ''}")
