# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, re, sys, html
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get
# expected consideration per share (my recall) -> confirm string appears in the company's own sale filing
EXP = {"0001163302":("X","55.00"),"0001766363":("EDR","27.50"),"0001828723":("AMPS","5.00"),"0000891024":("PDCO","31.35"),
       "0001597553":("SAGE","8.50"),"0001605607":("PGRE","6.60"),"0001635984":("NWLI","500.00"),"0001683695":("IMXI","16.00"),
       "0001837412":("SLGC","1.11"),"0001091907":("WWE","exchang"),"0000104894":("ELME","per share")}
SALE = ("DEFM14A","PREM14A","DEFM14C","PREM14C","SC 14D9","PREM14A/A","DEFM14A/A")
for cik,(tk,s) in EXP.items():
    sub = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik}.json"))["filings"]["recent"]
    c = sorted((fd,fm,a,p) for fm,fd,a,p in zip(sub["form"],sub["filingDate"],sub["accessionNumber"],sub["primaryDocument"]) if fm in SALE)
    if not c: print(tk,"no sale doc"); continue
    fd,fm,a,p = c[-1]
    b = _get(f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a.replace('-','')}/{p}")
    t = re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ", b.decode("utf-8","ignore") if isinstance(b,bytes) else b)))
    i = t.find(s); n = t.count(s)
    print(f"{tk:5} {fm} {fd}  '{s}' found {n}x :: {t[max(0,i-150):i+120] if i>=0 else '-'}\n")
