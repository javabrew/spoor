"""Build a large historical list of acquisition announcements from EDGAR.

39 deals cannot settle anything - with ~25 features that is guaranteed
overfitting, and every breakage test will say "inside the noise distribution"
whether or not a signal exists.  Sample size is the binding constraint on this
whole project, ahead of any modelling choice.

Three things the live scanner does not do, because it is built to find
TRADEABLE deals rather than a research sample:

  1. It stops at 200 results per form (`range(0, 200, 100)`).  EDGAR
     full-text search paginates to 10,000.
  2. It searches merger proxies only.  A proxy is filed when the target's
     shareholders must vote - so every TENDER OFFER is invisible to it, and
     tender offers are a large share of cash acquisitions.
  3. It looks back 9 months.

So: deeper pagination, more form types, longer history.

  DEFM14A / PREM14A   merger proxy, shareholder vote required
  SC 14D9             target's response to a tender offer
  SC 13E3             going-private transaction
  DEFM14C / PREM14C   information statement, written-consent deals

Announcement dates are NOT the filing dates - a proxy follows the announcement
by weeks or months.  The announcement is the largest one-day gap in the price,
which is how arb_size.py identifies it, and that is dated separately once the
tickers are known.

Usage:  python3.12 study/backtest/ma_events_big.py [months]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, timedelta

sys.path.insert(0, FERDINAND_HOME)

HDR = {"User-Agent": __import__("os").environ.get("SEC_USER_AGENT", "YOUR_NAME your.email@example.com")}  # SEC requires a contact
SLEEP = 0.12
FORMS = ("DEFM14A", "PREM14A", "SC 14D9", "SC 13E3", "DEFM14C", "PREM14C")
OUT = pathlib.Path(_os.path.join(SPOOR_HOME, "data/ma_targets.json"))


def _get(url, timeout=45):
    time.sleep(SLEEP)
    return urllib.request.urlopen(
        urllib.request.Request(url, headers=HDR), timeout=timeout).read()


def tickers_by_cik():
    raw = json.loads(_get("https://www.sec.gov/files/company_tickers.json"))
    out = defaultdict(list)
    for row in raw.values():
        out[int(row["cik_str"])].append(row["ticker"])
    for cik in out:
        out[cik].sort(key=lambda t: ("-" in t or "." in t, len(t), t))
    return out


def search(form, start, end, max_hits=2000):
    """Full-text search one form type, paginating properly."""
    found, frm = [], 0
    while frm < max_hits:
        q = urllib.parse.urlencode({
            "q": '"merger agreement"', "forms": form, "dateRange": "custom",
            "startdt": start.isoformat(), "enddt": end.isoformat(),
            "from": frm, "size": 100})
        try:
            d = json.loads(_get(f"https://efts.sec.gov/LATEST/search-index?{q}"))
        except Exception as e:
            print(f"    {form} @{frm}: {type(e).__name__}", flush=True)
            break
        hits = d.get("hits", {}).get("hits", [])
        if not hits:
            break
        for h in hits:
            s = h.get("_source", {})
            names = s.get("display_names") or [""]
            m = re.search(r"CIK (\d+)", names[0])
            if not m:
                continue
            found.append({"cik": int(m.group(1)),
                          "name": names[0].split("  (")[0],
                          "date": s.get("file_date"), "form": form})
        frm += 100
    return found


def main():
    months = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    end = date.today()
    start = end - timedelta(days=int(months * 30.44))
    print(f"EDGAR full-text search, {start} to {end}\n")
    tk = tickers_by_cik()
    allhits = []
    for form in FORMS:
        hits = search(form, start, end)
        allhits += hits
        print(f"  {form:<10}{len(hits):>6} filings", flush=True)

    # earliest filing per CIK is the one closest to the announcement
    first = {}
    for h in allhits:
        c, d = h["cik"], h["date"] or "9999"
        if c not in first or d < first[c]["date"]:
            first[c] = h
    rows = []
    for cik, h in first.items():
        t = tk.get(cik)
        if t:
            rows.append({"sym": t[0], "cik": cik, "name": h["name"][:48],
                         "first_filing": h["date"], "form": h["form"]})
    rows.sort(key=lambda r: r["first_filing"])
    OUT.write_text(json.dumps(rows, indent=1))
    print(f"\n  {len(allhits):,} filings -> {len(first):,} distinct companies "
          f"-> {len(rows):,} with a ticker")
    print(f"  saved to {OUT}")
    by_form = defaultdict(int)
    for r in rows:
        by_form[r["form"]] += 1
    print("\n  by form:", dict(by_form))
    print("\n  first 25:")
    for r in rows[:25]:
        print(f"    {r['sym']:<7}{r['first_filing']:<12}{r['form']:<10}{r['name']}")


if __name__ == "__main__":
    main()
