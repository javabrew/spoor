"""Every corporate event, not just M&A. Gap first, then ask the 8-K what it was.

The user, repeatedly: more names will come from more event types - pharma,
contracts, "you name it". So stop building M&A-specific pipelines.

METHOD, and it needs no new data source:
  1. take every name we already have a price series AND a strike grid for
  2. find every single-session up-gap >= MIN_GAP in its history
  3. match the gap to an 8-K filed within one day of it
  4. the 8-K's ITEM CODES say what the event was

Item codes, which is the whole point - one scan yields every event type:
  1.01  material definitive agreement   (merger, or a major contract)
  2.01  completion of an acquisition
  2.02  results of operations           (earnings - the control, not a signal)
  5.02  officer departure/appointment
  7.01  Reg FD disclosure
  8.01  other events                    (where FDA approvals and trial data land)

Writes data/events_any.json

Usage:  python3.12 study/spoor/events_any.py [min_gap]
"""
import json
import pathlib
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import date

from ma_events_big import _get, tickers_by_cik

H = pathlib.Path(__file__).parent
D = H / "data"
MIN_GAP = float(sys.argv[1]) if len(sys.argv) > 1 else 0.15
iso = lambda s: date(*map(int, s.split("-")))


def universe():
    conv = json.loads((D / "strike_conv.json").read_text())
    px = {}
    for fn in ("hist_big.json", "ma_px_big.json", "px_v2.json"):
        f = D / fn
        if f.exists():
            for k, v in json.loads(f.read_text()).items():
                if v:
                    px.setdefault(k, {}).update(v)

    # equity_daily.json covers the full live universe and stores
    # [close, volume, high, low, open] per date - take the close.
    eq = D / "equity_daily.json"
    if eq.exists():
        for k, v in json.loads(eq.read_text()).items():
            if v:
                px.setdefault(k, {}).update(
                    {d: (c[0] if isinstance(c, list) else c) for d, c in v.items()})

    def step(s):
        c = conv.get(s)
        if c is None:
            return None
        return (c.get("step") if isinstance(c, dict) else c) or None

    return {s: px[s] for s in px if step(s)}, px


def main():
    uni, px = universe()
    print(f"universe with prices AND a strike grid: {len(uni)} names")

    # gaps first - no filings needed
    gaps = []
    for sym, ser in uni.items():
        ks = sorted(ser)
        for i in range(1, len(ks)):
            p0, p1 = ser[ks[i - 1]], ser[ks[i]]
            if p0 and p1 / p0 - 1 >= MIN_GAP and p0 >= 3.0 and p1 / p0 < 2.5:
                gaps.append((sym, ks[i], p1 / p0 - 1, p0))
    print(f"{len(gaps):,} up-gaps >= {MIN_GAP:.0%} (price >= $3, under +150%)")
    per = Counter(s for s, *_ in gaps)
    print(f"  across {len(per)} names, median {statistics.median(per.values()):.0f} "
          f"per name, max {max(per.values())} ({per.most_common(1)[0][0]})\n")

    # filings: reuse the cache, fetch only what is missing
    fil = json.loads((D / "filings.json").read_text())
    need = sorted({s for s, *_ in gaps} - set(fil))
    if need:
        tk = tickers_by_cik()
        cik = {}
        for c, ts in tk.items():
            for t in ts:
                cik.setdefault(t, c)
        print(f"fetching filings for {len(need)} new names ...")
        for i, s in enumerate(need, 1):
            if s not in cik:
                fil[s] = {"err": "no CIK"}
                continue
            try:
                d = json.loads(_get(
                    f"https://data.sec.gov/submissions/CIK{cik[s]:010d}.json"))
            except Exception as e:
                fil[s] = {"err": type(e).__name__}
                continue
            r = d.get("filings", {}).get("recent", {})
            f, it, dt = r.get("form", []), r.get("items", []), r.get("filingDate", [])
            it = it or [""] * len(f)
            fil[s] = [[f[j], it[j] or "", dt[j]] for j in range(len(f))]
            time.sleep(0.12)
            if i % 50 == 0:
                print(f"  {i}/{len(need)}", flush=True)
        (D / "filings.json").write_text(json.dumps(fil))

    # match each gap to an 8-K within a day
    eights = {}
    for s, f in fil.items():
        if not isinstance(f, list):
            continue
        m = defaultdict(set)
        for form, it, dd in f:
            if form.startswith("8-K"):
                for code in it.split(","):
                    code = code.strip()
                    if code:
                        m[dd].add(code)
        eights[s] = m

    out, unmatched = [], 0
    for sym, d, g, p0 in gaps:
        m = eights.get(sym, {})
        hit = None
        for off in (0, -1, 1, -2):
            cand = (iso(d).toordinal() + off)
            k = date.fromordinal(cand).isoformat()
            if k in m:
                hit = (k, sorted(m[k])); break
        if hit is None:
            unmatched += 1
            continue
        out.append(dict(sym=sym, date=d, gap=round(g, 4), px=round(p0, 2),
                        filed=hit[0], items=hit[1]))
    print(f"\n{len(out):,} gaps matched to an 8-K, {unmatched:,} unmatched "
          f"({unmatched/max(len(gaps),1):.0%})")
    (D / "events_any.json").write_text(json.dumps(out, indent=0))

    c = Counter()
    for e in out:
        for it in e["items"]:
            c[it] += 1
    LABEL = {"1.01": "material agreement (merger OR contract)",
             "2.01": "completed acquisition", "2.02": "earnings",
             "5.02": "officer change", "7.01": "Reg FD", "8.01": "other (FDA, trials)",
             "1.02": "agreement terminated", "3.01": "listing/delisting",
             "5.07": "shareholder vote", "9.01": "exhibits",
             "2.03": "debt obligation", "5.03": "bylaws/charter",
             "4.01": "auditor change", "2.05": "restructuring costs",
             "2.06": "impairment", "1.03": "bankruptcy"}
    print(f"\n{'item':<7}{'gaps':>7}  what it is")
    print("-" * 56)
    for it, n in c.most_common(16):
        if it in ("9.01",):
            continue
        print(f"{it:<7}{n:>7}  {LABEL.get(it,'')}")
    print(f"\nNON-EARNINGS gap events: "
          f"{sum(1 for e in out if '2.02' not in e['items']):,}")
    print(f"  of which 8.01 only (FDA/trials/other): "
          f"{sum(1 for e in out if e['items']==['8.01'] or set(e['items'])<={'8.01','9.01'}):,}")
    print(f"  of which 1.01 (merger or major contract): "
          f"{sum(1 for e in out if '1.01' in e['items'] and '2.02' not in e['items']):,}")


if __name__ == "__main__":
    main()
