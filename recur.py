"""RECURRENCE AS A FILTER: is this quarter's put buying UNUSUAL FOR THIS NAME?

Splitting names by fire rate after the fact pointed the right way but had no
power (40 fires in the rare cell). Two better uses of the same idea:

  A CONTINUOUS   correlate a name's fire rate with its within-name lift. If a
                 standing hedge programme is uninformative, lift should FALL as
                 fire rate rises. One test instead of four thin cells.

  B NORMALISED   redefine the signature itself: fire only when the quarter's
                 pre-event put premium is in the top quartile OF THAT NAME'S
                 OWN quarters. A programme that buys the same size every
                 quarter never qualifies. Forward-visible - it uses only the
                 name's prior history.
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

# per case: total premium of qualifying put purchases, and whether any fired
PREM = defaultdict(float); FIRED = set()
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
        p = rr["v"]*rr["c"]*100
        PREM[(sym, anch)] += p
        if p >= PM: FIRED.add((sym, anch))

byname = defaultdict(list)
for c in grp: byname[c[0]].append(c)
rnd = random.Random(23)

print("  A - CONTINUOUS: does the within-name lift FALL as the fire rate rises?")
pts = []
for s, cs in byname.items():
    if len(cs) < 6: continue
    fired = [c for c in cs if c in FIRED]; notf = [c for c in cs if c not in FIRED]
    if not fired or not notf: continue
    fr = len(fired)/len(cs)
    lift = (sum(1 for c in fired if gap[c] <= -10)/len(fired)
            - sum(1 for c in notf if gap[c] <= -10)/len(notf))
    pts.append((fr, lift, len(fired)))
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
mx, my = st.mean(xs), st.mean(ys)
nu = sum((a-mx)*(b-my) for a, b in zip(xs, ys))
de = (sum((a-mx)**2 for a in xs)*sum((b-my)**2 for b in ys))**0.5
r = nu/de if de else 0
bs = []
for _ in range(4000):
    s2 = [pts[rnd.randrange(len(pts))] for _ in pts]
    X = [p[0] for p in s2]; Y = [p[1] for p in s2]
    a1, b1 = st.mean(X), st.mean(Y)
    n2 = sum((a-a1)*(b-b1) for a, b in zip(X, Y))
    d2 = (sum((a-a1)**2 for a in X)*sum((b-b1)**2 for b in Y))**0.5
    if d2: bs.append(n2/d2)
bs.sort()
print("    %d names   r(fire rate, lift) = %+.3f   95%% CI [%+.3f, %+.3f]"
      % (len(pts), r, bs[int(.025*len(bs))], bs[int(.975*len(bs))]))
print("    theory predicts NEGATIVE.  %s"
      % ("CONSISTENT and excludes zero" if bs[int(.975*len(bs))] < 0 else
         "points the right way but includes zero" if r < 0 else "wrong sign"))

print("\n  B - NORMALISED SIGNATURE: top-quartile put premium FOR THAT NAME")
print("    %-30s%9s%10s%11s%12s%14s"
      % ("signature", "cases", "fires", "P(down|f)", "lift (pts)", "95% CI"))
for lbl, qq in (("absolute >= $20k (old)", None), ("top quartile for the name", 0.75),
                ("top decile for the name", 0.90)):
    ds = []; nf = 0
    for s, cs in byname.items():
        if len(cs) < 6: continue
        prem = {c: PREM.get(c, 0.0) for c in cs}
        if qq is None:
            fired = [c for c in cs if c in FIRED]
        else:
            v = sorted(prem.values())
            cut = v[min(int(qq*len(v)), len(v)-1)]
            fired = [c for c in cs if prem[c] >= cut and prem[c] > 0]
        notf = [c for c in cs if c not in fired]
        if not fired or not notf: continue
        nf += len(fired)
        ds.append((sum(1 for c in fired if gap[c] <= -10)/len(fired),
                   sum(1 for c in notf if gap[c] <= -10)/len(notf)))
    if len(ds) < 10: continue
    d0 = [a-b for a, b in ds]
    bs2 = sorted(st.mean([d0[rnd.randrange(len(d0))] for _ in d0]) for _ in range(4000))
    print("    %-30s%9d%10d%10.0f%%%+11.1f%14s"
          % (lbl, len(ds), nf, 100*st.mean(a for a, _ in ds), 100*st.mean(d0),
             "[%+.1f,%+.1f]" % (100*bs2[100], 100*bs2[3899])))

print("\n  IS THE NORMALISED SIGNATURE DIRECTIONAL?")
print("    %-26s%8s%11s%11s%12s%15s"
      % ("outcome", "names", "P(out|f)", "P(out|not)", "lift (pts)", "95% CI"))
store = {}
for lbl, test in (("DOWN gap <= -10%", lambda c: gap[c] <= -10),
                  ("UP gap >= +10%", lambda c: gap[c] >= 10),
                  ("ANY gap >= 10%", lambda c: abs(gap[c]) >= 10)):
    ds = []
    for s, cs in byname.items():
        if len(cs) < 6: continue
        prem = {c: PREM.get(c, 0.0) for c in cs}
        v = sorted(prem.values()); cut = v[min(int(0.75*len(v)), len(v)-1)]
        fired = [c for c in cs if prem[c] >= cut and prem[c] > 0]
        notf = [c for c in cs if c not in fired]
        if not fired or not notf: continue
        ds.append((sum(1 for c in fired if test(c))/len(fired),
                   sum(1 for c in notf if test(c))/len(notf)))
    d0 = [a-b for a, b in ds]
    bs = sorted(st.mean([d0[rnd.randrange(len(d0))] for _ in d0]) for _ in range(4000))
    store[lbl] = d0
    print("    %-26s%8d%10.0f%%%10.0f%%%+11.1f%15s"
          % (lbl, len(ds), 100*st.mean(a for a,_ in ds), 100*st.mean(b for _,b in ds),
             100*st.mean(d0), "[%+.1f,%+.1f]" % (100*bs[100], 100*bs[3899])))
dn, up = store["DOWN gap <= -10%"], store["UP gap >= +10%"]
diff = [a-b for a, b in zip(dn, up)]
bs = sorted(st.mean([diff[rnd.randrange(len(diff))] for _ in diff]) for _ in range(4000))
print("\n    DOWN lift MINUS UP lift = %+.1f points   95%% CI [%+.1f, %+.1f]"
      % (100*st.mean(diff), 100*bs[100], 100*bs[3899]))
print("    VERDICT: %s" % ("DIRECTIONAL" if bs[100] > 0 else
                           "MAGNITUDE ONLY - predicts a move, not its side"))
