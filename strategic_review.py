"""THE LOAD-BEARING NUMBER: do companies announcing a strategic review get bought?

The whole architecture assumes a pool exists that lifts P(deal in a 20-session
window) from 0.4% to a few percent. Breakeven paying the spread needs 1.14%,
which implies a 12-month acquisition rate above ~14%, and ~25% for the funnel to
do real work.

METHOD
  1. EDGAR full-text search for the standard phrasings, 8-K only
  2. map filers to tickers, take the FIRST such announcement per company
  3. ask whether that company was later acquired, using two independent markers
     from their own filings:
       - a merger-specific form afterwards (PREM14A, DEFM14A, SC 14D9, SC 13E3,
         425, SC TO-T)
       - deregistration afterwards (Form 25, 25-NSE, 15-12B, 15-12G)
  4. report the share acquired within 6, 12 and 24 months

The denominator is clean: every company that made the announcement, not just the
ones that ended up in the news.

Usage:  python3.12 study/spoor/strategic_review.py [months_back]
"""
import json
import pathlib
import re
import sys
import time
import urllib.parse
from collections import defaultdict
from datetime import date, timedelta

from ma_events_big import _get, tickers_by_cik

H = pathlib.Path(__file__).parent
D = H / "data"
PHRASES = ['"exploring strategic alternatives"',
           '"review of strategic alternatives"',
           '"strategic alternatives process"',
           '"evaluate strategic alternatives"']
MERGER = {"PREM14A", "DEFM14A", "SC 14D9", "SC 13E3", "PREM14C", "DEFM14C",
          "SC TO-T", "425"}
KILL = {"25", "25-NSE", "15-12B", "15-12G", "15F-12B", "15F-12G"}
iso = lambda s: date(*map(int, s.split("-")))


def search(phrase, start, end, cap=1000):
    found, frm = [], 0
    while frm < cap:
        q = urllib.parse.urlencode({"q": phrase, "forms": "8-K",
                                    "dateRange": "custom",
                                    "startdt": start.isoformat(),
                                    "enddt": end.isoformat(),
                                    "from": frm, "size": 100})
        try:
            d = json.loads(_get(f"https://efts.sec.gov/LATEST/search-index?{q}"))
        except Exception as e:
            print(f"    {phrase} @{frm}: {type(e).__name__}")
            break
        hits = d.get("hits", {}).get("hits", [])
        if not hits:
            break
        for h in hits:
            s = h.get("_source", {})
            n = (s.get("display_names") or [""])[0]
            m = re.search(r"CIK (\d+)", n)
            if m:
                found.append((int(m.group(1)), n.split("  (")[0], s.get("file_date")))
        frm += 100
    return found


def main():
    months = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    end = date.today() - timedelta(days=365)      # leave 12 months to resolve
    start = end - timedelta(days=int(months * 30.44))
    print(f"8-K full-text search, {start} to {end}")
    print(f"(ending a year ago so every announcement has had 12 months)\n")
    first = {}
    for p in PHRASES:
        hits = search(p, start, end)
        print(f"  {p:<40}{len(hits):>6} filings")
        for cik, name, d in hits:
            if d and (cik not in first or d < first[cik][1]):
                first[cik] = (name, d)
    print(f"\n{len(first)} distinct companies announced a strategic review")
    tk = tickers_by_cik()
    rows = []
    for i, (cik, (name, d)) in enumerate(sorted(first.items()), 1):
        t = tk.get(cik)
        if not t:
            continue
        try:
            sub = json.loads(_get(
                f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
        except Exception:
            continue
        rec = sub.get("filings", {}).get("recent", {})
        forms, dates = rec.get("form", []), rec.get("filingDate", [])
        mg = sorted(dates[j] for j in range(len(forms))
                    if forms[j] in MERGER and dates[j] > d)
        kl = sorted(dates[j] for j in range(len(forms))
                    if forms[j] in KILL and dates[j] > d)
        rows.append({"sym": t[0], "name": name[:40], "announced": d,
                     "merger": mg[0] if mg else None,
                     "dereg": kl[0] if kl else None})
        time.sleep(0.12)
        if i % 50 == 0:
            print(f"  checked {i}/{len(first)}", flush=True)
    (D / "strategic_reviews.json").write_text(json.dumps(rows, indent=0))
    print(f"\n{len(rows)} with a ticker and filing history\n")
    print(f"  {'window':<12}{'merger filing':>16}{'deregistered':>15}{'either':>10}")
    print("  " + "-" * 56)
    for w, lab in ((183, "6 months"), (365, "12 months"), (730, "24 months")):
        m = sum(1 for r in rows if r["merger"]
                and (iso(r["merger"]) - iso(r["announced"])).days <= w)
        k = sum(1 for r in rows if r["dereg"]
                and (iso(r["dereg"]) - iso(r["announced"])).days <= w)
        e = sum(1 for r in rows if
                (r["merger"] and (iso(r["merger"]) - iso(r["announced"])).days <= w)
                or (r["dereg"] and (iso(r["dereg"]) - iso(r["announced"])).days <= w))
        print(f"  {lab:<12}{m:>8} {m/len(rows):>6.0%}{k:>8} {k/len(rows):>5.0%}"
              f"{e/len(rows):>9.0%}")
    e12 = sum(1 for r in rows if
              (r["merger"] and (iso(r["merger"]) - iso(r["announced"])).days <= 365)
              or (r["dereg"] and (iso(r["dereg"]) - iso(r["announced"])).days <= 365))
    p = e12 / len(rows)
    print(f"\n  12-month acquisition rate: {p:.0%}")
    print(f"  implied prior in a 20-session window: {p*20/250:.2%}")
    print(f"  breakeven needs 1.14%  ->  "
          f"{'CLEARS IT' if p*20/250 >= 0.0114 else 'DOES NOT CLEAR IT'}")


if __name__ == "__main__":
    main()
