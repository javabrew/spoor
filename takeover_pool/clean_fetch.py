# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, re, sys, html
sys.path.insert(0, SPOOR_HOME)
from ma_events_big import _get
SP = _os.path.join(SPOOR_SCRATCH, "")
d = json.load(open(_os.path.join(SPOOR_HOME, "ma_classified.json")))
out = {}
def txt(b):
    s = b.decode("utf-8", "ignore") if isinstance(b, bytes) else b
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s); s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s))
for i, r in enumerate(d):
    cik = str(int(r["cik"])); a = r["adsh"].replace("-", "")
    try:
        idx = json.loads(_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{a}/index.json"))
        docs = [x["name"] for x in idx["directory"]["item"] if x["name"].lower().endswith((".htm", ".html", ".txt")) and "index" not in x["name"].lower()]
        T = ""
        for nm in docs[:4]:
            T += " " + txt(_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{a}/{nm}"))
        out[r["cik"]] = T
    except Exception as e:
        out[r["cik"]] = "ERR " + str(e)[:60]
    if i % 20 == 0: print(i, flush=True)
json.dump(out, open(SP + "clean_texts.json", "w"))
print("done", sum(1 for v in out.values() if not v.startswith("ERR")), "of", len(out))
