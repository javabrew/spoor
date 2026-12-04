"""DAILY OCC OPEN-INTEREST SNAPSHOT. The only unambiguous OI series we can build.

WHY THIS EXISTS, and why the obvious alternatives failed.

dxFeed's daily candle carries an `open_interest` field, and WHICH CLOSE IT REFERS TO
IS NOT CONSISTENT. Measured 2026-11-14 on 8,696 contract-sessions by asking which
differencing convention satisfies |dOI| <= volume (arithmetic, not an assumption):

    both conventions OK        69.8%
    only OI(d+1)-OI(d)         23.5%
    only OI(d)-OI(d-1)          6.3%   <- our global rule is WRONG for these
    NEITHER                     0.4%

Two mechanisms were proposed and BOTH ARE WRONG:
  1. "the vendor publishes one session late"  - refuted: the level is correct, OCC
     agrees to a median of 2 contracts on exactly the suspect cells (occ_check.py).
  2. "our append-only file froze a provisional value" - refuted: re-fetching every
     settled candle moved 136 of 11,476 rows and left the ambiguity at 6.7% vs 6.9%
     (oi_refetch.py).
The ambiguity is a property of the field. It cannot be differenced safely.

WHAT MAKES THIS CLEAN. OCC is the CLEARING HOUSE - its figure is definitive, not a
vendor copy - and series-search returns a SNAPSHOT AT READ TIME. We choose the read
time and record it, so there is no convention to infer: consecutive snapshots taken
at the same hour differ by exactly one session's settlement. dOI becomes a difference
between two things we timestamped ourselves.

It also returns EVERY listed series for an underlying, not only contracts we thought
to subscribe to - so it cannot miss the strike that mattered.

ENDPOINT NOTES (see occ_check.py for the parser):
  * symbolType=U is the ONLY accepted value
  * free, unauthenticated, ~0.4s per underlying
  * CURRENT SNAPSHOT ONLY. reportDate/report_date/asOfDate/date are silently ignored,
    so THIS CANNOT BE BACKFILLED. Every day not collected is lost permanently, which
    is the same constraint as the tape and the reason this belongs on the schedule.

Appends one row per (snapshot, underlying, expiry, strike, side). Never rewritten.

Usage:  python3.12 occ_daily.py                 # the forward watchlist
        python3.12 occ_daily.py AAPL MSFT ...   # explicit symbols
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, re, sys, time
from datetime import datetime, timezone
import urllib.request

H = pathlib.Path(SPOOR_HOME)
OUT = H / "OCC_oi_perday.csv"
WATCH = H / "WATCH_forward.txt"
COLS = ["snapshot_utc", "under", "expiry", "strike", "side", "open_interest"]

def fetch(sym, timeout=30):
    req = urllib.request.Request(
        "https://marketdata.theocc.com/series-search?symbolType=U&symbol=%s" % sym,
        headers={"User-Agent": "research/1.0"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("latin-1")

def parse(txt, sym):
    out = {}
    for ln in txt.splitlines():
        if not ln.startswith(sym):
            continue
        p = ln.split()
        if len(p) < 6:
            continue
        try:
            y, m, d = int(p[1]), int(p[2]), int(p[3])
            ki, kd = int(p[4]), int(p[5])
        except ValueError:
            continue
        rest = p[6:]
        marks = [x for x in rest if x in ("C", "P")]
        try:
            nums = [float(x) for x in rest if x not in ("C", "P")]
        except ValueError:
            continue
        exp = "%04d-%02d-%02d" % (y, m, d)
        k = "%.2f" % (ki + kd / 1000.0)
        if len(marks) == 2 and len(nums) >= 2:
            out[(exp, k, "C")] = nums[0]
            out[(exp, k, "P")] = nums[1]
        elif len(marks) == 1 and nums:
            out[(exp, k, marks[0])] = nums[0]
    return out

def watchlist():
    """Underlyings from the forward option watchlist.

    FORMAT: one line per name, `SYM   # <free-text annotation>`, after a block of
    `#` comment lines. Take the FIRST TOKEN of each line, before any `#`. An earlier
    version split the whole file on whitespace and harvested '46B', '20715' and
    '7s' out of the annotations - 97 'symbols', none of them real.
    """
    if not WATCH.exists():
        return []
    syms = []
    for ln in WATCH.read_text().splitlines():
        ln = ln.split("#", 1)[0].strip()
        if not ln:
            continue
        s = ln.split()[0].upper()
        if re.fullmatch(r"[A-Z][A-Z0-9]{0,5}", s):
            syms.append(s)
    return sorted(set(syms))

def main():
    syms = [a for a in sys.argv[1:] if not a.startswith("-")] or watchlist()
    if not syms:
        print("  no symbols (WATCH_forward.txt missing or empty)"); return
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    newf = not OUT.exists()
    fh = OUT.open("a", newline=""); w = csv.writer(fh)
    if newf: w.writerow(COLS)
    print("  %s  %d underlyings" % (stamp, len(syms)), flush=True)
    tot = ok = 0
    for i, s in enumerate(syms, 1):
        try:
            d = parse(fetch(s), s)
        except Exception as e:
            print("    %-6s FAILED %s" % (s, str(e)[:50]), flush=True); continue
        for (e, k, sd) in sorted(d):
            w.writerow([stamp, s, e, k, sd, d[(e, k, sd)]]); tot += 1
        ok += bool(d)
        fh.flush()
        if i % 10 == 0 or i == len(syms):
            print("    %d/%d  %d series written" % (i, len(syms), tot), flush=True)
        time.sleep(0.4)
    fh.close()
    print("  %d of %d underlyings returned data, %d rows -> %s"
          % (ok, len(syms), tot, OUT.name))

if __name__ == "__main__":
    main()
