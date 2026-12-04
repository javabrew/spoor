"""The REAL announcement dates: 8-K item 1.01.

The panel's event dates came from scanning price history for each name's biggest
gap. For 42 of 92 names that gap is an earnings reaction, and only 29 of 92 sit
in a plausible window before the merger proxy. So the dates are wrong and
everything measured on them is suspect.

Item 1.01 of Form 8-K is "Entry into a Material Definitive Agreement" and must
be filed within four business days. For an acquisition that filing IS the
announcement. Item 1.02 (termination) is collected too, because a broken deal is
a different event and must not be mistaken for one.

Free, authoritative, SEC only - no tastytrade, no DXFeed.

Writes data/real_dates.json  {sym: {"1.01": [...], "1.02": [...]}}

Usage:  python3.12 study/spoor/real_dates.py
"""
import csv, json, pathlib, time
from ma_events_big import _get

HERE = pathlib.Path(__file__).parent
OUT = HERE / "data" / "real_dates.json"


def main():
    syms = set()
    with (HERE / "panel.csv").open() as f:
        for r in csv.DictReader(f):
            syms.add(r["sym"])
    cik = {t["sym"]: t["cik"]
           for t in json.loads((HERE / "data" / "ma_targets_clean.json").read_text())}
    cache = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = sorted(syms & set(cik))
    for i, s in enumerate(todo, 1):
        if s in cache:
            continue
        try:
            d = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
        except Exception as e:
            cache[s] = {"err": type(e).__name__}
            continue
        rec = d.get("filings", {}).get("recent", {})
        forms = rec.get("form", [])
        items = rec.get("items", [""] * len(forms))
        dates = rec.get("filingDate", [])
        out = {"1.01": [], "1.02": []}
        for j in range(len(forms)):
            if forms[j] != "8-K":
                continue
            it = items[j] or ""
            for code in ("1.01", "1.02"):
                if code in it:
                    out[code].append(dates[j])
        cache[s] = {k: sorted(set(v)) for k, v in out.items()}
        time.sleep(0.12)
        if i % 25 == 0:
            print(f"  [{i}/{len(todo)}]")
    OUT.write_text(json.dumps(cache, indent=0))
    n101 = sum(len(v.get("1.01", [])) for v in cache.values() if "err" not in v)
    have = sum(1 for v in cache.values() if v.get("1.01"))
    print(f"\nwrote {OUT}")
    print(f"  {have} of {len(cache)} names have at least one item 1.01, "
          f"{n101:,} filings total")
    print(f"  median per name: "
          f"{sorted(len(v.get('1.01', [])) for v in cache.values())[len(cache)//2]}")
    print("\n  NOTE: item 1.01 covers ANY material agreement - credit facilities,")
    print("  leases, big supply contracts - not only mergers. So the candidate")
    print("  announcement is the item 1.01 that sits closest BEFORE the merger")
    print("  proxy, not simply the latest one. That pick needs checking by name,")
    print("  which with 92 names is exactly what the user asked for.")


if __name__ == "__main__":
    main()
