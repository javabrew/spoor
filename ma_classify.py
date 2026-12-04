"""Classify each 'strategic alternatives' 8-K (ma_candidates.json, float $250M-10B) as COMPANY vs SEGMENT review
by the sentences that contain the phrase. 2026-11-23, user "1 and 2". SEC requests only (ma_events_big._get).
SEGMENT if every phrase sentence names a part: business|segment|division|unit|subsidiar|portfolio|assets|operations of|brand|product line.
COMPANY if any phrase sentence names the whole: 'the company'|'the corporation'|'maximize shareholder value'|'sale of the'
without a part word, or no part word at all. Writes ma_classified.json."""
import json, re, html
from ma_events_big import _get
rows=json.load(open("ma_candidates.json"))
PART=re.compile(r"\b(business(es)?|segment|division|unit|subsidiar\w*|portfolio|assets|brand|product line|operations of|stake|interest in)\b",re.I)
PH=re.compile(r"strategic alternatives",re.I)
out=[]
for r in rows:
    if r.get("skip") or not r.get("float") or not (250e6<=r["float"]<=10e9) or r.get("sale_ever_before"): continue
    cik=str(int(r["cik"])); a=r["adsh"].replace("-","")
    try:
        idx=json.loads(_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{a}/index.json"))
        docs=[i["name"] for i in idx["directory"]["item"] if i["name"].lower().endswith((".htm",".html",".txt")) and "index" not in i["name"].lower()]
        sents=[]
        for d in docs[:6]:
            t=_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{a}/{d}").decode("utf-8","ignore")
            t=html.unescape(re.sub(r"<[^>]+>"," ",t)); t=re.sub(r"\s+"," ",t)
            sents+=[s.strip() for s in re.split(r"(?<=[.;])\s",t) if PH.search(s)]
        part=[bool(PART.search(s)) for s in sents]
        r["n_sent"]=len(sents); r["cls"]="UNKNOWN" if not sents else ("SEGMENT" if all(part) else "COMPANY")
        r["example"]=(sents[0][:300] if sents else "")
    except Exception as e:
        r["cls"]="ERR"; r["example"]=str(e)[:80]
    out.append(r)
json.dump(out,open("ma_classified.json","w"),indent=0)
print("done",len(out))
