"""WHAT HAVE WE ALREADY COLLECTED? One manifest, so nothing is pulled twice.

The user, 2026-11-01: "Important to organize/mark the data we already
collected, so we don't collect multiple times."

Overdue. There are now ~20 panel files with inconsistent schemas, several
superseded, and two cases tonight where their contents had to be reverse
engineered - once wrongly. This inventories every CSV: what it holds, which
(symbol, anchor) cases it covers, the interval, and crucially WHICH OF THE
VALUABLE FIELDS ARE PRESENT, since the older panels discarded bid_volume,
ask_volume, imp_volatility and open_interest.

Writes data_registry.json - a per-file record plus a key index so a collector
can ask "do I already have (SYM, ANCHOR) at this interval with signed volume?"

Usage:  python3.12 study/spoor/data_registry.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
VALUE = ["bid_volume", "ask_volume", "iv", "imp_volatility", "open_interest", "vwap"]


def interval_of(cols, sample):
    if "ts" not in cols:
        return "1d"
    ts = [r.get("ts") for r in sample if r.get("ts")]
    if len(ts) < 3:
        return "intraday?"
    secs = sorted({t[11:19] for t in ts})
    mins = sorted({int(t[14:16]) for t in ts if len(t) > 16})
    if len(mins) > 20:
        return "1m"
    if mins and all(m % 5 == 0 for m in mins):
        return "5m" if len(mins) > 4 else "1h"
    return "intraday"


out = {}
for p in sorted(H.glob("*.csv")):
    try:
        with p.open() as f:
            rd = csv.DictReader(f)
            cols = rd.fieldnames or []
            n = 0
            keys = set()
            dates = set()
            sides = set()
            sample = []
            nonnull = defaultdict(int)
            for r in rd:
                n += 1
                if n <= 400:
                    sample.append(r)
                sym = r.get("sym")
                anc = r.get("anchor") or r.get("event_date")
                if sym and anc:
                    keys.add(f"{sym}|{anc}")
                d = r.get("date")
                if d:
                    dates.add(d)
                sd = r.get("side")
                if sd:
                    sides.add(sd)
                for v in VALUE:
                    if r.get(v) not in (None, "", "0", "0.0"):
                        nonnull[v] += 1
    except Exception as e:
        out[p.name] = {"error": type(e).__name__}
        continue
    out[p.name] = dict(
        rows=n, mb=round(p.stat().st_size / 1e6, 1),
        interval=interval_of(cols, sample),
        cases=len(keys),
        dates=(min(dates) + ".." + max(dates)) if dates else None,
        sides="".join(sorted(sides)) or "?",
        has=[v for v in VALUE if nonnull.get(v, 0) > n * 0.2],
        keys=sorted(keys),
    )

(H / "data_registry.json").write_text(json.dumps(out, indent=0))

print(f"  {'file':<30}{'rows':>9}{'MB':>7}{'int':>6}{'cases':>7}"
      f"{'sd':>4}  {'dates':<24}{'valuable fields'}")
print("  " + "-" * 118)
for k, v in sorted(out.items(), key=lambda kv: -(kv[1].get("rows") or 0)):
    if "error" in v:
        print(f"  {k:<30}  ERROR {v['error']}")
        continue
    print(f"  {k:<30}{v['rows']:>9,}{v['mb']:>7.1f}{v['interval']:>6}"
          f"{v['cases']:>7}{v['sides']:>4}  {str(v['dates'] or '-'):<24}"
          f"{','.join(v['has']) or 'NONE - close/vol/OI only'}")

sig = [k for k, v in out.items()
       if "error" not in v and "bid_volume" in (v.get("has") or [])]
allk = set()
for k, v in out.items():
    if "error" not in v:
        allk |= set(v.get("keys") or [])
print(f"\n  {len(out)} files, {len(allk):,} distinct (symbol, anchor) cases total")
print(f"  files WITH signed volume (bid/ask): {', '.join(sig) if sig else 'none'}")
sk = set()
for k in sig:
    sk |= set(out[k]["keys"])
print(f"  cases with signed volume: {len(sk):,} of {len(allk):,}"
      f"  -> {len(allk)-len(sk):,} would need re-collection to get it")
print(f"\n  wrote data_registry.json")


# ---- importable guard, so collectors stop duplicating work -----------------
def have(sym, anchor, needs=("bid_volume",), interval=None, _cache={}):
    """True if (sym, anchor) is already stored with the fields `needs`.

    Call this BEFORE collecting. 2,734 of 3,262 stored cases lack signed
    volume, so "we have that name" is not the same as "we have what we need" -
    which is exactly how work got repeated tonight.
    """
    if not _cache:
        reg = json.loads((H / "data_registry.json").read_text())
        for fn, v in reg.items():
            if "error" in v:
                continue
            for k in v.get("keys") or []:
                _cache.setdefault(k, []).append(
                    (fn, v.get("interval"), set(v.get("has") or [])))
    for fn, iv, has in _cache.get(f"{sym}|{anchor}", []):
        if interval and iv != interval:
            continue
        if set(needs) <= has:
            return True
    return False
