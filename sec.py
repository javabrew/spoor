"""THE ENFORCEMENT SCREEN. Find the trader who knew and got paid.

The user: "work as SEC rep whos goal is to find informed that made $".

An insider-trading referral does not rest on size. It rests on a position being
OUT OF CHARACTER, UNHEDGED, TIMED to the news, and CASHED OUT once the news is
public. So the markers are:

  1 VIRGIN        the contract was nearly dormant - open interest before the
                  purchase under 20% of what it became. A brand-new strike
                  suddenly bought in size has no portfolio explanation.
  2 LIFTED        bought at the offer (ask share >= 0.65) and open interest
                  rose - opened, not closed, and the buyer was the aggressor
  3 TIMED         within 1-10 sessions of the announcement. Earlier than that
                  and nobody has the number yet; later and it is public.
  4 UNHEDGED      no comparable position on the other wing or another strike in
                  the same expiry - not a spread, not a collar, not a roll
  5 CASHED OUT    open interest falls by >= 50% of the build within 3 sessions
                  of the announcement - they took the money and left
  6 PAID          >= 3x on the entry premium at the first post-event close
  7 MATERIAL      >= $100k of premium. Below that there is no case worth making.

Each marker is reported separately so the ladder is visible.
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

# everything bought at the offer that opened a position
CAND = []
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 2 or not post: continue
    x1 = days[post[0]]["c"]
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        build = days[nx[0]]["oi"] - rr["oi"]
        if build <= 0: continue
        prem = rr["v"]*rr["c"]*100
        sb = len(pre)-1-i
        peak = max([days[x]["oi"] for x in pre if days[x]["oi"] is not None] or [0])
        p3 = [days[x]["oi"] for x in post[:3] if days[x]["oi"] is not None]
        CAND.append(dict(sym=sym, anch=anch, con=con, date=d, exp=rr["exp"],
            v=rr["v"], cnt=rr["cnt"], prem=prem, sb=sb, build=build,
            oi_before=rr["oi"], peak=peak,
            cashed=((peak - min(p3))/build if (p3 and build > 0) else 0.0),
            mult=(x1/rr["c"]) if x1 else 0.0, dte=rr["dte"], entry=rr["c"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else None,
            K=rr["K"], spot=rr["spot"],
            virgin=(rr["oi"] < 0.20*max(days[nx[0]]["oi"], 1))))

# marker 4: unhedged - no other large position in the same expiry, same case
bycase_exp = defaultdict(list)
for (sym, anch, con), days in CON.items():
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    if not pre: continue
    ois = [days[d]["oi"] for d in pre if days[d]["oi"] is not None]
    if not ois: continue
    bycase_exp[(sym, anch, days[pre[0]]["exp"])].append(
        (con, max(ois) - ois[0], days[pre[0]]["side"]))
for c in CAND:
    others = [o for o in bycase_exp.get((c["sym"], c["anch"], c["exp"]), [])
              if o[0] != c["con"] and 0.5 <= o[1]/max(c["build"], 1) <= 2.0]
    c["unhedged"] = not others

print(f"  put purchases that opened a position before a crash: {len(CAND):,}")
print(f"  in {len({(c['sym'],c['anch']) for c in CAND})} cases\n")
print("  THE ENFORCEMENT LADDER")
print("  %-44s%9s%8s%9s" % ("marker", "trades", "cases", "% crashes"))
nc = len({(c["sym"], c["anch"]) for c in CAND})
def rung(lbl, pred):
    g = [c for c in CAND if pred(c)]
    cs = {(c["sym"], c["anch"]) for c in g}
    print("  %-44s%9d%8d%8.0f%%" % (lbl, len(g), len(cs), 100*len(cs)/nc))
    return g
rung("7 MATERIAL   premium >= $100k", lambda c: c["prem"] >= 1e5)
rung("+ 6 PAID     >= 3x", lambda c: c["prem"] >= 1e5 and c["mult"] >= 3)
rung("+ 3 TIMED    1-10 sessions before", lambda c: c["prem"] >= 1e5 and c["mult"] >= 3 and 1 <= c["sb"] <= 10)
rung("+ 1 VIRGIN   OI before < 20% of after", lambda c: c["prem"] >= 1e5 and c["mult"] >= 3 and 1 <= c["sb"] <= 10 and c["virgin"])
rung("+ 4 UNHEDGED no matching leg, same expiry", lambda c: c["prem"] >= 1e5 and c["mult"] >= 3 and 1 <= c["sb"] <= 10 and c["virgin"] and c["unhedged"])
ref = rung("+ 5 CASHED OUT >=50% within 3 sessions  <- REFERRALS",
           lambda c: c["prem"] >= 1e5 and c["mult"] >= 3 and 1 <= c["sb"] <= 10
           and c["virgin"] and c["unhedged"] and c["cashed"] >= 0.50)

print("\n  THE REFERRAL LIST - largest premium per case")
seen = {}
for c in ref:
    k = (c["sym"], c["anch"])
    if k not in seen or c["prem"] > seen[k]["prem"]: seen[k] = c
print("  %-6s%-11s%7s%-13s%8s%6s%7s%6s%6s%11s%7s%8s"
      % ("sym","anchor","gap","contract","vol","prnts","otm%","dte","sess","prem $","mult","cashed"))
for k in sorted(seen, key=lambda k: -seen[k]["prem"]):
    c = seen[k]
    print("  %-6s%-11s%+7.0f%-13s%8.0f%6.0f%7.1f%6.0f%6d%11.0f%6.1fx%7.0f%%"
          % (c["sym"], c["anch"], gap[k], c["con"][-12:], c["v"], c["cnt"],
             c["otm"], c["dte"], c["sb"], c["prem"], c["mult"], 100*c["cashed"]))
print(f"\n  {len(seen)} referrals from {nc} crashes = {100*len(seen)/nc:.0f}%")
if seen:
    print("  total premium committed $%s   total gross profit $%s"
          % (format(int(sum(c['prem'] for c in seen.values())), ","),
             format(int(sum(c['prem']*(c['mult']-1) for c in seen.values())), ",")))

print("\n\n  ======== WHAT IS THE MATCHING LEG? ========")
print("  94% of virgin, timed, paid, material put purchases have a comparable")
print("  position in the same expiry. Same wing = a vertical. Other wing = a")
print("  strangle or risk reversal. Either way it is a STRUCTURE, not a bet,")
print("  and the realised multiple I reported assumes an outright long.\n")
q = [c for c in CAND if c["prem"] >= 1e5 and c["mult"] >= 3
     and 1 <= c["sb"] <= 10 and c["virgin"]]
samew = otherw = none = 0
examples = []
for c in q:
    others = [o for o in bycase_exp.get((c["sym"], c["anch"], c["exp"]), [])
              if o[0] != c["con"] and 0.5 <= o[1]/max(c["build"], 1) <= 2.0]
    if not others: none += 1; continue
    sw = [o for o in others if o[2] == "P"]
    if sw: samew += 1
    else: otherw += 1
    if len(examples) < 8:
        examples.append((c, others[:2], "same wing (vertical)" if sw else "other wing"))
print("  of %d qualifying purchases:" % len(q))
print("    matching leg SAME wing (a put vertical) : %d  (%.0f%%)" % (samew, 100*samew/len(q)))
print("    matching leg OTHER wing (call involved) : %d  (%.0f%%)" % (otherw, 100*otherw/len(q)))
print("    genuinely outright                      : %d  (%.0f%%)" % (none, 100*none/len(q)))
print("\n  examples of the structures")
print("  %-6s%-11s%-13s%9s   %s" % ("sym","anchor","contract","build","matching legs in the same expiry"))
for c, o, lbl in examples:
    print("  %-6s%-11s%-13s%9.0f   %s"
          % (c["sym"], c["anch"], c["con"][-12:], c["build"],
             ", ".join("%s(%s %.0f)" % (x[0][-9:], x[2], x[1]) for x in o) + "  " + lbl))
