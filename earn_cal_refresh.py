"""Re-fetch SEC 8-K item 2.02 history for NAMED tickers, overwriting their cached
entry in data/earn_cal.json. earn_cal.py skips names already cached, so a name
cached in July/August never sees its October release - the 'calendar_ends_*'
UNKNOWNs. Same request and parse as earn_cal.py. 2026-11-17.
Usage: python3.12 earn_cal_refresh.py SYM [SYM ...]"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys, time
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get, tickers_by_cik
F = pathlib.Path(_os.path.join(SPOOR_HOME, "data/earn_cal.json"))
cache = json.loads(F.read_text())
cik = {}
for c, ts in tickers_by_cik().items():
    for t in ts: cik.setdefault(t, c)
done = 0
for s in sys.argv[1:]:
    c = cik.get(s) or (cache.get(s) or {}).get("cik")
    if not c: print("  %-6s no CIK" % s); continue
    try: d = json.loads(_get(f"https://data.sec.gov/submissions/CIK{int(c):010d}.json"))
    except Exception as e: print("  %-6s ERROR %s" % (s, type(e).__name__)); continue
    r = d.get("filings", {}).get("recent", {})
    fm = r.get("form", []); it = r.get("items", []) or [""]*len(fm)
    dt = r.get("filingDate", []); ac = r.get("acceptanceDateTime", []) or [""]*len(fm)
    ev = [[dt[j], ac[j] or ""] for j in range(len(fm)) if str(fm[j]).startswith("8-K") and "2.02" in str(it[j] or "")]
    old = (cache.get(s) or {}).get("ev") or []
    cache[s] = {"cik": int(c), "ev": sorted(ev)}; done += 1
    print("  %-6s %d -> %d releases, last %s" % (s, len(old), len(ev), max((x[0] for x in ev), default="-")))
    time.sleep(0.15)
F.write_text(json.dumps(cache)); print("refreshed %d names" % done)
