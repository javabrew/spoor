"""Daily digest of relevant corporate events, for research with recency.

The user: "I want a daily digest of relevant events so we could research better
with recency."

WHAT COUNTS AS RELEVANT - the event types this project cares about:
  8-K 1.01  entry into a material definitive agreement  (merger OR a big
            customer contract - the same item code covers both, which is why it
            cannot be used alone)
  8-K 1.02  TERMINATION of a material definitive agreement - the short side, a
            customer lost. Only fires if the original contract was itself filed
            as material, so it misses relationships run on purchase orders.
  8-K 8.01  other events - where "we were notified by our largest customer",
            FDA decisions and trial results land
  8-K 2.01  completion of an acquisition
  merger forms  PREM14A DEFM14A SC 14D9 SC 13E3 PREM14C DEFM14C SC TO-T
  8-K 2.02  earnings - listed only to EXCLUDE, never as a signal

HOW IT IS BUILT, cheaply:
  1. EDGAR's daily index lists every filing for a date in one fetch. Far better
     than full-text search for this.
  2. intersect the filers with the selection universe FIRST - spot $3-$25 and a
     known strike grid - which cuts a few hundred 8-K filers to a few dozen.
  3. only then fetch item codes, for that short list. Bounded work.

Universe rules come from panel_full.csv: sub-$10 names paid 5.79x median per
name and $10-25 paid 2.32x, against 1.32x above $150 with a 43% loss rate.

Usage:  python3.12 study/spoor/digest.py [YYYY-MM-DD]   (default: last weekday)
"""
import json
import pathlib
import re
import sys
import time
from collections import defaultdict
from datetime import date, timedelta

from ma_events_big import _get, tickers_by_cik

H = pathlib.Path(__file__).parent
D = H / "data"
MERGER = {"PREM14A", "DEFM14A", "SC 14D9", "SC 13E3", "PREM14C", "DEFM14C",
          "SC TO-T"}
WANT_ITEMS = {"1.01": "material agreement (merger OR contract)",
              "1.02": "AGREEMENT TERMINATED - customer lost?",
              "8.01": "other events (FDA, trials, customer notice)",
              "2.01": "acquisition completed",
              "5.01": "change in control"}
# $3-25 was over-fitted to a 5-name bucket. On panel_full.csv $5-150 gives
# 53 names instead of 16, a higher mean multiple (5.79x vs 3.55x) and a
# breakeven of 4.0% vs 7.3%. Only the >$150 cut is clearly supported by the
# data: 14% paying 3x, 43% losing, median contract cost $5.36.
LO_PX, HI_PX = 5.0, 150.0


def universe():
    conv = json.loads((D / "strike_conv.json").read_text())
    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(v)

    def step(s):
        c = conv.get(s)
        if c is None:
            return None
        return (c.get("step") if isinstance(c, dict) else c) or None

    out = {}
    for s, ser in px.items():
        if not step(s):
            continue
        last = ser[max(ser)]
        if LO_PX <= last <= HI_PX:
            out[s] = ser
    return out


def daily_index(d):
    q = (d.month - 1) // 3 + 1
    url = (f"https://www.sec.gov/Archives/edgar/daily-index/{d.year}/QTR{q}/"
           f"form.{d:%Y%m%d}.idx")
    try:
        raw = _get(url).decode("latin-1")
    except Exception as e:
        return None, f"{type(e).__name__}"
    rows = []
    for line in raw.splitlines():
        # the daily index writes the date as YYYYMMDD, not YYYY-MM-DD. The
        # first version required dashes and silently matched nothing, which
        # printed "0 filings" and read as a quiet day rather than a bug.
        m = re.match(r"^(\S.*?)\s{2,}(.+?)\s{2,}(\d{4,10})\s+(\d{8})\s+(\S+)",
                     line)
        if m:
            rows.append((m.group(1).strip(), m.group(2).strip(),
                         int(m.group(3)), m.group(4)))
    return rows, None


def main():
    if len(sys.argv) > 1:
        day = date.fromisoformat(sys.argv[1])
    else:
        day = date.today()
        while day.weekday() > 4:
            day -= timedelta(days=1)
    uni = universe()
    tk = tickers_by_cik()
    cik_of = {}
    for c, ts in tk.items():
        for t in ts:
            cik_of.setdefault(t, c)
    by_cik = {c: t[0] for c, t in tk.items() if t}

    rows, err = daily_index(day)
    if rows is None:
        print(f"no daily index for {day} ({err}) - weekend, holiday, or not "
              f"yet posted")
        return
    print(f"EDGAR daily index {day}: {len(rows):,} filings\n")

    hits = defaultdict(list)
    for form, name, cik, fdate in rows:
        sym = by_cik.get(cik)
        if not sym or sym not in uni:
            continue
        if form.startswith("8-K") or form in MERGER:
            hits[sym].append((form, name, cik))
    print(f"{len(hits)} names in the selection universe "
          f"(spot ${LO_PX:.0f}-${HI_PX:.0f}, known strike grid) filed an 8-K "
          f"or a merger form\n")
    if not hits:
        print("nothing to research today")
        return

    out = []
    for sym, fs in sorted(hits.items()):
        cik = fs[0][2]
        items = set()
        try:
            d = json.loads(_get(
                f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
            rec = d.get("filings", {}).get("recent", {})
            form, it, dt = rec.get("form", []), rec.get("items", []), rec.get("filingDate", [])
            it = it or [""] * len(form)
            for j in range(len(form)):
                if dt[j] == day.isoformat() and form[j].startswith("8-K"):
                    items |= {x.strip() for x in (it[j] or "").split(",") if x.strip()}
        except Exception:
            pass
        time.sleep(0.12)
        forms = sorted({f for f, _, _ in fs})
        ser = uni[sym]
        ks = sorted(ser)
        px = ser[ks[-1]]
        relevant = items & set(WANT_ITEMS)
        out.append(dict(sym=sym, name=fs[0][1][:36], px=px, forms=forms,
                        items=sorted(items), relevant=sorted(relevant),
                        earnings="2.02" in items,
                        merger=bool(set(forms) & MERGER)))
    out.sort(key=lambda r: (not (r["relevant"] or r["merger"]), r["sym"]))

    print(f"{'sym':<7}{'$':>7}  {'forms / items':<44}what")
    print("-" * 96)
    for r in out:
        tag = []
        if r["merger"]:
            tag.append("MERGER FORM")
        for i in r["relevant"]:
            tag.append(WANT_ITEMS[i])
        if r["earnings"]:
            tag.append("earnings - EXCLUDE")
        fi = ",".join(r["forms"]) + (" | " + ",".join(r["items"]) if r["items"] else "")
        print(f"{r['sym']:<7}{r['px']:>7.2f}  {fi[:43]:<44}"
              f"{'; '.join(tag) if tag else '-'}")
    pri = [r for r in out if (r["relevant"] or r["merger"]) and not r["earnings"]]
    print(f"\nTO RESEARCH ({len(pri)}): " +
          (" ".join(r["sym"] for r in pri) if pri else "none"))
    print(f"excluded for earnings: "
          + (" ".join(r["sym"] for r in out if r["earnings"]) or "none"))
    print(f"\nUniverse currently {len(uni)} names - limited by the strike-grid")
    print(f"cache, which only covers names fetched for the M&A work. Widening it")
    print(f"is one chain lookup per name.")


if __name__ == "__main__":
    main()
