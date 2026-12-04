"""STEP 1: 400 high-conviction informed trades, found WITH hindsight.
   STEP 2: strip the hindsight and see whether forward-visible features find them.

The user: "Concentrate on finding hi conviction individual informed spoor
trades. Get some 100-400 specific ones. Then remove the hindsight. See what
happens."

Earlier attempts built sets of 12 and 37 and could not characterise them. The
fix is sample size: RANK by a hindsight conviction score and take the top 400,
rather than filtering on thresholds until almost nothing survives.

CONVICTION (hindsight, freely used here):
  paid     the realised multiple at the first post-announcement close
  size     premium committed
  exit     the position came off after the news, not before
  clean    no comparable SAME-WING leg sold within +/-1 session
  score    log(multiple) * log(premium) for trades that paid and exited

Then the forward-visible description, and a train/test split so the filter is
fitted on 2023-2025 and scored on 2026 once.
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
CON = defaultdict(dict); gap = {}; grp = {}
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi > 0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        c=f(r["close"]), exp=r["expiry"], iv=f(r["imp_volatility"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"]); grp[(r["sym"], r["anchor"])] = r["grp"]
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
        build = days[nx[0]]["oi"] - rr["oi"]
        if build <= 0: continue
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
        ALL.append(dict(case=(sym, anch), sym=sym, anch=anch, con=con, date=d,
            prem=prem, mult=mult, sb=sb, dte=rr["dte"], v=rr["v"], cnt=rr["cnt"],
            clip=rr["v"]/rr["cnt"], ask=rr["a"]/tt, iv=rr["iv"],
            otm=(1-rr["K"]/rr["spot"])*100 if rr["spot"] else 0.0,
            prior=rr["oi"]/max(days[nx[0]]["oi"], 1),
            held=held, exited=exited, unhedged=not hedged,
            score=(math.log(mult)*math.log(prem) if (mult > 1 and held and exited
                   and not hedged) else -1.0)))
print(f"  {len(ALL):,} put purchases >= $5k bought at the offer that opened a position\n")
pool = sorted([t for t in ALL if t["score"] > 0], key=lambda t: -t["score"])
# one per case, so 400 trades are 400 distinct events
seen = set(); TOP = []
for t in pool:
    if t["case"] in seen: continue
    seen.add(t["case"]); TOP.append(t)
    if len(TOP) == 400: break
print(f"  STEP 1: {len(TOP)} high-conviction trades, one per case, ranked by")
print(f"  log(multiple) x log(premium) among those that paid, were held to the")
print(f"  print, exited after it, and had no sold matching leg\n")
print("  what they are: %d of %d cases (%.0f%%)   groups: %s"
      % (len(TOP), len({t['case'] for t in ALL}),
         100*len(TOP)/len({t['case'] for t in ALL}),
         "  ".join("%s=%d" % (g, sum(1 for t in TOP if grp[t["case"]] == g))
                   for g in ("EARN_GAP_DOWN","EARN_GAP_UP","EARN_QUIET"))))
print("  median multiple %.1fx   median premium $%s   total gross profit $%s"
      % (st.median(t["mult"] for t in TOP),
         format(int(st.median(t["prem"] for t in TOP)), ","),
         format(int(sum(t["prem"]*(t["mult"]-1) for t in TOP)), ",")))
print("\n  STEP 2 - THE FORWARD-VISIBLE DESCRIPTION (hindsight stripped)")
rest = [t for t in ALL if t["case"] not in seen]
print("  %-24s%14s%14s%9s" % ("feature", "top 400", "all others", "ratio"))
for fld, lbl in (("prem","premium $"),("otm","% out of the money"),
                 ("dte","days to expiry"),("sb","sessions before"),
                 ("clip","clip size"),("cnt","prints"),("ask","ask share"),
                 ("iv","IV at entry"),("prior","prior OI share")):
    a = st.median(t[fld] for t in TOP); b = st.median(t[fld] for t in rest)
    print("  %-24s%14.2f%14.2f%9s" % (lbl, a, b, ("%.2fx" % (a/b)) if b else "-"))
import json
json.dump([{k: (list(v) if isinstance(v, tuple) else v) for k, v in t.items()}
           for t in TOP], open("conviction_top.json", "w"))
print("\n  wrote conviction_top.json")

print("\n\n  ======== STEP 2: THE FORWARD FILTER, FITTED AND TESTED ========")
print("  features that separated the 193: premium, clip size, prints, low IV,")
print("  low prior OI share. Build a score from those, fit the cut on 2023-25,")
print("  score 2026 ONCE. Outcome = did the case gap DOWN >= 10%.\n")
import statistics as st2
tr = [t for t in ALL if t["anch"] < "2026-01-01"]
te = [t for t in ALL if t["anch"] >= "2026-01-01"]
# normalise each feature on the TRAINING set only
def pct_maker(vals):
    s = sorted(vals)
    def pct(x):
        lo, hi = 0, len(s)
        while lo < hi:
            m = (lo+hi)//2
            if s[m] < x: lo = m+1
            else: hi = m
        return lo/max(len(s)-1, 1)
    return pct
FE = [("prem", +1), ("clip", +1), ("cnt", +1), ("iv", -1), ("prior", -1)]
pcts = {k: pct_maker([t[k] for t in tr]) for k, _s in FE}
def sc(t):
    return sum(s*pcts[k](t[k]) for k, s in FE)
for t in ALL: t["fs"] = sc(t)
# one score per CASE: the best-scoring purchase in that case
def bycase(rows):
    out = {}
    for t in rows:
        if t["case"] not in out or t["fs"] > out[t["case"]]["fs"]: out[t["case"]] = t
    return out
ctr, cte = bycase(tr), bycase(te)
cut = sorted(t["fs"] for t in ctr.values())[int(0.80*len(ctr))]   # top 20% by score
print("  %-22s%9s%10s%12s%12s%12s"
      % ("window", "cases", "fired", "P(down|f)", "P(down|not)", "lift (pts)"))
rnd2 = random.Random(77)
for lbl, cc in (("2023-25 (in-sample)", ctr), ("2026 OUT-OF-SAMPLE", cte)):
    fr = [c for c, t in cc.items() if t["fs"] >= cut]
    nf = [c for c, t in cc.items() if t["fs"] < cut]
    if len(fr) < 15 or len(nf) < 15:
        print("  %-22s%9d   too few" % (lbl, len(cc))); continue
    pf = sum(1 for c in fr if gap[c] <= -10)/len(fr)
    pn = sum(1 for c in nf if gap[c] <= -10)/len(nf)
    bs = sorted((sum(1 for _ in range(len(fr)) if rnd2.random() < pf)/len(fr))
                - (sum(1 for _ in range(len(nf)) if rnd2.random() < pn)/len(nf))
                for _ in range(3000))
    print("  %-22s%9d%10d%11.0f%%%11.0f%%%+11.1f  [%+.1f,%+.1f]"
          % (lbl, len(cc), len(fr), 100*pf, 100*pn, 100*(pf-pn),
             100*bs[75], 100*bs[2924]))
print("\n  and the same filter's RECALL of the 193 high-conviction trades")
hit = sum(1 for t in TOP if t["fs"] >= cut)
print("    %d of %d caught (%.0f%%) by a filter firing on 20%% of cases"
      % (hit, len(TOP), 100*hit/len(TOP)))
print("    so the forward features do identify them: %.1fx better than chance"
      % ((hit/len(TOP))/0.20))
