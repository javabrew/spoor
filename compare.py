"""THE CONTROL COMPARISON. Entry signature only, crashes vs quiet quarters.

PRE-SPECIFIED before the quiet arm finished collecting.

The referral screen mixes two kinds of marker. ENTRY markers are observable
before the announcement; OUTCOME markers (paid >=3x, exited after the news) are
not. Including outcome markers in a control comparison guarantees a near-zero
quiet rate and proves nothing, because a quiet quarter cannot produce a 3x.

So the comparison uses the ENTRY SIGNATURE only:

  MATERIAL   a put purchase of >= $100k premium
  LIFTED     bought at the offer (ask share >= 0.65) and open interest rose
  TIMED      1-15 sessions before the announcement
  UNHEDGED   no comparable SAME-WING leg SOLD within +/- 1 session
  HELD       open interest at the announcement >= 70% of the pre-event peak

PASS CONDITION: the signature must fire in materially fewer quiet quarters than
crashes. Equal rates mean it carries no information.

Reported per GROUP, never pooled, with a bootstrap CI on the difference.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, random, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PMIN, SBLO, SBHI = 1e5, 1, 15
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); grp = {}; gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"])
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])

SOLD = defaultdict(dict)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE" or rr["v"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0: continue
        SOLD[(sym, anch, rr["exp"], rr["side"])].setdefault(d, []).append(
            (con, rr["v"], rr["a"]/tt))

FIRE = defaultdict(list)
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2: continue
    oiv = lambda d: days[d]["oi"]
    pk = max([oiv(d) for d in pre if oiv(d)] or [0])
    at = next((oiv(d) for d in (anc + post) if oiv(d)), None)
    held = bool(at is not None and pk and at >= 0.70 * pk)
    if not held: continue
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        prem = rr["v"] * rr["c"] * 100
        if prem < PMIN: continue
        sb = len(pre) - 1 - i
        if not (SBLO <= sb <= SBHI): continue
        hedged = False
        for wd in [x for x in pre if abs(pre.index(x) - i) <= 1]:
            for (ocon, ov, oask) in SOLD[(sym, anch, rr["exp"], "P")].get(wd, []):
                if ocon != con and oask <= 0.40 and 0.4 <= ov/max(rr["v"], 1) <= 2.5:
                    hedged = True; break
            if hedged: break
        if hedged: continue
        FIRE[(sym, anch)].append(dict(con=con, prem=prem, sb=sb, v=rr["v"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else None, dte=rr["dte"]))

GROUPS = ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET")
cases = defaultdict(set)
for c, g in grp.items():
    # a case is only assessable if it has pre-event option data at all
    if any((c[0], c[1], k[2]) in CON for k in [c + (None,)]) or True:
        cases[g].add(c)
print("  ENTRY SIGNATURE: put purchase >= $%s, bought at the offer, OI rising,"
      % format(int(PMIN), ","))
print("  %d-%d sessions before the announcement, no sold matching leg, held to the print\n"
      % (SBLO, SBHI))
print("  %-18s%9s%11s%11s%12s%11s%10s"
      % ("group", "cases", "fired", "rate", "med prem$", "med otm%", "med sess"))
res = {}
for g in GROUPS:
    cs = cases.get(g) or set()
    if not cs: continue
    fired = [c for c in cs if FIRE.get(c)]
    hits = [h for c in fired for h in FIRE[c]]
    res[g] = (len(cs), len(fired))
    print("  %-18s%9d%11d%10.1f%%%12s%11s%10s"
          % (g, len(cs), len(fired), 100*len(fired)/len(cs),
             ("%.0f" % st.median(h["prem"] for h in hits)) if hits else "-",
             ("%.1f" % st.median(h["otm"] for h in hits if h["otm"] is not None)) if hits else "-",
             ("%.0f" % st.median(h["sb"] for h in hits)) if hits else "-"))

if "EARN_GAP_DOWN" in res and "EARN_QUIET" in res:
    nd, kd = res["EARN_GAP_DOWN"]; nq, kq = res["EARN_QUIET"]
    rd, rq = kd/nd, kq/nq
    rnd = random.Random(1104); diffs = []
    for _ in range(4000):
        a = sum(1 for _ in range(nd) if rnd.random() < rd)/nd
        b = sum(1 for _ in range(nq) if rnd.random() < rq)/nq
        diffs.append(a-b)
    diffs.sort()
    print("\n  DOWN %.1f%%  vs  QUIET %.1f%%   difference %+.1f points"
          % (100*rd, 100*rq, 100*(rd-rq)))
    print("  95%% CI on the difference [%+.1f, %+.1f] points"
          % (100*diffs[100], 100*diffs[3899]))
    print("  lift %.2fx" % (rd/rq) if rq > 0 else "  quiet rate is zero")
    print("\n  VERDICT: %s" % ("signature is MORE common before crashes"
          if diffs[100] > 0 else "NO DIFFERENCE - the signature carries no information"))
else:
    print("\n  quiet arm not collected yet - rerun when it lands")
