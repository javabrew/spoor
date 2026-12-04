"""THE CALL SIDE. In-sample and out-of-sample reported TOGETHER, one pass.

The put version produced a convincing in-sample result (-2.42%, trimmed,
within-name controlled, CI excluding zero) that INVERTED out of sample
(+2.23%). So this runs with the holdout sealed from the start - no opportunity
to get attached to an in-sample figure before testing it.

Signature, symmetric to the put version: this quarter's pre-event CALL purchase
premium is in the TOP QUARTILE of that name's own quarters, where a qualifying
purchase is bought at the offer, open interest rising, 1-15 sessions before the
print, position intact at the announcement.

The call side is not a mirror: the call wing's background is COVERED WRITING,
not protective buying ([[wing-asymmetry]]), so the noise it must beat differs.

FIT   quartile cut from each name's pre-2026 quarters only
SCORE 2026 once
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
    if days[next(iter(days))]["side"] != "C": continue      # CALLS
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
rnd = random.Random(55)

def score(fit_pred, test_pred, label):
    fired, notf = [], []
    nm = 0
    for s, cs in byname.items():
        tr = [c for c in cs if fit_pred(c)]
        te = [c for c in cs if test_pred(c)]
        if len(tr) < 4 or not te: continue
        v = sorted(PREM.get(c, 0.0) for c in tr)
        cut = v[min(int(0.75*len(v)), len(v)-1)]
        if cut <= 0: continue
        nm += 1
        for c in te:
            (fired if PREM.get(c, 0.0) >= cut else notf).append(gap[c])
    if len(fired) < 20 or len(notf) < 20:
        print("  %-16s too few (%d/%d)" % (label, len(fired), len(notf))); return
    d = st.mean(fired) - st.mean(notf)
    bs = sorted(st.mean([fired[rnd.randrange(len(fired))] for _ in fired]) -
                st.mean([notf[rnd.randrange(len(notf))] for _ in notf])
                for _ in range(4000))
    sa, sb = sorted(fired), sorted(notf)
    tr_ = (st.mean(sa[int(.01*len(sa)):int(.99*len(sa))])
           - st.mean(sb[int(.01*len(sb)):int(.99*len(sb))]))
    upf = 100*sum(1 for x in fired if x >= 10)/len(fired)
    upn = 100*sum(1 for x in notf if x >= 10)/len(notf)
    print("  %-16s%4d nm %5d/%-5d%+9.2f%%%+9.2f%%%17s%8.0f%%%8.0f%%"
          % (label, nm, len(fired), len(notf), d, tr_,
             "[%+.2f,%+.2f]" % (bs[100], bs[3899]), upf, upn))

print("  calls bought at the offer, top quartile FOR THE NAME")
print("  a bullish signal should make the difference POSITIVE\n")
print("  %-16s%7s%12s%10s%10s%17s%8s%8s"
      % ("window", "names", "fired/not", "diff", "trimmed", "95% CI", "UP%|f", "UP%|n"))
score(lambda c: True, lambda c: True, "ALL (in-sample)")
score(lambda c: c[1] < "2026-01-01", lambda c: c[1] < "2026-01-01", "2023-25 fit=test")
score(lambda c: c[1] < "2026-01-01", lambda c: c[1] >= "2026-01-01", "2026 OUT-OF-SAMPLE")
