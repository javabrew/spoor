"""Score the committed calls. Run ONCE, after all 15 are called.

Reports: precision on labelled cases, coverage, calibration by confidence band,
and the two competing predictors (my call vs premium-weighted wing direction)
on the same cases — they disagree on named cases, so this discriminates them.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, re, pathlib, statistics as st
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
calls = {}
for m in re.finditer(r"^## ([A-Z]+) — (\d{4}-\d\d-\d\d) — \*\*(UP|DOWN|UNKNOWN)\*\*(?:, confidence \*\*(\d+)%\*\*)?(.*)$",
                     (H/"calls.md").read_text(), re.M):
    sym, anch, call, conf, tail = m.groups()
    calls[sym] = dict(anchor=anch, call=call, conf=int(conf) if conf else None,
                      contaminated=("CONTAMINATED" in tail))

gap = {}
for r in csv.DictReader(open(H/"ticks_set.csv")):
    gap[r["sym"]] = float(r["gap"])

# premium-weighted wing direction, the competing predictor
wing = {}
pw = defaultdict(float); cw = defaultdict(float)
for r in csv.DictReader(open(H/"ticks_set.csv")):
    (pw if r["side"] == "P" else cw)[r["sym"]] += float(r["prem"] or 0)
for s in set(pw) | set(cw):
    wing[s] = "DOWN" if pw[s] > cw[s] else "UP"

rows = []
for sym, c in sorted(calls.items(), key=lambda kv: kv[1]["anchor"]):
    if sym not in gap: continue
    act = "DOWN" if gap[sym] < 0 else "UP"
    rows.append(dict(sym=sym, anchor=c["anchor"], gap=gap[sym], call=c["call"],
        conf=c["conf"], act=act, ok=(c["call"] == act), cont=c["contaminated"],
        wing=wing.get(sym), wing_ok=(wing.get(sym) == act)))

print("  ALL %d CASES" % len(rows))
print("  %-6s%-12s%8s%9s%6s%8s%7s%9s%6s" % (
      "sym","anchor","gap%","call","conf","actual","right","wing","right"))
for r in rows:
    print("  %-6s%-12s%7.1f%%%9s%5s%%%8s%7s%9s%6s" % (
        r["sym"], r["anchor"], r["gap"], r["call"],
        r["conf"] if r["conf"] else "  -", r["act"],
        ("YES" if r["ok"] else "no") if r["call"] != "UNKNOWN" else "-",
        r["wing"], "YES" if r["wing_ok"] else "no") + ("   [contaminated]" if r["cont"] else ""))

clean = [r for r in rows if not r["cont"]]
lab = [r for r in clean if r["call"] != "UNKNOWN"]
nd = sum(1 for r in clean if r["act"] == "DOWN")
print("\n  CLEAN CASES (contaminated excluded): %d   %d DOWN / %d UP" % (
      len(clean), nd, len(clean)-nd))
print("  majority class = %.0f%%" % (100*max(nd, len(clean)-nd)/max(len(clean),1)))
if lab:
    hit = sum(1 for r in lab if r["ok"])
    print("\n  MY CALLS:   precision %d/%d = %.0f%%   coverage %d/%d = %.0f%%" % (
          hit, len(lab), 100*hit/len(lab), len(lab), len(clean), 100*len(lab)/len(clean)))
    w = [r for r in clean if r["wing"]]
    wh = sum(1 for r in w if r["wing_ok"])
    print("  WING WEIGHT: precision %d/%d = %.0f%%   coverage 100%% (always fires)" % (
          wh, len(w), 100*wh/len(w)))
    print("\n  CALIBRATION by stated confidence")
    print("  %-10s%7s%8s%10s" % ("band","n","right","observed"))
    for lo, hi, lbl in ((80,100,"80-100%"), (65,79,"65-79%"), (50,64,"50-64%")):
        g = [r for r in lab if r["conf"] and lo <= r["conf"] <= hi]
        if g: print("  %-10s%7d%8d%9.0f%%" % (lbl, len(g), sum(1 for r in g if r["ok"]),
                    100*sum(1 for r in g if r["ok"])/len(g)))
    print("\n  WHERE WE DISAGREED (the discriminating cases)")
    for r in clean:
        if r["call"] != "UNKNOWN" and r["wing"] and r["call"] != r["wing"]:
            print("    %-6s %s  I said %-5s wing said %-5s  actual %-5s  -> %s was right" % (
                r["sym"], r["anchor"], r["call"], r["wing"], r["act"],
                "I" if r["ok"] else "wing"))
