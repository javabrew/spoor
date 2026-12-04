# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, re, random
SP = _os.path.join(SPOOR_SCRATCH, "")
d = json.load(open(_os.path.join(SPOOR_HOME, "ma_classified.json"))); T = json.load(open(SP + "clean_texts.json"))
random.seed(7); random.shuffle(d)
key = {}
FL = {"distress": r"going concern|chapter 11|forbearance|restructuring support|bankruptcy|delist|cash runway|wind[- ]down|liquidity",
      "deal": r"definitive (merger )?agreement|agreement and plan of merger|entered into an agreement to be acquired"}
for n, r in enumerate(d):
    key[n] = r["cik"]; t = T.get(r["cik"], "")
    sents = re.split(r"(?<=[.!?”\"])\s+", t)
    hit = [s.strip()[:330] for s in sents if re.search(r"strategic alternative", s, re.I)]
    fl = [k for k, p in FL.items() if re.search(p, t, re.I)]
    print(f"\n#{n} date {r['date']} float {(r['float'] or 0)/1e9:.2f}B flags {fl} nhits {len(hit)}")
    seen = set()
    for s in hit:
        if s[:80] in seen: continue
        seen.add(s[:80]); print("   -", s)
        if len(seen) >= 4: break
json.dump(key, open(SP + "clean_key.json", "w"))
