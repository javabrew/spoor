"""OUT-OF-SAMPLE TEST. Run ONCE. No refitting.

FIT     for each name, the top-quartile cut of its pre-event put premium using
        ONLY its 2023-2025 quarters
SCORE   apply that cut to the name's 2026 quarters
MEASURE mean announcement-session move, fired vs not fired, in 2026 only
PASS    the difference is negative; the CI is reported whatever it is

The in-sample result was -2.42% [-3.75, -1.08], trimmed -2.44%.
Nothing here may be tuned. One run.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        side=r["side"], dte=f(r["dte"]), c=f(r["close"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

PREM = defaultdict(float)
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2: continue
    oiv = lambda d: days[d]["oi"]
    pk = max([oiv(d) for d in pre if oiv(d)] or [0])
    at = next((oiv(d) for d in (anc+post) if oiv(d)), None)
    if not (at is not None and pk and at >= 0.70*pk): continue
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        if not (1 <= len(pre)-1-i <= 15): continue
        PREM[(sym, anch)] += rr["v"]*rr["c"]*100

byname = defaultdict(list)
for c in gap: byname[c[0]].append(c)
TRAIN_END, TEST_START = "2026-01-01", "2026-01-01"
fired, notf = [], []
names_used = 0
for s, cs in byname.items():
    tr = [c for c in cs if c[1] < TRAIN_END]
    te = [c for c in cs if c[1] >= TEST_START]
    if len(tr) < 4 or len(te) < 1: continue
    v = sorted(PREM.get(c, 0.0) for c in tr)
    cut = v[min(int(0.75*len(v)), len(v)-1)]
    if cut <= 0: continue
    names_used += 1
    for c in te:
        (fired if PREM.get(c, 0.0) >= cut else notf).append(gap[c])
print("  FIT on quarters before %s, SCORE on %s onward. One run, no refitting.\n"
      % (TRAIN_END, TEST_START))
print("  %d names had >=4 training quarters and >=1 test quarter" % names_used)
print("  2026 test cases: %d fired / %d not fired\n" % (len(fired), len(notf)))
if len(fired) < 20 or len(notf) < 20:
    print("  TOO FEW to score."); raise SystemExit
print("  %-12s%9s%12s%12s%12s" % ("", "cases", "mean gap", "median", "% negative"))
for l, g in (("fired", fired), ("not fired", notf)):
    print("  %-12s%9d%+11.2f%%%+11.2f%%%11.0f%%"
          % (l, len(g), st.mean(g), st.median(g),
             100*sum(1 for x in g if x < 0)/len(g)))
d = st.mean(fired) - st.mean(notf)
rnd = random.Random(1104); bs = []
for _ in range(4000):
    a = [fired[rnd.randrange(len(fired))] for _ in fired]
    b = [notf[rnd.randrange(len(notf))] for _ in notf]
    bs.append(st.mean(a) - st.mean(b))
bs.sort()
print("\n  OUT-OF-SAMPLE difference = %+.2f%%   95%% CI [%+.2f, %+.2f]"
      % (d, bs[100], bs[3899]))
print("  in-sample was            = -2.42%%   95%% CI [-3.75, -1.08]")
sa = sorted(fired); sb = sorted(notf)
ta = st.mean(sa[int(.01*len(sa)):int(.99*len(sa))])
tb = st.mean(sb[int(.01*len(sb)):int(.99*len(sb))])
print("  trimmed (1%% each tail)   = %+.2f%%" % (ta - tb))
print("\n  VERDICT: %s" % ("HOLDS - negative and excludes zero" if bs[3899] < 0 else
      "negative but CI includes zero" if d < 0 else "FAILS - wrong sign"))
