"""Real announcement dates, verified against the price gap. One name per line.

Everything before this was heuristics layered on heuristics. This is the whole
chain, and every link is checkable:

  1. cache EVERY filing for each name from SEC submissions (form, items, date)
  2. find that name's FIRST merger-related filing - DEFA14A, PREM14A, DEFM14A,
     SC 14D9, SC 13E3, 425, PREM14C, DEFM14C. ma_targets_clean's first_filing
     came from a full-text search and is often a stale SPAC-era proxy, which is
     why 34 of 92 "events" landed AFTER it.
  3. the announcement is the 8-K item 1.01 closest BEFORE that filing. Item 1.01
     is "Entry into a Material Definitive Agreement" and must be filed within
     four business days, but it also covers credit facilities and leases - so
     this pick is a candidate, not an answer.
  4. VERIFY it against price. A real cash-takeover announcement gaps the stock.
     The date is derived purely from filings, so checking it against the gap is
     verification and not selection.

A candidate with no gap is rejected and listed, so it can be checked by hand.
With 92 names that is the user's instruction and it is tractable.

Writes data/filings.json (full cache) and data/announce.json (the answer)

Usage:  python3.12 study/spoor/announce.py
"""
import csv, json, pathlib, time
from datetime import date, timedelta
from ma_events_big import _get

HERE = pathlib.Path(__file__).parent
FCACHE = HERE / "data" / "filings.json"
OUT = HERE / "data" / "announce.json"
# ONLY merger-specific forms. DEFA14A ("additional proxy soliciting material")
# and 425 are filed for ordinary annual meetings too, and including them made
# "first merger filing" resolve to 2002 for LE and 2012 for MKTX - which then
# left no item 1.01 before it for 60 of 92 names.
MERGER = {"PREM14A", "DEFM14A", "SC 14D9", "SC 13E3",
          "PREM14C", "DEFM14C", "SC TO-T"}


def fetch_all(syms, cik):
    cache = json.loads(FCACHE.read_text()) if FCACHE.exists() else {}
    for i, s in enumerate(sorted(syms), 1):
        if s in cache:
            continue
        try:
            d = json.loads(_get(f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
        except Exception as e:
            cache[s] = {"err": type(e).__name__}
            continue
        r = d.get("filings", {}).get("recent", {})
        f, it, dt = r.get("form", []), r.get("items", []), r.get("filingDate", [])
        it = it or [""] * len(f)
        cache[s] = [[f[j], it[j] or "", dt[j]] for j in range(len(f))]
        time.sleep(0.12)
        if i % 25 == 0:
            print(f"  fetched {i}/{len(syms)}")
    FCACHE.write_text(json.dumps(cache))
    return cache


def main():
    px = json.loads((HERE / "data" / "ma_px_big.json").read_text())
    # hist_big.json is the 633-name S&P universe and does NOT contain the
    # acquisition targets - ACVA is simply absent from it. Using it made
    # gap_on return None for 82 of 92 names, which the old message then
    # mislabelled as "no item 1.01". The candidates were there all along.
    ev = {}
    with (HERE / "panel.csv").open() as f:
        for r in csv.DictReader(f):
            ev[r["sym"]] = r["event_date"]
    cik = {t["sym"]: t["cik"]
           for t in json.loads((HERE / "data" / "ma_targets_clean.json").read_text())}
    fil = fetch_all(set(ev) & set(cik), cik)

    def gap_on(sym, d):
        """best close in the 3 sessions from d, over the close just before d."""
        h = px.get(sym)
        if not h:
            return None
        ser = sorted(h.items()) if isinstance(h, dict) else sorted(h)
        ds = [a for a, _ in ser]
        before = [i for i, a in enumerate(ds) if a < d]
        after = [i for i, a in enumerate(ds) if a >= d]
        if not before or not after:
            return None
        p0 = ser[before[-1]][1]
        p1 = max(ser[i][1] for i in after[:3])
        return (p1 / p0 - 1) if p0 else None

    rows = []
    for s in sorted(ev):
        f = fil.get(s)
        if not isinstance(f, list):
            rows.append((s, None, None, None, "no filings")); continue
        mg = sorted(d for form, it, d in f if form in MERGER)
        if not mg:
            rows.append((s, None, None, None, "no merger filing")); continue
        first = mg[0]
        c101 = sorted(d for form, it, d in f
                      if form == "8-K" and "1.01" in it and d <= first)
        cand = c101[-1] if c101 else None
        g = gap_on(s, cand) if cand else None
        rows.append((s, cand, first, g, ""))

    OUT.write_text(json.dumps({s: {"announce": c, "first_merger_filing": fm,
                                   "gap": g} for s, c, fm, g, _ in rows}, indent=0))
    ok = [r for r in rows if r[3] is not None and r[3] >= 0.08]
    weak = [r for r in rows if r[3] is not None and r[3] < 0.08]
    none = [r for r in rows if r[3] is None]
    for s_, c_, fm_, g_, n_ in none:
        if c_ and not n_:
            print(f"  WARN {s_}: candidate {c_} but no price history")
    print(f"\n{'sym':<6}{'OLD event':<12}{'NEW announce':<14}{'gap':>7}"
          f"{'  1st merger filing':<20}")
    print("-" * 64)
    for s, c, fm, g, note in sorted(ok, key=lambda r: -r[3]):
        print(f"{s:<6}{ev[s]:<12}{str(c):<14}{g:>+6.0%}  {fm:<20}")
    print(f"\nVERIFIED (gap >= 8%): {len(ok)} of 92")
    print(f"\nREJECTED - candidate date has no gap, needs a hand check: {len(weak)}")
    for s, c, fm, g, note in sorted(weak, key=lambda r: r[3]):
        print(f"  {s:<6}old {ev[s]}   cand {c}   gap {g:+.0%}   1st {fm}")
    print(f"\nNO CANDIDATE: {len(none)}")
    for s, c, fm, g, note in none:
        print(f"  {s:<6}old {ev[s]}   {note or 'no item 1.01 before ' + str(fm)}")


if __name__ == "__main__":
    main()
