"""Fill mcap.json for named symbols OUTSIDE universe_band.

fill_mcap.py only considers band members, so the 7 names appearing in the
sealed scheduled pool but not in the band (ALGN, GEV, IBM, ISRG, NOW, TXN, VRT)
can never be filled by it. Their absence was silently excluding them from a
"< $100B" screen - which is a DIFFERENT thing from failing it, and it removed
VRT (+16.5%, an UP10 case) and ALGN from the test set.

Same method as fill_mcap.py: SEC xbrl FRAMES, shares x latest close. Writes
staging; --merge only ADDS, never overwrites.

Usage: python3.12 fill_mcap_seven.py SYM [SYM ...] [--merge]
"""
import json, pathlib, sys
from ma_events_big import _get

H = pathlib.Path(__file__).parent
MC = H / "mcap.json"
PERIODS = ["CY2026Q3I", "CY2026Q2I", "CY2026Q1I", "CY2025Q4I", "CY2025Q3I"]
CONCEPTS = [("dei", "EntityCommonStockSharesOutstanding"),
            ("us-gaap", "CommonStockSharesOutstanding")]

def main():
    want = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not want:
        raise SystemExit("give at least one symbol")
    mc = json.loads(MC.read_text())
    bd = json.loads((H / "broad_daily.json").read_text())
    t2c = {}
    for row in json.loads(_get("https://www.sec.gov/files/company_tickers.json")).values():
        t2c.setdefault(row["ticker"], int(row["cik_str"]))
    need = {s: t2c[s] for s in want if s in t2c}
    print("  asked %d, resolved to a CIK %d (missing %s)"
          % (len(want), len(need), ",".join(s for s in want if s not in t2c) or "-"))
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
            got = [s for s, c in left.items() if c in bycik]
            for s in got: shares[s] = bycik[need[s]]
            print("    %-36s %-10s +%d %s" % (concept, per, len(got), ",".join(got)))
    def last_close(s):
        ser = bd.get(s)
        if not ser: return None
        d = max(ser); v = ser[d]
        return float(v[0]) if isinstance(v, list) else float(v)
    add, bad = {}, []
    for s, sh in shares.items():
        px = last_close(s)
        if px is None: bad.append((s, "no price")); continue
        cap = sh * px
        if not (1e8 <= cap <= 5e12): bad.append((s, "implausible $%.1fB" % (cap/1e9))); continue
        add[s] = cap
    print()
    for s in sorted(add, key=lambda s: -add[s]):
        print("    %-6s shares %14.0f x close %8.2f = $%7.1fB   %s"
              % (s, shares[s], last_close(s), add[s]/1e9,
                 "IN  <$100B" if add[s] < 100e9 else "OUT >=$100B"))
    for s, why in bad: print("    %-6s REJECTED: %s" % (s, why))
    (H / "mcap_fill_seven_staging.json").write_text(json.dumps(add, indent=1))
    if "--merge" in sys.argv:
        n = 0
        for s, v in add.items():
            if s not in mc: mc[s] = v; n += 1
        MC.write_text(json.dumps(mc, indent=1))
        print("  MERGED %d new names; mcap.json now %d entries (nothing overwritten)" % (n, len(mc)))
    else:
        print("  staged only - rerun with --merge to apply")

if __name__ == "__main__":
    main()
