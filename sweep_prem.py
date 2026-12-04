"""SWEEP THE PREMIUM FLOOR. $100k was invented, not measured.

The user: "Who said 100K? It's your imagination, 20K is enough here. 100K maybe
for big names." And the floor is the prime suspect for why the signature turned
into an IV selector - a high ABSOLUTE premium bar selects expensive options,
i.e. high IV, which is the denominator in the pricing test.

So: sweep the floor, and at each level report BOTH the event lift AND the
IV-conditional score difference. If a lower floor breaks the IV confound, the
conclusion changes.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); grp = {}; gap = {}; rowsbycase = defaultdict(list)
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"], iv=f(r["imp_volatility"]))
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])

# implied daily move per case
IMP = {}
tmp = defaultdict(list)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] == "PRE" and 0.03 < rr["iv"] < 5 and rr["spot"] > 0 and rr["dte"] >= 2:
            tmp[(sym, anch)].append((d, rr["dte"], abs(rr["K"]/rr["spot"]-1), rr["iv"]))
for case, v in tmp.items():
    last = max(x[0] for x in v)
    day = [x for x in v if x[0] == last]
    mind = min(x[1] for x in day)
    near = sorted([x for x in day if x[1] <= mind+3], key=lambda x: x[2])[:6]
    if near: IMP[case] = st.median(x[3] for x in near)

SOLD = defaultdict(dict)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE" or rr["v"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0: continue
        SOLD[(sym, anch, rr["exp"], rr["side"])].setdefault(d, []).append((con, rr["v"], rr["a"]/tt))

# all qualifying purchases with their premium, so the floor can be swept
HIT = defaultdict(list)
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
        sb = len(pre)-1-i
        if not (1 <= sb <= 15): continue
        hedged = False
        for wd in [x for x in pre if abs(pre.index(x)-i) <= 1]:
            for (ocon, ov, oask) in SOLD[(sym, anch, rr["exp"], "P")].get(wd, []):
                if ocon != con and oask <= 0.40 and 0.4 <= ov/max(rr["v"],1) <= 2.5:
                    hedged = True; break
            if hedged: break
        if hedged: continue
        HIT[(sym, anch)].append(rr["v"]*rr["c"]*100)

cases = defaultdict(set)
for c, g in grp.items(): cases[g].add(c)
score = lambda c: abs(gap[c])/(100*IMP[c]/math.sqrt(252))
rnd = random.Random(11)
print("  %-12s%9s%9s%9s%9s%10s%22s"
      % ("floor", "DOWN%", "UP%", "QUIET%", "lift D", "trades/D", "IV-cond diff (DOWN)"))
for PM in (5000, 10000, 20000, 50000, 100000, 250000):
    rates = {}
    for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
        cs = cases[g]
        fired = {c for c in cs if any(p >= PM for p in HIT.get(c, []))}
        rates[g] = (len(cs), len(fired), fired)
    nd, kd, fd_ = rates["EARN_GAP_DOWN"]; nu, ku, _ = rates["EARN_GAP_UP"]
    nq, kq, _ = rates["EARN_QUIET"]
    rd, ru, rq = kd/nd, ku/nu, kq/nq
    pdn, pup, pqt = 0.125, 0.128, 0.746
    den = rd*pdn + ru*pup + rq*pqt
    lift = (rd*pdn/den)/pdn if den > 0 else 0
    tpd = den/(rd*pdn) if rd*pdn > 0 else 0
    a = [score(c) for c in fd_ if c in IMP]
    b = [score(c) for c in cases["EARN_GAP_DOWN"] if c not in fd_ and c in IMP]
    if len(a) >= 15 and len(b) >= 15:
        d0 = st.median(a) - st.median(b)
        bs = sorted(st.median([a[rnd.randrange(len(a))] for _ in a]) -
                    st.median([b[rnd.randrange(len(b))] for _ in b]) for _ in range(1500))
        ivc = "%+.2f [%+.2f,%+.2f]" % (d0, bs[37], bs[1462])
    else:
        ivc = "-"
    print("  $%-11s%8.1f%%%8.1f%%%8.1f%%%9.2fx%10.1f%22s"
          % (format(PM, ","), 100*rd, 100*ru, 100*rq, lift, tpd, ivc))
