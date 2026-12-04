# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, re, sys, collections
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get
J = lambda u: json.loads(_get(u))
TK = {"0000104894":"ELME","0000821130":"USM","0000891024":"PDCO","0000896841":"AVID","0001037390":"INDT","0001091748":"ARGO",
"0001091883":"CIR","0001091907":"WWE","0001163302":"X","0001267813":"MRNS","0001293282":"TTGT","0001597553":"SAGE","0001605607":"PGRE",
"0001635984":"NWLI","0001643269":"SUMO","0001683695":"IMXI","0001689657":"CELL","0001766363":"EDR","0001808865":"ITOS","0001828723":"AMPS",
"0001837412":"SLGC","0001910851":"RCM"}
SALE = ("DEFM14A","PREM14A","DEFM14C","PREM14C","SC 14D9","SC 13E3","SC TO-T")
d = json.load(open(_os.path.join(SPOOR_HOME, "ma_classified.json")))
out = []
for r in d:
    if r["cls"] != "COMPANY" or not r["sale_filing"]: continue
    c10 = r["cik"].zfill(10); o = dict(cik=r["cik"], tk=TK[r["cik"]], ann=r["date"], sale=r["sale_filing"], float=r["float"])
    try:
        f = J(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c10}/dei/EntityCommonStockSharesOutstanding.json")
        v = [x for u in f["units"].values() for x in u if x["end"] < r["date"]]
        if v: o["shares"] = max(v, key=lambda x: x["end"])["val"]
    except Exception as e: o["shares_err"] = str(e)[:40]
    if o.get("shares"): o["px_rough"] = round(r["float"] / o["shares"], 2)
    sub = J(f"https://data.sec.gov/submissions/CIK{c10}.json")["filings"]["recent"]
    cands = [(fd, fm, a, p) for fm, fd, a, p in zip(sub["form"], sub["filingDate"], sub["accessionNumber"], sub["primaryDocument"])
             if fm in SALE and fd >= r["sale_filing"]]
    cands.sort()
    for fd, fm, a, p in cands[:3]:
        u = f"https://www.sec.gov/Archives/edgar/data/{int(r['cik'])}/{a.replace('-','')}/{p}"
        try:
            t = re.sub(r"<[^>]+>", " ", _get(u).decode("utf-8", "ignore") if isinstance(_get(u), bytes) else _get(u))
        except Exception as e:
            continue
        t = re.sub(r"&#160;|&nbsp;|\s+", " ", t)
        m = collections.Counter(re.findall(r"\$\s?(\d{1,4}\.\d{2,4}) per share(?:,)? in cash", t))
        m2 = collections.Counter(re.findall(r"\$\s?(\d{1,4}\.\d{2,4}) in cash", t))
        stock = len(re.findall(r"exchange ratio", t, re.I))
        o.update(form=fm, fdate=fd, cash_top=m.most_common(3) or m2.most_common(3), exch_ratio_mentions=stock)
        break
    out.append(o); print(o, flush=True)
json.dump(out, open(_os.path.join(SPOOR_SCRATCH, "feas_sec.json"), "w"), indent=1)
