# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, re
SP = _os.path.join(SPOOR_SCRATCH, "")
L = """0B 1O 2S 3D 4A 5O 6S 7O 8O 9D 10D 11S 12A 13S 14O 15S 16A 17A 18S 19O 20O 21S 22S 23D 24D 25D 26O 27A 28A 29A
30A 31S 32S 33O 34X 35O 36O 37A 38A 39O 40S 41O 42S 43X 44A 45S 46O 47A 48O 49A 50A 51A 52A 53S 54O 55S 56S 57A 58S 59S
60A 61A 62S 63A 64S 65X 66S 67D 68A 69A 70S 71S 72O 73O 74O 75O 76S 77O 78X 79S 80S 81S 82X 83S 84D 85O 86O 87S 88O 89O
90A 91A 92D 93S 94B 95A 96A 97S 98B 99S 100O 101S 102S 103S 104S 105A 106O 107D 108D 109A 110A 111D 112S 113S 114S 115A
116D 117S 118O 119S 120S 121D 122O 123S 124A 125O 126A 127A 128D"""
lab = {int(x[:-1]): x[-1] for x in L.split()}
key = json.load(open(SP + "clean_key.json")); T = json.load(open(SP + "clean_texts.json"))
d = {r["cik"]: r for r in json.load(open(_os.path.join(SPOOR_HOME, "ma_classified.json")))}
HARD = r"going concern|substantial doubt|chapter 11|forbearance|cash runway|preserve cash|capital requirements|additional financing|restructuring support"
rows = []
for n, cik in key.items():
    n = int(n); l = lab[n]; t = T.get(cik, "")
    hard = sorted(set(m.lower() for m in re.findall(HARD, t, re.I)))
    if l in "AB" and hard: l2 = "D?"
    else: l2 = l
    r = d[cik]; rows.append((n, l, l2, hard, r["ticker"] or r["name"][:20], r["date"], r["sale_filing"]))
print("A/B with hard distress words (pre-unblind, my label kept unless I re-read):")
for x in rows:
    if x[2] == "D?": print("  #", x[0], x[1], x[3])
json.dump(rows, open(SP + "clean_rows.json", "w"))
