"""Fill mcap.json from SEC shares outstanding x latest close.

WHY THIS EXISTS. universe_band.json (the deployable $1-100B + vol20>=2000 set,
433 names) was built FROM mcap.json, but 185 of its members have NO mcap entry
- AAL, ADM, AEP, AFL, AIG, AGNC, ALB. Six scripts in this theme READ mcap.json
and none WRITES it, so it had drifted out of sync with no way to regenerate.
That, not price history, is what caps every test in the theme at 153 names.

METHOD. The SEC xbrl FRAMES endpoint returns one concept for EVERY filer in a
period in a single request, so this is ~3 requests total rather than 185:

    dei/EntityCommonStockSharesOutstanding  - the cover-page share count
    us-gaap/CommonStockSharesOutstanding    - fallback

Market cap = shares x latest close from broad_daily.json. That is a CURRENT
cap; the point-in-time adjustment in hist_cases_multi.py walks it back with
close(t)/close(latest), which is exactly how the existing entries are used.

STAGING, NOT MERGING. Writes mcap_fill_staging.json and prints what it WOULD
add. Run with --merge to apply, which only ADDS missing names and never
overwrites an existing value - the existing entries are what every prior result
in this theme was computed against.

Usage: python3.12 fill_mcap.py [--merge]
"""
import json, pathlib, sys
from ma_events_big import _get

H = pathlib.Path(__file__).parent
MC = H / "mcap.json"
STAGE = H / "mcap_fill_staging.json"
# instant-measure frames are quarter-INSTANT (I suffix). Try recent first.
PERIODS = ["CY2026Q3I", "CY2026Q2I", "CY2026Q1I", "CY2025Q4I", "CY2025Q3I"]
CONCEPTS = [("dei", "EntityCommonStockSharesOutstanding"),
            ("us-gaap", "CommonStockSharesOutstanding")]

def main():
    mc = json.loads(MC.read_text())
    band = set(json.loads((H / "universe_band.json").read_text()))
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    bd = json.loads((H / "broad_daily.json").read_text())
    want = sorted(s for s in band
                  if s in cal and cal[s].get("ev") and s not in mc)
    print("  mcap.json has %d names; %d band names with earnings lack a cap"
          % (len(mc), len(want)))

    t2c = {}
    raw = json.loads(_get("https://www.sec.gov/files/company_tickers.json"))
    for row in raw.values(): t2c.setdefault(row["ticker"], int(row["cik_str"]))
    need = {s: t2c[s] for s in want if s in t2c}
    print("  resolved to a CIK: %d of %d  (missing: %s)"
          % (len(need), len(want), ",".join(s for s in want if s not in t2c)[:80]))

    shares = {}
    for ns, concept in CONCEPTS:
        for per in PERIODS:
            left = {s: c for s, c in need.items() if s not in shares}
            if not left: break
            url = ("https://data.sec.gov/api/xbrl/frames/%s/%s/shares/%s.json"
                   % (ns, concept, per))
            try:
                d = json.loads(_get(url))
            except Exception as e:
                print("    %s %s -> %s" % (concept, per, type(e).__name__)); continue
            bycik = {}
            for r in d.get("data", []):
                v = r.get("val")
                if v and v > 0: bycik[int(r["cik"])] = float(v)
            got = 0
            for s, c in left.items():
                if c in bycik: shares[s] = bycik[c]; got += 1
            print("    %-36s %-10s %5d filers, +%d names (total %d)"
                  % (concept, per, len(bycik), got, len(shares)))

    def last_close(s):
        ser = bd.get(s)
        if not ser: return None
        d = max(ser); v = ser[d]
        return float(v[0]) if isinstance(v, list) else float(v)

    add, noprice, odd = {}, [], []
    for s, sh in shares.items():
        px = last_close(s)
        if px is None: noprice.append(s); continue
        cap = sh * px
        # sanity: a $1-100B band member landing outside $0.1B-$5T is a bad
        # share count (unit errors and thousands-vs-units are common in XBRL)
        if not (1e8 <= cap <= 5e12): odd.append((s, cap/1e9)); continue
        add[s] = cap
    print()
    print("  WOULD ADD %d names   no price %d   rejected as implausible %d"
          % (len(add), len(noprice), len(odd)))
    if odd: print("    implausible: %s" % ", ".join("%s $%.1fB" % x for x in odd[:8]))
    inb = {s: v for s, v in add.items() if 1e9 <= v <= 100e9}
    print("  of those, INSIDE $1-100B: %d  -> test universe 153 -> ~%d names"
          % (len(inb), 153 + len(inb)))
    print()
    print("  %-8s %12s   %-8s %12s   %-8s %12s" % ("sym","cap $B","sym","cap $B","sym","cap $B"))
    it = sorted(inb.items())
    for i in range(0, min(len(it), 24), 3):
        row = it[i:i+3]
        print("  " + "   ".join("%-8s %12.1f" % (s, v/1e9) for s, v in row))
    STAGE.write_text(json.dumps(add, indent=1, sort_keys=True))
    print("\n  staged -> %s  (NOT merged)" % STAGE.name)
    if "--merge" in sys.argv:
        merged = dict(mc)
        n = 0
        for s, v in add.items():
            if s not in merged: merged[s] = v; n += 1   # never overwrite
        MC.write_text(json.dumps(merged, indent=1, sort_keys=True))
        print("  MERGED: mcap.json %d -> %d names (+%d, 0 overwritten)"
              % (len(mc), len(merged), n))

main()
