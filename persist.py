"""IS THERE A PERSISTENT INFORMED PRESENCE IN SPECIFIC NAMES?

The nearest thing to trader identity available in options tape is REPETITION.
An account that buys the right puts in the same name quarter after quarter
leaves a pattern even with no name attached.

Two tests:
  1 OVERDISPERSION  is the spread of per-name hit rates wider than binomial
                    noise? If informed presence is concentrated in some names,
                    their hit rates should separate from the pack.
  2 SPLIT-HALF      does a name's hit rate in its EARLIER quarters predict its
                    LATER ones? This is the test that matters - it is not
                    circular, and noise cannot pass it.

hit = the signature fired AND the quarter gapped down >= 10%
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
PM, MINQ = 20000, 8
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
CON = defaultdict(dict); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        side=r["side"], dte=f(r["dte"]), c=f(r["close"]), exp=r["expiry"])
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
        sb = len(pre)-1-i
        if 1 <= sb <= 15: FIRED.add((sym, anch)); break

byname = defaultdict(list)
for c in grp: byname[c[0]].append(c)
names = {s: sorted(v, key=lambda c: c[1]) for s, v in byname.items() if len(v) >= MINQ}
print(f"  {len(names)} names with >= {MINQ} quarters covered")
rows = []
for s, cs in names.items():
    fires = [c for c in cs if c in FIRED]
    if len(fires) < 3: continue
    hits = sum(1 for c in fires if gap[c] <= -10)
    rows.append((s, len(cs), len(fires), hits, hits/len(fires)))
print(f"  of those, {len(rows)} have >= 3 fires\n")
pooled_f = sum(r[2] for r in rows); pooled_h = sum(r[3] for r in rows)
p0 = pooled_h/pooled_f
print(f"  pooled: {pooled_h} down gaps out of {pooled_f} fires = {100*p0:.1f}%")

print("\n  TEST 1 - OVERDISPERSION")
obs = st.variance([r[4] for r in rows]) if len(rows) > 2 else 0
rnd = random.Random(5); sim = []
for _ in range(3000):
    v = []
    for s, nq, nf, h, _r in rows:
        k = sum(1 for _ in range(nf) if rnd.random() < p0)
        v.append(k/nf)
    sim.append(st.variance(v))
sim.sort()
print(f"    observed variance of per-name hit rates {obs:.4f}")
print(f"    binomial expectation              {st.mean(sim):.4f}   95% up to {sim[2849]:.4f}")
print(f"    VERDICT: {'OVERDISPERSED - some names differ' if obs > sim[2849] else 'within binomial noise - no name-level structure'}")

print("\n  TEST 2 - SPLIT-HALF PERSISTENCE (the one that matters)")
pairs = []
for s, cs in names.items():
    h = len(cs)//2
    a = [c for c in cs[:h] if c in FIRED]; b = [c for c in cs[h:] if c in FIRED]
    if len(a) < 2 or len(b) < 2: continue
    pairs.append((s, sum(1 for c in a if gap[c] <= -10)/len(a),
                  sum(1 for c in b if gap[c] <= -10)/len(b), len(a), len(b)))
print(f"    {len(pairs)} names with >=2 fires in each half")
if len(pairs) >= 10:
    xs = [p[1] for p in pairs]; ys = [p[2] for p in pairs]
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x-mx)*(y-my) for x, y in zip(xs, ys))
    den = (sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))**0.5
    r = num/den if den else 0
    bs = []
    for _ in range(3000):
        s2 = [pairs[rnd.randrange(len(pairs))] for _ in pairs]
        X = [p[1] for p in s2]; Y = [p[2] for p in s2]
        a1, b1 = st.mean(X), st.mean(Y)
        nu = sum((x-a1)*(y-b1) for x, y in zip(X, Y))
        de = (sum((x-a1)**2 for x in X)*sum((y-b1)**2 for y in Y))**0.5
        if de: bs.append(nu/de)
    bs.sort()
    print(f"    correlation early-half vs late-half hit rate: r = {r:+.3f}")
    print(f"    95% CI [{bs[int(.025*len(bs))]:+.3f}, {bs[int(.975*len(bs))]:+.3f}]")
    print(f"    VERDICT: {'PERSISTENT - a name-level informed presence' if bs[int(.025*len(bs))] > 0 else 'NO PERSISTENCE - being right one quarter does not predict the next'}")
    print("\n    top names by early-half hit rate, and what they did later")
    print("    %-8s%12s%12s%10s%10s" % ("name","early hit","late hit","n early","n late"))
    for s, x, y, na, nb in sorted(pairs, key=lambda p: -p[1])[:10]:
        print("    %-8s%11.0f%%%11.0f%%%10d%10d" % (s, 100*x, 100*y, na, nb))

print("\n\n  ======== CONTROLLED: is it informed presence, or just a volatile name? ========")
print("  A name's raw hit rate P(down|fired) rises with its own base rate of down")
print("  gaps. The informed question is whether FIRING adds anything WITHIN the name.")
print("  So the quantity is  P(down|fired) - P(down|NOT fired), per name.\n")
diff = []
for s, cs in names.items():
    fired = [c for c in cs if c in FIRED]
    notf = [c for c in cs if c not in FIRED]
    if len(fired) < 3 or len(notf) < 3: continue
    hf = sum(1 for c in fired if gap[c] <= -10)/len(fired)
    hn = sum(1 for c in notf if gap[c] <= -10)/len(notf)
    diff.append((s, hf, hn, hf-hn, len(fired), len(notf)))
print(f"  {len(diff)} names with >=3 fires AND >=3 non-fires")
if diff:
    d0 = [x[3] for x in diff]
    rnd2 = random.Random(9)
    bs = sorted(st.mean([d0[rnd2.randrange(len(d0))] for _ in d0]) for _ in range(4000))
    print(f"  mean within-name difference {100*st.mean(d0):+.1f} points"
          f"   95% CI [{100*bs[100]:+.1f}, {100*bs[3899]:+.1f}]")
    print(f"  median {100*st.median(d0):+.1f}   names positive {sum(1 for x in d0 if x>0)}/{len(d0)}")
    print(f"  VERDICT: {'FIRING ADDS WITHIN THE NAME' if bs[100] > 0 else 'no within-name effect - the persistence was NAME VOLATILITY'}")

    print("\n  SPLIT-HALF on the CONTROLLED difference")
    pr = []
    for s, cs in names.items():
        h = len(cs)//2
        for part in (cs[:h], cs[h:]):
            pass
        a_f = [c for c in cs[:h] if c in FIRED]; a_n = [c for c in cs[:h] if c not in FIRED]
        b_f = [c for c in cs[h:] if c in FIRED]; b_n = [c for c in cs[h:] if c not in FIRED]
        if min(len(a_f), len(a_n), len(b_f), len(b_n)) < 2: continue
        da = (sum(1 for c in a_f if gap[c]<=-10)/len(a_f)) - (sum(1 for c in a_n if gap[c]<=-10)/len(a_n))
        db = (sum(1 for c in b_f if gap[c]<=-10)/len(b_f)) - (sum(1 for c in b_n if gap[c]<=-10)/len(b_n))
        pr.append((s, da, db))
    print(f"    {len(pr)} names assessable in both halves")
    if len(pr) >= 10:
        xs=[p[1] for p in pr]; ys=[p[2] for p in pr]
        mx,my=st.mean(xs),st.mean(ys)
        nu=sum((x-mx)*(y-my) for x,y in zip(xs,ys))
        de=(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))**0.5
        r=nu/de if de else 0
        bs2=[]
        for _ in range(3000):
            s2=[pr[rnd2.randrange(len(pr))] for _ in pr]
            X=[p[1] for p in s2]; Y=[p[2] for p in s2]
            a1,b1=st.mean(X),st.mean(Y)
            n2=sum((x-a1)*(y-b1) for x,y in zip(X,Y))
            d2=(sum((x-a1)**2 for x in X)*sum((y-b1)**2 for y in Y))**0.5
            if d2: bs2.append(n2/d2)
        bs2.sort()
        print(f"    r = {r:+.3f}   95% CI [{bs2[int(.025*len(bs2))]:+.3f}, {bs2[int(.975*len(bs2))]:+.3f}]")
        print(f"    VERDICT: {'PERSISTENT informed presence' if bs2[int(.025*len(bs2))] > 0 else 'NOT persistent once the name base rate is removed'}")

print("\n\n  ======== IS THE WITHIN-NAME EFFECT DIRECTIONAL OR MAGNITUDE? ========")
print("  firing lifts P(down gap) by +12.8 points within the name. If it lifts")
print("  P(UP gap) by the same amount it is magnitude again, not direction.\n")
rnd3 = random.Random(21)
print("  %-26s%8s%14s%24s" % ("outcome", "names", "mean lift", "95% CI"))
res = {}
for lbl, test in (("DOWN gap <= -10%", lambda c: gap[c] <= -10),
                  ("UP gap >= +10%", lambda c: gap[c] >= 10),
                  ("ANY gap >= 10%", lambda c: abs(gap[c]) >= 10)):
    ds = []
    for s, cs in names.items():
        fired = [c for c in cs if c in FIRED]
        notf = [c for c in cs if c not in FIRED]
        if len(fired) < 3 or len(notf) < 3: continue
        ds.append(sum(1 for c in fired if test(c))/len(fired)
                  - sum(1 for c in notf if test(c))/len(notf))
    if len(ds) < 10: continue
    bs = sorted(st.mean([ds[rnd3.randrange(len(ds))] for _ in ds]) for _ in range(4000))
    res[lbl] = (st.mean(ds), bs[100], bs[3899])
    print("  %-26s%8d%13.1f%%%12.1f%% to %+.1f%%"
          % (lbl, len(ds), 100*st.mean(ds), 100*bs[100], 100*bs[3899]))
if "DOWN gap <= -10%" in res and "UP gap >= +10%" in res:
    d = res["DOWN gap <= -10%"][0] - res["UP gap >= +10%"][0]
    ds = []
    for s, cs in names.items():
        fired = [c for c in cs if c in FIRED]
        notf = [c for c in cs if c not in FIRED]
        if len(fired) < 3 or len(notf) < 3: continue
        dn = sum(1 for c in fired if gap[c] <= -10)/len(fired) - sum(1 for c in notf if gap[c] <= -10)/len(notf)
        up = sum(1 for c in fired if gap[c] >= 10)/len(fired) - sum(1 for c in notf if gap[c] >= 10)/len(notf)
        ds.append(dn - up)
    bs = sorted(st.mean([ds[rnd3.randrange(len(ds))] for _ in ds]) for _ in range(4000))
    print("\n  DOWN lift MINUS UP lift = %+.1f points   95%% CI [%+.1f, %+.1f]"
          % (100*st.mean(ds), 100*bs[100], 100*bs[3899]))
    print("  VERDICT: %s" % ("DIRECTIONAL - the put signature favours DOWN within the name"
          if bs[100] > 0 else "MAGNITUDE ONLY - firing predicts a move, not its side"))
