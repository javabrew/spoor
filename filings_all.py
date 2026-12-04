"""Cache every SEC filing for all 228 acquisition targets. Incremental.

filings.json already holds the 92 names from the first panel. This adds the
rest. Free, SEC only, and it is the input to dating the events properly - which
is the step that was skipped the first time and voided a day of results.
"""
import json, pathlib, time
from ma_events_big import _get

D = pathlib.Path(__file__).parent / "data"
F = D / "filings.json"


def main():
    tg = json.loads((D / "ma_targets_clean.json").read_text())
    cache = json.loads(F.read_text()) if F.exists() else {}
    todo = [t for t in tg if t["sym"] not in cache]
    print(f"{len(tg)} targets, {len(cache)} cached, {len(todo)} to fetch")
    for i, t in enumerate(todo, 1):
        s = t["sym"]
        try:
            d = json.loads(_get(
                f"https://data.sec.gov/submissions/CIK{t['cik']:010d}.json"))
        except Exception as e:
            cache[s] = {"err": type(e).__name__}
            continue
        r = d.get("filings", {}).get("recent", {})
        f, it, dt = r.get("form", []), r.get("items", []), r.get("filingDate", [])
        it = it or [""] * len(f)
        cache[s] = [[f[j], it[j] or "", dt[j]] for j in range(len(f))]
        time.sleep(0.12)
        if i % 30 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    F.write_text(json.dumps(cache))
    ok = sum(1 for v in cache.values() if isinstance(v, list))
    print(f"\nwrote {F}  -  {len(cache)} names, {ok} with filings")


if __name__ == "__main__":
    main()
