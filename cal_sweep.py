"""Keep data/earn_cal.json current, oldest-stamped names first, on a time budget.

WHY. The calendar is the input the forward watchlist is built from, and it was
stale for 2,665 of 2,788 names on 2026-11-10 - `fetched` unset, histories ending
in August. RIOT's last stored 8-K was 2026-08-10, so it projected to 2026-11-09
and would have taken a subscription slot for an event that had already passed.
Same defect as the one refresh_cal.py fixed for the clean set
([[earnings-calendar-sec]]): absence is only evidence when the fetch postdates
the anchor.

refresh_cal.py does this for a HARDCODED list (the clean-set names) and takes no
argument, so it cannot serve a rolling watchlist. This walks the whole calendar
instead, oldest stamp first, and stops when the budget runs out. A few minutes a
day converges in a week and then only touches what has gone stale.

NEVER SHRINK - copied from refresh_cal.py: an entry is replaced only when the
new fetch returns at least as many events as the old one, so a truncated
response cannot destroy stored history. The `fetched` stamp is written either
way, because we did ask.

PRIORITY. The budget goes to names that could actually qualify for the forward
watchlist - last close in the $3-30 cheap band - because those are the only ones
whose projected date is ever read. Everything else is swept only once the band is
current. Without this, convergence over 2,788 names takes about an hour of EDGAR
time; with it, the names that matter are current on day one.

Usage:  python3.12 study/spoor/cal_sweep.py [--budget 300] [--max 400]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import datetime as _dt, json, pathlib, sys, time

TODAY = _dt.date.today().isoformat()
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get, tickers_by_cik

H = pathlib.Path(SPOOR_HOME)
F = H / "data/earn_cal.json"

def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default

def main():
    budget = arg("--budget", 300)        # seconds of wall clock
    cap    = arg("--max", 400)           # names, whichever binds first
    cache  = json.loads(F.read_text())

    # in-band names first, then oldest stamp. "" (never fetched) sorts first.
    try:
        daily = json.loads((H / "broad_daily.json").read_text())
    except Exception:
        daily = {}
    def inband(s):
        ser = daily.get(s)
        if not ser: return False
        try: return 3.0 <= float(ser[max(ser)]) <= 30.0
        except Exception: return False
    band = {s for s in cache if inband(s)}
    print("  %d of them priced $3-30 - swept first" % len(band), flush=True)
    order = sorted(cache, key=lambda s: (s not in band, (cache[s] or {}).get("fetched") or ""))
    todo  = order[:cap]
    nostamp = sum(1 for s in cache if not (cache[s] or {}).get("fetched"))
    print("  %d names in the calendar, %d never stamped" % (len(cache), nostamp), flush=True)
    print("  sweeping %d, budget %ds" % (len(todo), budget), flush=True)

    tk = tickers_by_cik(); cik = {}
    for c, ts in tk.items():
        for t in ts: cik.setdefault(t, c)

    t0 = time.time(); grew = same = fail = 0; done = 0
    for i, s in enumerate(todo, 1):
        if time.time() - t0 > budget:
            print("    budget reached after %d names" % done, flush=True); break
        done = i
        if s not in cik: fail += 1; continue
        try:
            d = json.loads(_get("https://data.sec.gov/submissions/CIK%010d.json" % cik[s]))
        except Exception as e:
            print("    %s fetch failed (%s)" % (s, type(e).__name__), flush=True); fail += 1; continue
        r  = d.get("filings", {}).get("recent", {})
        fm = r.get("form", []); it = r.get("items", []) or [""] * len(fm)
        dt = r.get("filingDate", []); ac = r.get("acceptanceDateTime", []) or [""] * len(fm)
        ev = sorted([dt[j], ac[j] or ""] for j in range(len(fm))
                    if str(fm[j]).startswith("8-K") and "2.02" in str(it[j] or ""))
        old = (cache.get(s) or {}).get("ev") or []
        if len(ev) >= len(old):
            cache[s] = {"cik": cik[s], "ev": ev, "fetched": TODAY}
            if len(ev) > len(old): grew += 1
            else: same += 1
        else:
            print("    %s returned FEWER events (%d < %d) - keeping the old entry"
                  % (s, len(ev), len(old)), flush=True); same += 1
            cache[s]["fetched"] = TODAY
        time.sleep(0.12)
        if i % 50 == 0: print("    %d/%d  %.0fs" % (i, len(todo), time.time() - t0), flush=True)

    F.write_text(json.dumps(cache))
    left = sum(1 for s in cache if ((cache[s] or {}).get("fetched") or "") < TODAY)
    print("  grew %d | unchanged %d | failed %d | %d still stale" % (grew, same, fail, left))

if __name__ == "__main__":
    main()
