"""Target or acquirer? Decide it from the filings, never from the gap.

The event list was built from merger proxies - PREM14A and DEFM14A are 82 of the
92 names. But a merger proxy is filed by ANY party to a merger whose own
shareholders must vote, which includes the ACQUIRER in a stock deal and both
sides of a merger of equals. RGLD bought Sandstorm. ALC bought STAAR - and STAAR
is itself in our name list. Those are buyers sitting in a sample of targets.

Using the price gap to sort them would be circular: it selects on the outcome,
so the surviving sample would be "deals that worked" and every payoff number
would be inflated. The question is factual - was this company acquired - and
the filings answer it.

A company that is acquired DEREGISTERS. It files Form 25 or 25-NSE (delisting)
and then 15-12B or 15-12G (deregistration), and its filings stop. An acquirer
keeps filing forever. So:

  delisted after the event      -> confirmed TARGET, deal closed
  still filing, event > 9 mo    -> acquirer, or a deal that broke
  still filing, event recent    -> pending; unknown, and the user does not care
                                   pending or not, so these stay but are tagged

Writes data/classify.json

Usage:  python3.12 study/spoor/classify.py
"""
import csv
import json
import pathlib
import time
from datetime import date

from ma_events_big import _get

HERE = pathlib.Path(__file__).parent
OUT = HERE / "data" / "classify.json"
TODAY = date(2026, 10, 24)
KILL = {"25", "25-NSE", "15-12B", "15-12G", "15F-12B", "15F-12G"}


def main():
    ev = {}
    with (HERE / "panel.csv").open() as f:
        for r in csv.DictReader(f):
            ev[r["sym"]] = r["event_date"]
    cik = {t["sym"]: t["cik"]
           for t in json.loads((HERE / "data" / "ma_targets_clean.json").read_text())}
    cache = json.loads(OUT.read_text()) if OUT.exists() else {}

    for i, s in enumerate(sorted(ev), 1):
        if s in cache:
            continue
        try:
            d = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
        except Exception as e:
            cache[s] = {"err": type(e).__name__}
            continue
        rec = d.get("filings", {}).get("recent", {})
        forms, dates = rec.get("form", []), rec.get("filingDate", [])
        dereg = sorted(dates[j] for j in range(len(forms))
                       if forms[j] in KILL and dates[j] > ev[s])
        cache[s] = {"last_filing": max(dates) if dates else None,
                    "dereg": dereg[0] if dereg else None,
                    "n": len(forms)}
        time.sleep(0.12)
        if i % 20 == 0:
            print(f"  [{i}/{len(ev)}]")
    OUT.write_text(json.dumps(cache, indent=0))

    groups = {"TARGET, delisted": [], "still filing, event > 9mo": [],
              "still filing, event recent": [], "error": []}
    for s, d in cache.items():
        if "err" in d:
            groups["error"].append(s); continue
        age = (TODAY - date(*map(int, ev[s].split("-")))).days
        if d["dereg"]:
            groups["TARGET, delisted"].append(s)
        elif age > 275:
            groups["still filing, event > 9mo"].append(s)
        else:
            groups["still filing, event recent"].append(s)
    print(f"\n{len(cache)} names classified from SEC filings\n")
    for k, v in groups.items():
        if not v:
            continue
        print(f"  {k:<30}{len(v):>4}  ({len(v)/len(cache):.0%})")
        print(f"    {' '.join(sorted(v))}\n")
    print("  'still filing, event > 9 months ago' is the contaminated group:")
    print("  nine months is long enough for a 2026-01 deal to have closed, so a")
    print("  company still filing is most likely the BUYER, not the target.")


if __name__ == "__main__":
    main()
