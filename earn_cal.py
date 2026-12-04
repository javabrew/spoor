"""The earnings calendar for the BROAD liquid universe, from SEC 8-K item 2.02.

WHY THIS EXISTS. Every earnings label we had was thin or wrong:
    earnings_dates.json      92 names
    earn_dates_large.json    20 names
    earn_events.json        153 events
    filings.json          1,221 names, stale for ~122, and GOOG absent
Part 2 of the RAMP panel came back with 18 of 47 cases unlabelled, including
GOOG, GOOGL, SNOW, ARM and CRM - names that obviously report. The "unscheduled"
label was a coverage gap masquerading as a finding.

NOT A PAGINATION PROBLEM. An earlier note blamed the ~1,000-row cap on
filings.recent. Probed 2026-10-31: GOOG's recent block holds 1,001 rows back to
2023-07-28 and contains 13 item-2.02 filings. `recent` is plenty for a 2026
calendar, so this makes ONE request per name. files[] is only needed for
history before ~2023 on the heaviest filers, which this does not need.

ACCEPTANCE TIME IS COLLECTED, NOT JUST THE DATE. Dating the reaction session
off the filing date alone put the outcome one session early once already. SEC
acceptanceDateTime in ET decides it: >= 16:00 means the release landed after
the close, so the filing date's own session is still PRE-release.

ETFs fall out for free - LABU and friends file no 8-K 2.02, so the four
leveraged-ETF cases that polluted part 2 cannot enter a sample drawn from here.

Writes data/earn_cal.json, incremental:
    {sym: {"cik": int, "ev": [[filingDate, acceptanceDateTime], ...]}}
or {sym: {"err": "..."}} for names that failed.

Usage:  python3.12 study/spoor/earn_cal.py [limit]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys, time
from collections import defaultdict
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get, tickers_by_cik

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
F = D / "earn_cal.json"
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 0


def main():
    uni = sorted(json.loads((H / "broad_daily.json").read_text()))
    cache = json.loads(F.read_text()) if F.exists() else {}
    tk = tickers_by_cik()
    cik = {}
    for c, ts in tk.items():
        for t in ts:
            cik.setdefault(t, c)
    todo = [s for s in uni if s not in cache and s in cik]
    nocik = [s for s in uni if s not in cache and s not in cik]
    if LIMIT:
        todo = todo[:LIMIT]
    print(f"universe {len(uni)} | cached {len(cache)} | to fetch {len(todo)} | "
          f"no CIK {len(nocik)}", flush=True)
    for i, s in enumerate(todo, 1):
        try:
            d = json.loads(_get(
                f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
        except Exception as e:
            cache[s] = {"err": type(e).__name__}
            continue
        r = d.get("filings", {}).get("recent", {})
        fm = r.get("form", [])
        it = r.get("items", []) or [""] * len(fm)
        dt = r.get("filingDate", [])
        ac = r.get("acceptanceDateTime", []) or [""] * len(fm)
        ev = [[dt[j], ac[j] or ""] for j in range(len(fm))
              if str(fm[j]).startswith("8-K") and "2.02" in str(it[j] or "")]
        cache[s] = {"cik": cik[s], "ev": sorted(ev)}
        time.sleep(0.12)
        if i % 200 == 0:
            F.write_text(json.dumps(cache))
            print(f"  {i}/{len(todo)}", flush=True)
    F.write_text(json.dumps(cache))
    ok = [s for s, v in cache.items() if isinstance(v, dict) and v.get("ev")]
    print(f"\nwrote {F.name}: {len(cache)} names, {len(ok)} with 2.02 history")


if __name__ == "__main__":
    main()
