"""Define and DRAW the fresh November playground - cases never read by anyone.

WHY NOW. Order-level history cannot be collected backward: dxFeed TimeAndSale
serves ~4 days and IB reqHistoricalTicks dies with the CONTRACT. The frozen spec
reads contracts at median 23 DTE, so for an anchor in the first week of November
that is the 2026-11-20 monthly - which expires FRIDAY. After that these cases are
permanently unreadable at order level.

WHY IT EXISTS AT ALL. SEALED_DO_NOT_SCORE.md says the calendar window is
exhausted and draw_scheduled.py returns 0 fresh UP10. That was TRUE for OCTOBER
when written on 2026-11-08 - every one of the 274 drawn cases has an anchor
between 2026-10-14 and 2026-10-30. Two weeks of earnings season have landed since
and none of it has been drawn.

THE DRAW IS RANDOM AND SEEDED, NOT OUTCOME-SELECTED. Taking the big movers would
rebuild TEST156: a pool chosen on the outcome, which then cannot measure a lift
against a base rate. The seed is recorded in the output so the draw is auditable.

BLIND / SEALED, the project's existing convention: the _blind file carries NO
gap, so the tape can be pulled and read without seeing outcomes. The _sealed file
carries them and is not opened until a spec is frozen.

Usage: python3.12 fresh_nov_draw.py [n] [seed]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
N    = int(sys.argv[1]) if len(sys.argv) > 1 else 10
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 161116
LO, HI = 1e9, 100e9
# anchors in the first week of November: these are the cases whose ~23-DTE
# contracts are the 2026-11-20 monthly. Later anchors sit on December expiries
# and are NOT urgent, so they are deliberately excluded from this draw.
EV_LO, EV_HI = date(2026, 11, 1), date(2026, 11, 6)

cal   = json.loads((H / "data" / "earn_cal.json").read_text())
mcap  = json.loads((H / "mcap.json").read_text())
daily = json.loads((H / "broad_daily.json").read_text())
drawn = {r["sym"] for r in csv.DictReader((H / "playground_orders.csv").open())}

def anchor_from(ev, acc, sess):
    """Same derivation as tns_cases.py: >=16:00 ET filing -> next session."""
    if acc:
        try:
            t = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            a = t.date() + timedelta(days=1) if t.hour >= 16 else t.date()
        except Exception:
            a = ev + timedelta(days=1)
    else:
        a = ev + timedelta(days=1)
    while a.weekday() >= 5: a += timedelta(days=1)
    nxt = [d for d in sess if d >= a.isoformat()]
    return nxt[0] if nxt else a.isoformat()

def close(s, d):
    v = daily.get(s, {}).get(d)
    return float(v[0]) if isinstance(v, list) else (float(v) if v is not None else None)

pool = []
for sym, rec in cal.items():
    if sym in drawn:                      continue   # by SYMBOL - conservative
    cap = mcap.get(sym)
    if not cap or not (LO <= cap <= HI):  continue
    ser = daily.get(sym)
    if not ser:                           continue
    sess = sorted(ser)
    for e in (rec.get("ev") or []):
        if not e or not e[0]: continue
        try: ev = date.fromisoformat(e[0])
        except Exception: continue
        if not (EV_LO <= ev <= EV_HI): continue
        a = anchor_from(ev, e[1] if len(e) > 1 else "", sess)
        if a not in sess: continue
        i = sess.index(a)
        if i < 9: continue                 # need the pre-anchor window on file
        spans = sess[i - 8:i]              # 8 pre-anchor sessions
        c0, c1 = close(sym, sess[i - 1]), close(sym, a)
        if not c0 or not c1: continue
        pool.append({"sym": sym, "anchor": a, "ev_date": e[0], "spans": spans,
                     "spot_prev": round(c0, 2), "cap": cap,
                     "gap": round(100 * (c1 / c0 - 1), 2)})

pool.sort(key=lambda r: (r["sym"], r["anchor"]))
rnd = random.Random(SEED)
# SHUFFLE, DO NOT SORT. A 20+ hour pull WILL be interrupted, and the cases
# completed by then must still be a random sample. Processing in alphabetical or
# date order would leave an alphabetically/temporally biased subset on disk -
# the same kind of quiet selection that produced TEST156.
pick = rnd.sample(pool, min(N, len(pool)))

hdr = {"drawn_utc": datetime.now(ET).isoformat(), "seed": SEED,
       "pool_size": len(pool), "n": len(pick),
       "event_window": [EV_LO.isoformat(), EV_HI.isoformat()],
       "note": "random seeded draw, NOT outcome-selected"}
blind  = [{k: v for k, v in r.items() if k != "gap"} for r in pick]
(H / "FRESHNOV_blind.json").write_text(json.dumps({"_": hdr, "cases": blind}, indent=1))
(H / "FRESHNOV_sealed.json").write_text(json.dumps({"_": hdr, "cases": pick}, indent=1))

print("  eligible pool: %d undrawn cases, anchors from events %s..%s"
      % (len(pool), EV_LO, EV_HI))
print("  drew %d with seed %d" % (len(pick), SEED))
print("  -> FRESHNOV_blind.json (no gaps)  /  FRESHNOV_sealed.json (gaps)")
print("  ORDER IS SHUFFLED - any prefix of it is a valid random sample.")
print("\n  THE DRAW (blind view - no outcomes, first 12):")
print("    %-7s %-12s %-12s %9s  %s" % ("sym", "anchor", "ev_date", "spot_prev", "spans"))
for r in blind[:12]:
    print("    %-7s %-12s %-12s %9.2f  %s..%s"
          % (r["sym"], r["anchor"], r["ev_date"], r["spot_prev"],
             r["spans"][0], r["spans"][-1]))
