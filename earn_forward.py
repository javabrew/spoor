"""CONFIRMED forward earnings dates from tastytrade market-metrics.

WHY THIS EXISTS. `data/earn_cal.json` holds only FILED 8-K item 2.02 events,
which are all HISTORICAL. roll_watch.py therefore PROJECTED the next anchor by
adding a 91-day cycle to the last filing. Checked against confirmed dates on
2026-11-14, that projection was right for 3 of 17 names and wrong by -14 to +8
days for the rest:

    FN   confirmed 2026-11-02, projected 11-16   -14  already reported
    CAH            2026-11-05            11-17   -12  already reported
    FLO            2026-11-12            11-19    -7  already reported, and it
                                                      was ON the watchlist
    VEEV           2026-12-03            11-25    +8
    BOX            2026-12-01            11-24    +7
    OKTA           2026-12-01            11-25    +6

A WRONG ANCHOR DOES NOT DROP A CASE, IT CORRUPTS IT. The anchor IS the label:
pre-anchor flow becomes post-anchor flow, and the outcome attaches to the wrong
session. Every clause in FROZEN_dormant_long.md is dated relative to it. This
would have spoiled most of the November cohort.

The same endpoint also returns market_cap, liquidity_rank and an implied-vol
index rank, so it can replace the SEC market-cap fill as well.

Writes data/earn_forward.json:
    {SYM: {"date": "YYYY-MM-DD", "estimated": bool, "tod": "BTO|AMC|None",
           "quarter_end": "YYYY-MM-DD", "mcap": float, "updated": "..."}}

Usage: python3.12 earn_forward.py [--all]      default: the roll_watch universe
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, json, pathlib, sys, time
sys.path.insert(0, SECRETS_DIR)
import secrets_local as S
from tastytrade import Session
from tastytrade.metrics import get_market_metrics

H = pathlib.Path(__file__).parent
OUT = H / "data" / "earn_forward.json"
CHUNK = 90          # the endpoint takes a symbol list; keep batches modest

def universe():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    if "--all" in sys.argv:
        return sorted(cal)
    mc = json.loads((H / "mcap.json").read_text())
    import csv, statistics as st
    from collections import defaultdict
    V = defaultdict(list)
    for r in csv.DictReader((H / "scan_log.csv").open()):
        try: V[r["sym"]].append(float(r["vol20"]))
        except Exception: pass
    vol = {s: st.median(v) for s, v in V.items()}
    # deliberately WIDER than roll_watch's gates: a confirmed date is cheap and
    # the gates move. Only the mega-cap block is applied, and not even that.
    return sorted(s for s in cal
                  if mc.get(s) and 1e9 <= mc[s] < 150e9
                  and vol.get(s, 0) >= 100)

async def main():
    syms = universe()
    print("  fetching confirmed earnings dates for %d symbols" % len(syms), flush=True)
    sess = Session(S.CLIENT_SECRET, S.REFRESH_TOKEN)
    out, miss, noearn = {}, [], 0
    for i in range(0, len(syms), CHUNK):
        batch = syms[i:i+CHUNK]
        try:
            recs = await get_market_metrics(sess, batch)
        except Exception as e:
            print("    batch %d-%d FAILED %s: %s" % (i, i+len(batch), type(e).__name__, e), flush=True)
            miss += batch; continue
        got = {r.symbol for r in recs}
        miss += [s for s in batch if s not in got]
        for r in recs:
            d = r.model_dump()
            e = d.get("earnings") or {}
            dt = e.get("expected_report_date")
            if not dt: noearn += 1; continue
            out[r.symbol] = {
                "date": dt.isoformat() if hasattr(dt, "isoformat") else str(dt),
                "estimated": bool(e.get("estimated")),
                "tod": e.get("time_of_day"),
                "quarter_end": (e.get("quarter_end_date").isoformat()
                                if e.get("quarter_end_date") else None),
                "mcap": float(d["market_cap"]) if d.get("market_cap") else None,
                "liq_rank": float(d["liquidity_rank"]) if d.get("liquidity_rank") else None,
                "updated": str(e.get("updated_at") or ""),
            }
        print("    %d/%d  %d dated, %d no earnings block, %d unmatched"
              % (min(i+CHUNK, len(syms)), len(syms), len(out), noearn, len(miss)), flush=True)
        time.sleep(0.4)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True))
    conf = sum(1 for v in out.values() if not v["estimated"])
    print()
    print("  WROTE %s: %d symbols" % (OUT.name, len(out)))
    print("    confirmed (estimated=False): %d | estimated: %d" % (conf, len(out)-conf))
    print("    no earnings block: %d | unmatched by the endpoint: %d" % (noearn, len(miss)))
    from collections import Counter
    import datetime as _dt
    today = _dt.date.today()
    fut = Counter()
    for v in out.values():
        try: dd = _dt.date.fromisoformat(v["date"])
        except Exception: continue
        if dd >= today: fut[v["date"][:7]] += 1
    print("    upcoming by month: %s" % dict(sorted(fut.items())))

if __name__ == "__main__":
    asyncio.run(main())
