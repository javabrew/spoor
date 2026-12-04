"""M&A CANDIDATE POOL, step 1 (2026-11-23). User: "We need to analyze possible M/A candidates first" -> "run it".

Question: does a "strategic alternatives" announcement raise the takeover base rate enough to matter?
STOP RULE (set before running): if fewer than ~25% of $1-10B announcers sign a sale within 12 months, stop.

Pool:   8-K full-text hits 2022-07-01 .. 2025-10-31 for the review phrases below; first hit per company.
        Dropped if that same 8-K already carries item 1.01 (review concluded WITH a deal - not a candidate).
Size:   dei:EntityPublicFloat, latest value dated before the announcement (cover-page float, available for
        delisted filers, so acquired companies are not lost). Band $0.75-10B float ~ $1-10B cap.
Outcome: the company's own filings within 365 days after the announcement (strictly after +3 days):
        DEFM14A / PREM14A / DEFM14C / PREM14C / SC 14D9 / SC 13E3 = sale.  (Reverse mergers into a shell
        also file proxies; the float floor keeps most of those out.)
SEC requests only; the User-Agent comes from ma_events_big._get (email used for SEC only, as authorised).
"""
import json, pathlib, sys, time, urllib.parse
from datetime import date, timedelta
from ma_events_big import _get

H = pathlib.Path(__file__).parent
VARIANT = "clean" if "--clean" in sys.argv else "all"
OUT = H / ("ma_candidates_clean.json" if VARIANT == "clean" else "ma_candidates.json")
PHRASES = ['"review of strategic alternatives"', '"exploring strategic alternatives"',
           '"explore strategic alternatives"', '"evaluation of strategic alternatives"',
           '"evaluate strategic alternatives"']
SALE = {"DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "SC 14D9", "SC 13E3", "SC 14D9/A", "PREM14A/A", "DEFM14A/A"}
J = lambda u: json.loads(_get(u))

hits = {}
# --clean (2026-11-23, user "1 and 2"): whole-company reviews only - the review phrase AND "sale of the company"
# in the same 8-K document. Same window, same outcome rule.
QUERIES = [p + ' "sale of the company"' for p in PHRASES] if VARIANT == "clean" else PHRASES
for q in QUERIES:
    frm = 0
    while True:
        u = "https://efts.sec.gov/LATEST/search-index?" + urllib.parse.urlencode(
            {"q": q, "forms": "8-K", "dateRange": "custom", "startdt": "2022-07-01", "enddt": "2025-10-31", "from": frm})
        d = J(u); hh = d["hits"]["hits"]
        for h in hh:
            s = h["_source"]; cik = s["ciks"][0]; fd = s["file_date"]
            nm = s["display_names"][0]
            tk = nm.split("(")[1].split(")")[0].split(",")[0].strip() if nm.count("(") >= 2 else ""
            items = s.get("items") or []
            if cik not in hits or fd < hits[cik]["date"]:
                hits[cik] = dict(cik=cik, name=nm.split("(")[0].strip(), ticker=tk, date=fd, items=items, adsh=s["adsh"])
            elif fd == hits[cik]["date"]:
                hits[cik]["items"] = sorted(set(hits[cik]["items"]) | set(items))
        frm += len(hh)
        if not hh or frm >= d["hits"]["total"]["value"] or frm >= 10000: break
    print(f"{q}: pool now {len(hits)} companies", flush=True)

rows = []
for i, (cik, r) in enumerate(sorted(hits.items()), 1):
    if "1.01" in r["items"]: r["skip"] = "deal_same_8K"; rows.append(r); continue
    c10 = cik.zfill(10)
    try:
        f = J(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{c10}/dei/EntityPublicFloat.json")
        vals = [v for u in f["units"].values() for v in u if v.get("end", "9") < r["date"]]
        if vals:
            v = max(vals, key=lambda x: x["end"]); r["float"] = v["val"]; r["float_end"] = v["end"]
    except Exception:
        r["float"] = None
    try:
        sub = J(f"https://data.sec.gov/submissions/CIK{c10}.json")
        rec = sub["filings"]["recent"]
        forms = list(zip(rec["form"], rec["filingDate"]))
        for fl in sub["filings"].get("files", []):
            x = J("https://data.sec.gov/submissions/" + fl["name"]); forms += list(zip(x["form"], x["filingDate"]))
        a = date.fromisoformat(r["date"])
        s = sorted(fd for fm, fd in forms if fm in SALE and a + timedelta(days=3) < date.fromisoformat(fd) <= a + timedelta(days=365))
        r["sale_filing"] = s[0] if s else None
        r["sale_ever_before"] = any(fm in SALE and date.fromisoformat(fd) <= a + timedelta(days=3) for fm, fd in forms
                                    if date.fromisoformat(fd) >= a - timedelta(days=60))
        r["sic"] = sub.get("sic"); r["tickers"] = sub.get("tickers")
    except Exception as e:
        r["err"] = str(e)[:80]
    rows.append(r)
    if i % 50 == 0:
        print(f"  {i}/{len(hits)}", flush=True); OUT.write_text(json.dumps(rows))
OUT.write_text(json.dumps(rows, indent=0))
print("done", len(rows))
