"""Prepare B1 + T2 for the playground build, with the playground's own rules.
2026-11-17. User: "I need more clean cases, maximum".
  1. DEDUPE exactly as dedupe_tapes.py (10-field key) -> b1_ticks_clean.csv, t2_ticks_clean.csv
  2. EXCLUDE_b1t2.json in EXCLUDE.json's format:
       TRUNCATED  clean tape holds < 50% of the chain's own tick count (*_chain.csv),
                  or any contract-day came back at the 1,000-tick request cap
       THIN_SPAN  < 4 pre-anchor printing sessions (soft, as in EXCLUDE.json)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib
from collections import Counter, defaultdict
H = pathlib.Path(SPOOR_HOME)
EX = {}
for tag in ("b1", "t2"):
    rows = list(csv.DictReader(open(H/f"{tag}_ticks.csv")))
    cols = list(rows[0].keys()); seen = set(); out = []
    for r in rows:
        k = (r["sym"],r["anchor"],r["ts"],r["expiry"],r["strike"],r["side"],r["price"],r["size"],r.get("exch",""),r.get("cond",""))
        if k in seen: continue
        seen.add(k); out.append(r)
    w = csv.DictWriter(open(H/f"{tag}_ticks_clean.csv","w",newline=""), fieldnames=cols); w.writeheader(); w.writerows(out)
    print(f"  {tag}_ticks.csv {len(rows)} -> {len(out)} prints ({len(rows)-len(out)} duplicates, {100*(len(rows)-len(out))/len(rows):.1f}%)")
    cap = {(r["sym"],r["anchor"]) for (r_k, n) in Counter((r["sym"],r["anchor"],r["date"],r["expiry"],r["strike"],r["side"]) for r in rows).items() if n >= 1000 for r in [dict(sym=r_k[0], anchor=r_k[1])]}
    chain = defaultdict(int)
    for r in csv.DictReader(open(H/f"{tag}_chain.csv")):
        try: chain[(r["sym"],r["anchor"])] += int(float(r["ticks"] or 0))
        except Exception: pass
    have = Counter((r["sym"],r["anchor"]) for r in out)
    sess = defaultdict(set)
    for r in out:
        d = r["date"][:4]+"-"+r["date"][4:6]+"-"+r["date"][6:8] if "-" not in r["date"] else r["date"]
        if d < r["anchor"]: sess[(r["sym"],r["anchor"])].add(d)
    for c in have:
        reasons = []
        if c in cap: reasons.append({"reason":"TRUNCATED","detail":"a contract-day hit the 1,000-tick request cap"})
        elif chain.get(c) and have[c] < 0.5*chain[c]:
            reasons.append({"reason":"TRUNCATED","detail":"clean tape holds %d of %d chain ticks (%.0f%%)" % (have[c],chain[c],100*have[c]/chain[c])})
        if len(sess[c]) < 4:
            reasons.append({"reason":"THIN_SPAN","detail":"%d pre-anchor printing sessions - cannot support a late/early comparison" % len(sess[c])})
        if reasons: EX["%s|%s|%s" % (tag.upper(), *c)] = {"sym":c[0],"anchor":c[1],"reasons":reasons}
json.dump(EX, open(H/"EXCLUDE_b1t2.json","w"), indent=1)
print("  EXCLUDE_b1t2.json:", Counter(r["reason"] for v in EX.values() for r in v["reasons"]))
