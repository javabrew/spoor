"""Earnings release dates for the panel's names, from SEC 8-K item 2.02.

Needed because the session-1 volume spike is NOT deal-specific: the same test
on the earnings panel fires on 81% of windows against 61% for takeovers, with a
bigger median ratio (3.10x vs 1.64x). So "an event is imminent" is what the tape
says, and earnings is the single largest competing explanation.

Earnings dates are PUBLIC, so excluding a name that is about to report costs
nothing and removes that confound outright. The user: "Exclude about to report
sure."

SOURCE: the SEC submissions API. Form 8-K carries an `items` field, and item
2.02 is "Results of Operations and Financial Condition" - the earnings release
itself. That is authoritative and free, and it is the SEC rather than the
tastytrade entitlement, so no API-load question. The request header comes from
ma_events_big, which already established it for this same service.

Writes data/earnings_dates.json  {sym: [dates]}

Usage:  python3.12 study/spoor/earnings_dates.py
"""
import csv
import json
import pathlib
import time

from ma_events_big import _get

HERE = pathlib.Path(__file__).parent
OUT = HERE / "data" / "earnings_dates.json"


def main():
    syms = set()
    with (HERE / "panel.csv").open() as f:
        for r in csv.DictReader(f):
            syms.add(r["sym"])
    cik = {t["sym"]: t["cik"]
           for t in json.loads((HERE / "data" / "ma_targets_clean.json").read_text())}
    missing = sorted(syms - set(cik))
    todo = sorted(syms & set(cik))
    print(f"{len(syms)} names in the panel, {len(todo)} with a cached CIK, "
          f"{len(missing)} without")
    if missing:
        print(f"  no CIK: {' '.join(missing)}")

    cache = json.loads(OUT.read_text()) if OUT.exists() else {}
    for i, s in enumerate(todo, 1):
        if s in cache:
            continue
        url = f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"
        try:
            d = json.loads(_get(url))
        except Exception as e:
            print(f"  {s}: {type(e).__name__}")
            cache[s] = []
            continue
        rec = d.get("filings", {}).get("recent", {})
        forms = rec.get("form", [])
        items = rec.get("items", [""] * len(forms))
        dates = rec.get("filingDate", [])
        got = sorted({dates[j] for j in range(len(forms))
                      if forms[j] == "8-K" and "2.02" in (items[j] or "")})
        cache[s] = got
        if i % 15 == 0 or len(got) == 0:
            print(f"  [{i}/{len(todo)}] {s}: {len(got)} earnings 8-Ks")
        time.sleep(0.15)          # SEC asks for <= 10 requests a second
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(cache, indent=0))
    n = sum(len(v) for v in cache.values())
    have = sum(1 for v in cache.values() if v)
    print(f"\nwrote {OUT}")
    print(f"  {have} of {len(cache)} names have at least one earnings 8-K, "
          f"{n:,} dates total")
    print(f"  median per name: "
          f"{sorted(len(v) for v in cache.values())[len(cache)//2]}")


if __name__ == "__main__":
    main()
