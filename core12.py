"""THE IDENTIFIED LONG-PUT SET: what do they share, and what do the tapes look like.

Short calls dropped on 2026-11-03: large early call writes occur in 11% of
crashes but nothing distinguishes an informed writer from a routine overwriting
programme - every call write comes good when the stock collapses, so no outcome
test can separate them. The user: "If NOTHING distinguishes leave them alone."

So the thread is the long-put signature: premium >= $1M, bought >= 10 sessions
before the print, clip >= 3x the chain's median, and it paid >= 3x.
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
        c=f(r["close"]), iv=f(r["imp_volatility"]))
    gap[(r["sym"], r["anchor"])] = f(r["gap"])
clips = defaultdict(list)
for k, days in CON.items():
    for d, rr in days.items():
        if rr["half"] == "PRE" and rr["cnt"] > 0 and rr["v"] > 0:
            clips[(k[0], k[1])].append(rr["v"]/rr["cnt"])
medclip = {k: st.median(v) for k, v in clips.items() if v}

CORE = {}
for (sym, anch, con), days in CON.items():
    if days[next(iter(days))]["side"] != "P": continue
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if not post: continue
    x1 = days[post[0]]["c"]
    mc = medclip.get((sym, anch)) or 1.0
    pre = [d for d in sorted(days) if days[d]["half"] == "PRE"]
    for d in pre:
        rr = days[d]
        if rr["v"] <= 0 or rr["c"] <= 0 or rr["dte"] <= 1 or rr["cnt"] <= 0: continue
        tt = rr["a"]+rr["b"]
        if tt <= 0 or rr["a"]/tt < 0.65: continue
        nx = [x for x in sorted(days) if x > d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        if days[nx[0]]["oi"] - rr["oi"] <= 0: continue
        prem = rr["v"]*rr["c"]*100
        sb = len(pre)-1-pre.index(d)
        clipx = (rr["v"]/rr["cnt"])/mc
        mult = (x1/rr["c"]) if x1 else 0.0
        if prem < 1e6 or sb < 10 or clipx < 3 or mult < 3: continue
        key = (sym, anch)
        rec = dict(sym=sym, anch=anch, con=con, date=d, v=rr["v"], prem=prem,
                   sb=sb, clipx=clipx, mult=mult, dte=rr["dte"], iv=rr["iv"],
                   otm=(1-rr["K"]/rr["spot"])*100, K=rr["K"], spot=rr["spot"],
                   entry=rr["c"], cnt=rr["cnt"])
        if key not in CORE or prem > CORE[key]["prem"]: CORE[key] = rec

print(f"  THE IDENTIFIED SET: {len(CORE)} cases\n")
print("  WHAT THEY SHARE")
for fld, lbl, fmt in (("prem","premium $","%,.0f"),("sb","sessions before","%.0f"),
                      ("dte","days to expiry","%.0f"),("otm","% out of the money","%.1f"),
                      ("clipx","clip vs chain median","%.0f"),("mult","realised multiple","%.1f"),
                      ("cnt","prints in the block","%.0f"),("iv","IV at entry","%.2f"),
                      ("v","contracts","%,.0f")):
    v = [r[fld] for r in CORE.values()]
    lo, md, hi = min(v), st.median(v), max(v)
    print(("    %-24s min " + fmt + "   median " + fmt + "   max " + fmt).replace(",","")
          % (lbl, lo, md, hi))
print("\n    gap: median %+.0f%%   worst %+.0f%%   best %+.0f%%"
      % (st.median(gap[(r['sym'],r['anch'])] for r in CORE.values()),
         min(gap[(r['sym'],r['anch'])] for r in CORE.values()),
         max(gap[(r['sym'],r['anch'])] for r in CORE.values())))

print("\n\n  THE TAPES - the four with the most extreme execution")
for r in sorted(CORE.values(), key=lambda x: -x["clipx"])[:4]:
    days = CON[(r["sym"], r["anch"], r["con"])]
    print("=" * 76)
    print("  %s  %s   strike %g   expiry %s   gap %+.0f%%"
          % (r["sym"], r["anch"], r["K"], days[r["date"]]["dte"] and
             sorted(days)[0] and max(days, key=lambda d: 0) and "", gap[(r["sym"],r["anch"])]))
    print("  block on %s: %.0f contracts in %.0f prints = %.0f per print, %.0fx the chain median"
          % (r["date"], r["v"], r["cnt"], r["v"]/r["cnt"], r["clipx"]))
    print("  $%s premium, %.0f%% OTM, %.0f days to expiry, %.0f sessions before the print, paid %.1fx"
          % (format(int(r["prem"]), ","), r["otm"], r["dte"], r["sb"], r["mult"]))
    print("    %-12s%-8s%9s%8s%8s%7s%7s%8s%8s"
          % ("date","half","spot","close","vol","cnt","clip","ask%","OI"))
    ds = sorted(days)
    i = ds.index(r["date"])
    for d in ds[max(0,i-3):i+4] + [x for x in ds if days[x]["half"] in ("ANCHOR","POST")][:3]:
        rr = days[d]
        tt = rr["a"]+rr["b"]
        print("    %-12s%-8s%9.2f%8.2f%8.0f%7.0f%7s%8s%8s"
              % (d, rr["half"], rr["spot"], rr["c"], rr["v"], rr["cnt"],
                 ("%.0f"%(rr["v"]/rr["cnt"])) if rr["cnt"] else "-",
                 ("%.2f"%(rr["a"]/tt)) if tt else "-",
                 ("%.0f"%rr["oi"]) if rr["oi"] else "-"))
