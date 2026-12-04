"""Refresh the 8-K item 2.02 calendar for names whose coverage ends before their
anchor.

The user, 2026-11-10: "Can you fix the 'scheduled' no, if we know it is yes?"

data/earn_cal.json was fetched 2026-10-31 but `earn_cal.py` SKIPS any name
already cached (`todo = [s for s in uni if s not in cache]`), so names cached
in an earlier run still carry whatever history they had then. For 58 of the 128
clean cases the stored history ends in July or August 2026 - before the anchor
- so "no 8-K within 6 days" was a COVERAGE GAP read as evidence of no earnings.
NKE, DAL, RTX and KMB were all being called non-earnings.

This re-fetches those names only and MERGES into the file: a name's entry is
replaced only when the new fetch returns at least as many events as the old one,
so a failed or truncated response can never shrink the stored history.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, datetime as _dt, json, pathlib, sys, time
TODAY=_dt.date.today().isoformat()
sys.path.insert(0,SPOOR_HOME)
from ma_events_big import _get, tickers_by_cik
H=pathlib.Path(SPOOR_HOME); F=H/"data/earn_cal.json"
cache=json.loads(F.read_text())
C=list(csv.DictReader(open(H/"MIXED_tick_pre4_allbands.csv")))
# Every clean-set name, so each one carries a current `fetched` stamp. Without
# it, "the last 8-K predates the anchor" is ambiguous: it means either the
# company had not reported yet OR the snapshot was taken before it did. NKE's
# history ends 2026-10-01 and its anchor is 2026-10-15 - with a fetch stamp of
# today that absence is real evidence, without one it is unreadable.
stale=sorted({r["sym"] for r in C})
print("  %d names to refresh" % len(stale), flush=True)
tk=tickers_by_cik(); cik={}
for c,ts in tk.items():
    for t in ts: cik.setdefault(t,c)
grew=same=fail=0
for i,s in enumerate(stale,1):
    if s not in cik: fail+=1; continue
    try:
        d=json.loads(_get("https://data.sec.gov/submissions/CIK%010d.json" % cik[s]))
    except Exception as e:
        print("    %s fetch failed (%s)" % (s,type(e).__name__), flush=True); fail+=1; continue
    r=d.get("filings",{}).get("recent",{})
    fm=r.get("form",[]); it=r.get("items",[]) or [""]*len(fm)
    dt=r.get("filingDate",[]); ac=r.get("acceptanceDateTime",[]) or [""]*len(fm)
    ev=sorted([dt[j],ac[j] or ""] for j in range(len(fm))
              if str(fm[j]).startswith("8-K") and "2.02" in str(it[j] or ""))
    old=(cache.get(s) or {}).get("ev") or []
    # NEVER SHRINK. A truncated response must not destroy stored history.
    if len(ev)>=len(old):
        cache[s]={"cik":cik[s],"ev":ev,"fetched":TODAY}
        if len(ev)>len(old): grew+=1
        else: same+=1
    else:
        print("    %s returned FEWER events (%d < %d) - keeping the old entry"
              % (s,len(ev),len(old)), flush=True); same+=1
        cache[s]["fetched"]=TODAY        # the stamp is still valid: we did ask
    time.sleep(0.12)
    if i%25==0: print("    %d/%d" % (i,len(stale)), flush=True)
F.write_text(json.dumps(cache))
print("  grew %d | unchanged %d | failed %d" % (grew,same,fail))
