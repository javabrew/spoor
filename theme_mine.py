"""PER-THEME: identify with hindsight, strip it, test on a SEALED holdout.

The user's method: select gapped events with hindsight, go name by name,
collect plausible informed suspects, label by theme, then mine with the
hindsight removed and see what is left.

TWO RULES, both learned the hard way today:
  NEVER POOL THE THEMES. An M&A leak, an FDA letter and a guidance cut leave
  different footprints; averaging them destroyed the 193 high-conviction
  trades. Each theme gets its own identification, its own baseline, its own
  everything.
  SEAL THE HOLDOUT FROM THE START. 2023-2025 fits, 2026 scores, both reported
  in one pass. The put signature looked convincing in-sample and inverted.

STEP 1 (hindsight allowed)  rank every put purchase by log(multiple) x
    log(premium) among those that paid, were held to the event and came off
    after it. Take the top N per theme.
STEP 2 (hindsight stripped) describe them on forward-visible features only.
STEP 3 (sealed)             build the score on 2023-2025, apply to 2026 once.

Usage: python3.12 study/spoor/theme_mine.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PANEL = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_theme.csv")
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); gap = {}; theme = {}
for r in csv.DictReader(open(PANEL)):
    oi = f(r["open_interest"])
    k = (r["sym"], r["anchor"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"], iv=f(r["imp_volatility"]))
    gap[k] = f(r["gap"]); theme[k] = r["grp"].rsplit("_", 1)[0]

SOLD = defaultdict(dict)
for (sym, anch, con), days in CON.items():
    for d, rr in days.items():
        if rr["half"] != "PRE" or rr["v"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt > 0: SOLD[(sym, anch, rr["exp"], rr["side"])].setdefault(d, []).append(
            (con, rr["v"], rr["a"]/tt))

ALL = []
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
    pmin = min([oiv(d) for d in post if oiv(d)] or [0])
    held = bool(at is not None and pk and at >= 0.70*pk)
    exited = bool(pk and pmin is not None and pmin <= 0.50*pk)
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"] + rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        prem = rr["v"]*rr["c"]*100
        if prem < 5000: continue
        sb = len(pre)-1-i
        if not (1 <= sb <= 20): continue
        hedged = False
        for wd in [x for x in pre if abs(pre.index(x)-i) <= 1]:
            for (oc, ov, oa) in SOLD[(sym, anch, rr["exp"], "P")].get(wd, []):
                if oc != con and oa <= 0.40 and 0.4 <= ov/max(rr["v"],1) <= 2.5:
                    hedged = True; break
            if hedged: break
        mult = (x1/rr["c"]) if x1 else 0.0
        k = (sym, anch)
        ALL.append(dict(case=k, sym=sym, anch=anch, theme=theme[k], con=con,
            prem=prem, mult=mult, sb=sb, dte=rr["dte"], v=rr["v"], cnt=rr["cnt"],
            clip=rr["v"]/rr["cnt"], ask=rr["a"]/tt, iv=rr["iv"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else 0.0,
            prior=rr["oi"]/max(days[nx[0]]["oi"], 1),
            score=(math.log(mult)*math.log(prem) if (mult > 1 and held and exited
                   and not hedged) else -1.0)))

THEMES = ("DEAL", "MATERIAL", "OFFICER", "REGFD")
print("  %s   %d put purchases, %d cases\n"
      % (PANEL.name, len(ALL), len({t['case'] for t in ALL})))
print("  STEP 1 - high-conviction suspects, PER THEME (hindsight allowed)")
print("  %-12s%9s%10s%12s%12s%14s"
      % ("theme", "cases", "suspects", "% of cases", "med mult", "med prem$"))
TOP = {}
for th in THEMES:
    cs = {t["case"] for t in ALL if t["theme"] == th}
    pool = sorted([t for t in ALL if t["theme"] == th and t["score"] > 0],
                  key=lambda t: -t["score"])
    seen = set(); top = []
    for t in pool:
        if t["case"] in seen: continue
        seen.add(t["case"]); top.append(t)
    TOP[th] = top
    if not top:
        print("  %-12s%9d%10d" % (th, len(cs), 0)); continue
    print("  %-12s%9d%10d%11.0f%%%12.1fx%14s"
          % (th, len(cs), len(top), 100*len(top)/max(len(cs),1),
             st.median(t["mult"] for t in top),
             f"{st.median(t['prem'] for t in top):,.0f}"))

print("\n  STEP 2 - forward-visible description, PER THEME (ratio vs the rest)")
FE = [("prem","premium"),("clip","clip size"),("cnt","prints"),("ask","ask share"),
      ("iv","IV"),("prior","prior OI"),("otm","% OTM"),("dte","dte"),("sb","sessions")]
hdr = "  %-12s" % "theme" + "".join("%11s" % l for _k, l in FE)
print(hdr)
for th in THEMES:
    top = TOP[th]
    if len(top) < 8: continue
    seen = {t["case"] for t in top}
    rest = [t for t in ALL if t["theme"] == th and t["case"] not in seen]
    if len(rest) < 20: continue
    row = "  %-12s" % th
    for k, _l in FE:
        a = st.median(t[k] for t in top); b = st.median(t[k] for t in rest)
        row += "%11s" % (("%.2fx" % (a/b)) if b else "-")
    print(row)
print("\n  (step 3, the sealed 2026 holdout, runs once the collection finishes)")

# ---------------------------------------------------------------------------
print("\n\n  STEP 2b - WITHIN-NAME NORMALISED FEATURES")
print("  today's identification failed because premium and IV are positively")
print("  correlated (expensive options are expensive BECAUSE iv is high), so an")
print("  additive score rewarding high premium and low IV selects trades that")
print("  satisfy neither. Ranking each feature INSIDE the name removes that.\n")
from collections import defaultdict as dd
byname = dd(list)
for t in ALL: byname[t["sym"]].append(t)
for s, ts in byname.items():
    for k, _l in FE:
        v = sorted(x[k] for x in ts)
        n = max(len(v) - 1, 1)
        for x in ts:
            lo, hi = 0, len(v)
            while lo < hi:
                m = (lo + hi)//2
                if v[m] < x[k]: lo = m + 1
                else: hi = m
            x["w_" + k] = lo/n
print("  %-12s%10s" % ("theme", "suspects") + "".join("%11s" % l for _k, l in FE))
print("  %-12s%10s" % ("", "") + "".join("%11s" % "(w-pct)" for _k, _l in FE))
for th in THEMES:
    top = TOP[th]
    if len(top) < 6: continue
    seen = {t["case"] for t in top}
    rest = [t for t in ALL if t["theme"] == th and t["case"] not in seen]
    if len(rest) < 15: continue
    row = "  %-12s%10d" % (th, len(top))
    for k, _l in FE:
        a = st.median(t["w_"+k] for t in top); b = st.median(t["w_"+k] for t in rest)
        row += "%11s" % ("%+.2f" % (a-b))
    print(row)
print("\n  values are the suspects' median within-name percentile MINUS the rest's.")
print("  +0.20 means the suspects sit a fifth of the way higher in that name's own")
print("  distribution. a feature that is really a name characteristic goes to 0.")
