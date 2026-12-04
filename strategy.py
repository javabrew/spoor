"""THE ACTUAL P&L OF BUYING THE SIGNATURE PUT. Every fire, not just winners.

The user: "I would pay 600/month if I could get 3600 out of it." So the question
is expected return per trade x number of trades.

Rule: when the signature fires, buy that put at that session's CLOSE. Sell at
the FIRST POST-ANNOUNCEMENT close. No selection on outcome - fires followed by
quiet quarters and rallies are losses and are all included.

Closes are mid-ish marks, so this is OPTIMISTIC: it ignores the bid-ask spread,
which on these contracts is wide. Reported with a spread haircut too.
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
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"])
    grp[(r["sym"], r["anchor"])] = r["grp"]; gap[(r["sym"], r["anchor"])] = f(r["gap"])

TR = []
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    anc = [d for d in sorted(days) if days[d]["half"] == "ANCHOR"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2 or not post: continue
    x1 = days[post[0]]["c"]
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
        if not (1 <= sb <= 15): continue
        TR.append(dict(case=(sym, anch), sym=sym, grp=grp[(sym, anch)],
            entry=rr["c"], exitp=(x1 if x1 else 0.0), gap=gap[(sym, anch)]))

# one trade per case: the largest-premium fire, to avoid double counting
bycase = {}
for t in TR:
    if t["case"] not in bycase or t["entry"] > bycase[t["case"]]["entry"]:
        bycase[t["case"]] = t
trades = list(bycase.values())
print(f"  {len(TR):,} fires collapsed to {len(trades)} trades (one per case)\n")
print("  %-18s%8s%11s%11s%11s%10s"
      % ("group", "trades", "mean ret", "median", "% winners", "total $"))
for g in ("EARN_GAP_DOWN", "EARN_GAP_UP", "EARN_QUIET"):
    s = [t for t in trades if t["grp"] == g]
    if not s: continue
    r = [(t["exitp"]-t["entry"])/t["entry"] for t in s]
    print("  %-18s%8d%10.0f%%%10.0f%%%10.0f%%%10s"
          % (g, len(s), 100*st.mean(r), 100*st.median(r),
             100*sum(1 for x in r if x > 0)/len(r), ""))

print("\n  THE WHOLE STRATEGY - every fire, weighted by how often each group occurs")
pdn, pup, pqt = 0.125, 0.128, 0.746
fr = {}
for g, p in (("EARN_GAP_DOWN", pdn), ("EARN_GAP_UP", pup), ("EARN_QUIET", pqt)):
    s = [t for t in trades if t["grp"] == g]
    if not s: continue
    fr[g] = (p, [(t["exitp"]-t["entry"])/t["entry"] for t in s])
tot = sum(p for p, _ in fr.values())
mean_w = sum(p*st.mean(r) for p, r in fr.values())/tot
print(f"  population-weighted mean return per trade: {100*mean_w:+.1f}%")
for hc, l in ((0.0,"no spread cost"),(0.05,"5% round-trip spread"),
              (0.10,"10%"),(0.20,"20%"),(0.30,"30%")):
    m = sum(p*st.mean([x-hc for x in r]) for p, r in fr.values())/tot
    print("    after %-24s%+7.1f%% per trade" % (l, 100*m))
print("\n  SCALE: the signature fires on ~30%% of earnings events.")
print("  ~3,265 optionable earnings events a year -> ~980 trades a year.")
for hc in (0.0, 0.10, 0.20):
    m = sum(p*st.mean([x-hc for x in r]) for p, r in fr.values())/tot
    for risk in (1000, 5000):
        print("    at %2.0f%% spread, $%s risked per trade: $%s a year"
              % (100*hc, format(risk, ","), format(int(980*risk*m), ",")))
