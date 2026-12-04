"""OCC open interest as a FREE, NO-AUTH arbiter for the dxFeed OI field.

WHY THIS EXISTS. On 2026-11-14 the daily OI field was found to fail its own
arithmetic on 7.7% of contract-sessions (|dOI| > that session's volume, which is
impossible). Two explanations were live: dxFeed invents numbers, or the update
arrives late. OCC settles it - OCC is the CLEARING HOUSE, so its open interest is
the definitive figure, not a vendor's copy.

THE ENDPOINT, verified working 2026-11-14:
    https://marketdata.theocc.com/series-search?symbolType=U&symbol=DOV
  * symbolType=U is the ONLY value that works. E/O/I/A/C/S all return
    "Invalid Symbol Type."
  * free, no key, no auth, ~0.4s per symbol
  * returns EVERY listed series for the underlying: expiry, strike, call OI, put OI
  * PARSING TRAP: the C/P markers are separate whitespace fields, so a naive
    awk $8 returns the literal "P". Layout is
        SYM  year  month  day  strike_int  strike_dec  C  P  callOI  putOI  limit
    and strike = strike_int + strike_dec/1000.

ITS ONE LIMITATION: CURRENT SNAPSHOT ONLY. reportDate, report_date, asOfDate and
date are all silently ignored - they return today's figures. So OCC cannot audit a
past session directly. What it CAN do is validate the LEVEL a dxFeed series arrives
at, provided the contract has not expired.

THE RESULT THAT MATTERS, 77 questionable cells, date-aligned to dxFeed's 2026-11-13
observation against OCC on 2026-11-14:

    questionable cells   n= 24  median abs diff 2 contracts  median relative 1.1%
    CONTROL, same names  n=311  median abs diff 5 contracts  median relative 1.8%

The questionable cells match the clearing house BETTER than the controls. The
offenders match exactly - INSM C110, whose dOI of +769 on a volume of 648 is
arithmetically impossible, reads 4,910 in both sources.

CONCLUSION: the dxFeed OI LEVEL is correct. The defect is a one-session TIMING
displacement, nothing is fabricated, and no second vendor or running OI is needed.
The consequence for the spec is that per-session differencing is unsafe while the
level is not - see FROZEN_dormant_long.md AMENDMENT 6.

Usage:  python3.12 occ_check.py SYM [SYM ...]      -> prints every series
        python3.12 occ_check.py --snapshot SYM ...  -> writes OCC_oi_snapshot_<date>.json
"""
import json, sys, time, urllib.request
from datetime import date

def fetch(sym, timeout=30):
    req = urllib.request.Request(
        "https://marketdata.theocc.com/series-search?symbolType=U&symbol=%s" % sym,
        headers={"User-Agent": "research/1.0"})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("latin-1")

def parse(txt, sym):
    """-> {(expiry, 'strike', 'C'|'P'): open_interest}"""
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

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    snap = "--snapshot" in sys.argv
    if not args:
        print(__doc__); return
    all_ = {}
    for s in args:
        try:
            d = parse(fetch(s), s)
        except Exception as e:
            print("  %-6s FAILED %s" % (s, str(e)[:60])); continue
        all_[s] = d
        print("  %-6s %5d series" % (s, len(d)))
        if not snap:
            for (e, k, sd) in sorted(d):
                print("    %s %-9s %s  OI %.0f" % (e, k, sd, d[(e, k, sd)]))
        time.sleep(0.4)
    if snap:
        fn = "OCC_oi_snapshot_%s.json" % date.today().isoformat().replace("-", "")
        json.dump({s: {"|".join(k): v for k, v in d.items()} for s, d in all_.items()},
                  open(fn, "w"))
        print("  -> %s" % fn)

if __name__ == "__main__":
    main()
