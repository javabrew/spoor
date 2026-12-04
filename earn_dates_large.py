"""8-K item 2.02 dates for large caps with heavy employee equity.
Handles the 1000-filing cap: filings.files[] holds the older pages."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys, time
sys.path.insert(0,SPOOR_HOME)
from ma_events_big import _get

NAMES=["GOOG","MSFT","AMZN","META","NVDA","AAPL","INTC","AMD","CRM","ADBE",
       "NOW","SNOW","PANW","UBER","ABNB","COIN","NFLX","ORCL","QCOM","PLTR"]
OUT=pathlib.Path(_os.path.join(SPOOR_SCRATCH, "earn_dates.json"))

raw=json.loads(_get("https://www.sec.gov/files/company_tickers.json"))
cik={}
for r in raw.values():
    t=r["ticker"]
    if t in NAMES: cik.setdefault(t,int(r["cik_str"]))
missing=[n for n in NAMES if n not in cik]
print(f"  resolved {len(cik)}/{len(NAMES)} CIKs" + (f"  MISSING {missing}" if missing else ""))

res={}
for n in NAMES:
    if n not in cik: continue
    d=json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik[n]:010d}.json"))
    pages=[d["filings"]["recent"]]
    for f in d["filings"].get("files",[]):
        try:
            pages.append(json.loads(_get(f"https://data.sec.gov/submissions/{f['name']}")))
            time.sleep(0.12)
        except Exception: pass
    # acceptanceDateTime is the REAL before/after-close flag. Inferring it from
    # which session moved more is circular - the outcome would be setting the
    # window the signal is measured in.
    ds={}
    for p in pages:
        fm,it,dt=p.get("form",[]),p.get("items",[]),p.get("filingDate",[])
        ac=p.get("acceptanceDateTime",[]) or [""]*len(fm)
        it=it or [""]*len(fm)
        for j in range(len(fm)):
            if str(fm[j]).startswith("8-K") and "2.02" in str(it[j] or ""):
                ds[dt[j]]=str(ac[j] or "")
    res[n]=sorted([k,v] for k,v in ds.items())
    print(f"  {n:<6}{len(pages)} pages  {len(res[n]):>3} 2.02 dates  "
          f"{(res[n][0][0]+' .. '+res[n][-1][0]) if res[n] else 'NONE'}"
          f"   acct_times {sum(1 for _,a in res[n] if a)}")
    time.sleep(0.12)

OUT.write_text(json.dumps(res,indent=0))
print(f"\n  wrote {OUT}")
