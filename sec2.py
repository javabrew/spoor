"""ENFORCEMENT SCREEN v2 - UNHEDGED tested properly.

v1 disqualified a purchase whenever a comparable-sized BUILD existed at another
strike in the same expiry. That is wrong: open interest rises on BOTH legs of a
vertical, so a build next door is equally consistent with our trader SELLING it
(a spread) or with somebody else BUYING it (not a hedge at all - and if it was
bought, the combined position is a LARGER outright bet, not a smaller one).

v2 disqualifies only when the matching leg was actually SOLD - ask share <= 0.40
on the same session or either adjacent one, same expiry, same wing, comparable
size. That is a vertical. Everything else is left standing.

Windows also widened to what an investigator would actually use: 1-15 sessions
before the news, and the exit allowed 5 sessions (booking lag plus a weekend).
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"])
    gap[(r["sym"], r["anchor"])] = f(r["gap"])

# index every contract-session's sold volume, for the hedge test
SOLD = defaultdict(dict)       # (sym,anch,exp,side) -> {date: [(con, v, askshare)]}
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE" or rr["v"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0: continue
        SOLD[(sym, anch, rr["exp"], rr["side"])].setdefault(d, []).append(
            (con, rr["v"], rr["a"]/tt))

CAND = []
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2 or not post: continue
    x1 = days[post[0]]["c"]
    alld = sorted(days)
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in alld if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        build = days[nx[0]]["oi"] - rr["oi"]
        if build <= 0: continue
        prem = rr["v"]*rr["c"]*100
        peak = max([days[x]["oi"] for x in pre if days[x]["oi"] is not None] or [0])
        p5 = [days[x]["oi"] for x in post[:5] if days[x]["oi"] is not None]
        # UNHEDGED v2: was a comparable SAME-WING leg SOLD within +/-1 session?
        hedged = False
        win = [x for x in pre if abs(pre.index(x) - i) <= 1]
        for wd in win:
            for (ocon, ov, oask) in SOLD[(sym, anch, rr["exp"], "P")].get(wd, []):
                if ocon == con: continue
                if oask <= 0.40 and 0.4 <= ov/max(rr["v"], 1) <= 2.5:
                    hedged = True; break
            if hedged: break
        CAND.append(dict(sym=sym, anch=anch, con=con, date=d, v=rr["v"],
            cnt=rr["cnt"], prem=prem, sb=len(pre)-1-i, build=build,
            mult=(x1/rr["c"]) if x1 else 0.0, dte=rr["dte"], entry=rr["c"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else None, K=rr["K"],
            cashed=((peak - min(p5))/build if (p5 and build > 0) else 0.0),
            virgin=(rr["oi"] < 0.20*max(days[nx[0]]["oi"], 1)),
            unhedged=not hedged))

nc = len({(c["sym"], c["anch"]) for c in CAND})
print(f"  put purchases that opened a position: {len(CAND):,} in {nc} crashes\n")
print("  ENFORCEMENT LADDER v2")
print("  %-46s%9s%8s%9s" % ("marker", "trades", "cases", "% crashes"))
def rung(lbl, pred):
    g = [c for c in CAND if pred(c)]
    cs = {(c["sym"], c["anch"]) for c in g}
    print("  %-46s%9d%8d%8.0f%%" % (lbl, len(g), len(cs), 100*len(cs)/nc))
    return g
B = lambda c: c["prem"] >= 1e5
P = lambda c: c["mult"] >= 3
T = lambda c: 1 <= c["sb"] <= 15
V = lambda c: c["virgin"]
U = lambda c: c["unhedged"]
X = lambda c: c["cashed"] >= 0.50
rung("MATERIAL  >= $100k", B)
rung("+ PAID    >= 3x", lambda c: B(c) and P(c))
rung("+ TIMED   1-15 sessions before", lambda c: B(c) and P(c) and T(c))
rung("+ VIRGIN  OI before < 20% of after", lambda c: B(c) and P(c) and T(c) and V(c))
rung("+ UNHEDGED v2 (no SOLD matching leg)", lambda c: B(c) and P(c) and T(c) and V(c) and U(c))
ref = rung("+ CASHED OUT >=50% within 5 sess  <- REFERRALS",
           lambda c: B(c) and P(c) and T(c) and V(c) and U(c) and X(c))

seen = {}
for c in ref:
    k = (c["sym"], c["anch"])
    if k not in seen or c["prem"] > seen[k]["prem"]: seen[k] = c
print(f"\n  THE REFERRAL LIST - {len(seen)} cases of {nc} crashes ({100*len(seen)/nc:.0f}%)")
print("  %-6s%-11s%7s%-13s%8s%6s%7s%6s%6s%11s%7s%8s"
      % ("sym","anchor","gap","contract","vol","prnts","otm%","dte","sess","prem $","mult","cashed"))
for k in sorted(seen, key=lambda k: -seen[k]["prem"]):
    c = seen[k]
    print("  %-6s%-11s%+7.0f%-13s%8.0f%6.0f%7.1f%6.0f%6d%11.0f%6.1fx%7.0f%%"
          % (c["sym"], c["anch"], gap[k], c["con"][-12:], c["v"], c["cnt"],
             c["otm"], c["dte"], c["sb"], c["prem"], c["mult"], 100*c["cashed"]))
if seen:
    print("\n  total premium $%s   gross profit (single leg) $%s"
          % (format(int(sum(c['prem'] for c in seen.values())), ","),
             format(int(sum(c['prem']*(c['mult']-1) for c in seen.values())), ",")))
    print("  median: %.0f%% OTM, %.0f dte, %.0f sessions before, %.1fx"
          % (st.median(c["otm"] for c in seen.values()),
             st.median(c["dte"] for c in seen.values()),
             st.median(c["sb"] for c in seen.values()),
             st.median(c["mult"] for c in seen.values())))
