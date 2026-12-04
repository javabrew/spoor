"""Build data/pdufa_cal.json - FUTURE PDUFA dates, the DOCKET segment's calendar.

WHY. The EARNINGS calendar comes from 8-K item 2.02 and feeds the forward
watchlist. DOCKET - "awaiting a decision, date approximate: PDUFA, rulings,
awards" ([[spoor-segments]]) - had no calendar at all, so none of it was ever
collected. A PDUFA decision is the cleanest DOCKET event available: the date is
disclosed in advance, the outcome is genuinely uncertain, and the move is large.

NEVER POOL WITH EARNINGS. The segments are scored separately and each needs its
own pass line. This calendar does NOT accelerate the earnings test; it starts a
second one.

HOW. EDGAR full-text search finds 8-K and press-release exhibits mentioning
PDUFA - 142 hits in 120 days when probed 2026-11-15 - then each document is
fetched and the date pulled out of the sentence. Probed on 5 filings, 5 of 5
extracted correctly (COGT 2026-11-30, BBIO 2026-11-27, AQST 2027-03-16,
HRMY 2027-04-01).

NEVER SHRINK, copied from cal_sweep.py: an existing entry is replaced only by a
filing at least as recent, so a failed fetch cannot destroy a known date.

Usage: python3.12 pdufa_cal.py [lookback_days] [max_docs]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, re, sys, urllib.parse
from datetime import date, datetime, timedelta
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get, tickers_by_cik

H   = pathlib.Path(SPOOR_HOME)
OUT = H / "data" / "pdufa_cal.json"
LOOKBACK = int(sys.argv[1]) if len(sys.argv) > 1 else 180
MAXDOC   = int(sys.argv[2]) if len(sys.argv) > 2 else 400
FORMS = ("8-K",)
MON = (r"(?:January|February|March|April|May|June|July|August|September|"
       r"October|November|December)")
# the date AFTER the cue, then the date BEFORE it - both shapes occur
PAT_A = re.compile(r"(?:PDUFA|target action date|goal date)[^.]{0,140}?("
                   + MON + r"\s+\d{1,2},?\s+20\d\d)", re.I)
PAT_B = re.compile(r"(" + MON + r"\s+\d{1,2},?\s+20\d\d)[^.]{0,100}?"
                   r"(?:PDUFA|target action date|goal date)", re.I)

def parse_day(s):
    for f in ("%B %d, %Y", "%B %d %Y"):
        try: return datetime.strptime(s.strip(), f).date()
        except ValueError: pass
    return None

def search(phrase, start, end, cap):
    hits, frm = [], 0
    while frm < cap:
        q = urllib.parse.urlencode({
            "q": phrase, "forms": ",".join(FORMS), "dateRange": "custom",
            "startdt": start.isoformat(), "enddt": end.isoformat(),
            "from": frm, "size": 100})
        try:
            d = json.loads(_get("https://efts.sec.gov/LATEST/search-index?%s" % q))
        except Exception as e:
            print("    search @%d: %s" % (frm, type(e).__name__), flush=True); break
        h = d.get("hits", {}).get("hits", [])
        if not h: break
        hits += h; frm += 100
    return hits

def main():
    end = date.today(); start = end - timedelta(days=LOOKBACK)
    print("  PDUFA sweep, 8-K, %s .. %s" % (start, end), flush=True)
    seen = {}
    for phrase in ('"PDUFA"', '"target action date"'):
        for h in search(phrase, start, end, MAXDOC):
            seen[h["_id"]] = h
    print("  %d distinct documents" % len(seen), flush=True)
    tk = tickers_by_cik()
    try: old = json.loads(OUT.read_text())
    except Exception: old = {}
    found, nodate, nofetch = {}, 0, 0
    for i, (doc_id, h) in enumerate(sorted(seen.items())):
        s = h["_source"]
        nm = (s.get("display_names") or [""])[0]
        m = re.search(r"CIK (\d+)", nm)
        if not m: continue
        cik = int(m.group(1)); syms = tk.get(cik) or []
        if not syms: continue
        sym = syms[0]
        acc, doc = doc_id.split(":", 1)
        url = ("https://www.sec.gov/Archives/edgar/data/%d/%s/%s"
               % (cik, acc.replace("-", ""), doc))
        try:
            raw = _get(url).decode("utf8", "ignore")
        except Exception:
            nofetch += 1; continue
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw))
        dates = set()
        for pat in (PAT_A, PAT_B):
            for mm in pat.finditer(txt):
                d0 = parse_day(mm.group(1))
                if d0 and d0 > end:                      # FUTURE dates only
                    dates.add(d0.isoformat())
        if not dates:
            nodate += 1; continue
        filed = s.get("file_date") or ""
        for d0 in dates:
            key = "%s|%s" % (sym, d0)
            prev = found.get(key) or old.get(key)
            if prev and str(prev.get("filed", "")) > filed:
                continue                                  # NEVER SHRINK
            found[key] = {"sym": sym, "cik": cik,
                          "name": nm.split("  (")[0], "date": d0,
                          "filed": filed, "url": url}
        if (i + 1) % 50 == 0:
            print("    %d/%d docs, %d dated" % (i + 1, len(seen), len(found)), flush=True)
    merged = dict(old); merged.update(found)
    # KEEP 14 DAYS OF PASSED DATES - 2026-12-02. This pruned every date <= today,
    # so COGT's real 2026-11-30 PDUFA (GIST) vanished the evening it passed and
    # roll_watch.py dropped the case on its own anchor/tail sessions, rolling to
    # the Dec 30 PDUFA instead. roll_watch keeps POST sessions after an anchor;
    # the calendar must not forget the date before that tail is over.
    keep_from = (end - timedelta(days=14)).isoformat()
    merged = {k: v for k, v in merged.items() if v["date"] >= keep_from}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(merged, indent=1, sort_keys=True))
    print("\n  documents with no extractable future date: %d" % nodate)
    print("  documents that would not fetch:             %d" % nofetch)
    print("  -> %s  (%d future PDUFA dates, %d names)"
          % (OUT.name, len(merged), len({v["sym"] for v in merged.values()})))
    up = sorted(merged.values(), key=lambda v: v["date"])
    print("\n  THE NEXT 20:")
    print("    %-7s %-12s %-11s  %s" % ("sym", "PDUFA", "filed", "company"))
    for v in up[:20]:
        print("    %-7s %-12s %-11s  %s" % (v["sym"], v["date"], v["filed"], v["name"][:44]))

main()
