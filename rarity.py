"""PROTECTIVE PUT vs INFORMED: recurrence, not granularity.

The user: "And granularity will not help protective put vs informed?"

Finer data would not separate them - neither OPRA nor Open-Close says whether
the buyer owns the stock. But a PROTECTIVE PROGRAMME ROLLS: the same name builds
put open interest before every print because the hedge must be maintained. An
informed bet appears once. That is visible in the name's own history.

So: split names by how OFTEN the signature fires in their own quarters.
  frequent firer  -> a standing hedge programme, uninformative
  rare firer      -> the fire is event-driven
If the effect lives in the rare firers, recurrence is the separator.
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
PM = 20000
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
CON = defaultdict(dict); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        side=r["side"], dte=f(r["dte"]), c=f(r["close"]))
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])
FIRED = set()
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
        if rr["v"]*rr["c"]*100 < PM: continue
        if 1 <= len(pre)-1-i <= 15: FIRED.add((sym, anch)); break

byname = defaultdict(list)
for c in grp: byname[c[0]].append(c)
names = {s: v for s, v in byname.items() if len(v) >= 6}
print(f"  {len(names)} names with >= 6 quarters covered\n")
print("  %-26s%8s%9s%11s%11s%12s%14s"
      % ("fire rate in own quarters", "names", "fires", "P(down|f)", "P(down|not)", "lift (pts)", "95% CI"))
rnd = random.Random(17)
for lo, hi, l in ((0.0,0.25,"rare   under 25%"),(0.25,0.50,"25 - 50%"),
                  (0.50,0.75,"50 - 75%"),(0.75,1.01,"programme  75%+")):
    ds = []; nf = 0; nn = 0
    for s, cs in names.items():
        fr = sum(1 for c in cs if c in FIRED)/len(cs)
        if not (lo <= fr < hi): continue
        fired = [c for c in cs if c in FIRED]; notf = [c for c in cs if c not in FIRED]
        if not fired or not notf: continue
        nn += 1; nf += len(fired)
        ds.append((sum(1 for c in fired if gap[c] <= -10)/len(fired),
                   sum(1 for c in notf if gap[c] <= -10)/len(notf)))
    if len(ds) < 5: 
        print("  %-26s%8d   too few" % (l, nn)); continue
    d0 = [a-b for a, b in ds]
    bs = sorted(st.mean([d0[rnd.randrange(len(d0))] for _ in d0]) for _ in range(4000))
    print("  %-26s%8d%9d%10.0f%%%11.0f%%%+11.1f%12s"
          % (l, nn, nf, 100*st.mean(a for a, _ in ds), 100*st.mean(b for _, b in ds),
             100*st.mean(d0), "[%+.1f,%+.1f]" % (100*bs[100], 100*bs[3899])))

print("\n  AND IS IT DIRECTIONAL IN THE RARE FIRERS?")
for lo, hi, l in ((0.0,0.25,"rare under 25%"),(0.25,0.50,"25-50%")):
    dn = []; up = []
    for s, cs in names.items():
        fr = sum(1 for c in cs if c in FIRED)/len(cs)
        if not (lo <= fr < hi): continue
        fired = [c for c in cs if c in FIRED]; notf = [c for c in cs if c not in FIRED]
        if not fired or not notf: continue
        dn.append(sum(1 for c in fired if gap[c] <= -10)/len(fired)
                  - sum(1 for c in notf if gap[c] <= -10)/len(notf))
        up.append(sum(1 for c in fired if gap[c] >= 10)/len(fired)
                  - sum(1 for c in notf if gap[c] >= 10)/len(notf))
    if len(dn) < 5: continue
    diff = [a-b for a, b in zip(dn, up)]
    bs = sorted(st.mean([diff[rnd.randrange(len(diff))] for _ in diff]) for _ in range(4000))
    print("  %-22s DOWN %+.1f   UP %+.1f   DOWN-UP %+.1f  95%% CI [%+.1f, %+.1f]  (%d names)"
          % (l, 100*st.mean(dn), 100*st.mean(up), 100*st.mean(diff),
             100*bs[100], 100*bs[3899], len(dn)))
