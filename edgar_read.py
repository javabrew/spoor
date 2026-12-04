"""Pull the most recent earnings 8-K exhibit for a list of tickers from EDGAR.

Reuses the User-Agent already established for SEC access in ma_events_big.py.
Saves the stripped text so it can be grepped rather than re-fetched.

Usage:  python3.12 edgar_read.py FIX PWR VRT MTZ
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import html, json, pathlib, re, sys, time, urllib.request
HDR={"User-Agent": __import__("os").environ.get("SEC_USER_AGENT", "YOUR_NAME your.email@example.com")}  # SEC requires a contact
OUT=pathlib.Path(_os.path.join(SPOOR_SCRATCH, "edgar"))
OUT.mkdir(exist_ok=True)
def get(u,t=45):
    time.sleep(0.25)
    return urllib.request.urlopen(urllib.request.Request(u,headers=HDR),timeout=t).read()
tick=json.loads(get("https://www.sec.gov/files/company_tickers.json"))
CIK={v["ticker"]:(str(v["cik_str"]).zfill(10),v["title"]) for v in tick.values()}
for t in sys.argv[1:]:
    if t not in CIK: print(f"{t}: no CIK"); continue
    cik,name=CIK[t]
    sub=json.loads(get(f"https://data.sec.gov/submissions/CIK{cik}.json"))
    r=sub["filings"]["recent"]
    done=False
    for i,(f,d,acc) in enumerate(zip(r["form"],r["filingDate"],r["accessionNumber"])):
        if f!="8-K" or "2.02" not in (r["items"][i] or ""): continue
        a=acc.replace("-","")
        base=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a}"
        try: idx=get(f"{base}/").decode("utf8","ignore")
        except Exception as e: print(f"{t}: index fail {e}"); break
        exs=[e for e in re.findall(r'href="([^"]+\.htm)"',idx)
             if re.search(r'ex.?99',e.split("/")[-1],re.I)]
        if not exs: print(f"{t} {d}: no 99.x exhibit"); break
        fn=exs[0].split("/")[-1]
        raw=get(f"{base}/{fn}").decode("utf8","ignore")
        txt=html.unescape(re.sub(r"<[^>]+>"," ",raw))
        txt=re.sub(r"[ \t\xa0]+"," ",txt); txt=re.sub(r"\n\s*\n+","\n",txt)
        (OUT/f"{t}.txt").write_text(txt)
        print(f"{t:<6} {name[:34]:<36} 8-K {d}  {len(txt):>7,} chars -> {t}.txt")
        done=True; break
    if not done: print(f"{t}: no recent 2.02 8-K found")
