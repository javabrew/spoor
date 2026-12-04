"""Build a BLIND direction test. Pre-event features only; symbol, date and
outcome stripped into a sealed file. Natural base rate, NOT balanced.
"""
import csv, json, math, random, statistics as st
from collections import defaultdict

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open("panel_sched.csv")):
    k = (r["sym"], r["anchor"])
    if r.get("half") != "PRE":
        if "gap" in r:
            try: gap[k] = float(r["gap"])
            except (TypeError, ValueError): pass
        continue
    try:
        gap[k] = float(r["gap"])
        CON[k].setdefault(r["date"], []).append(dict(
            side=r["side"], v=float(r["volume"] or 0), cnt=float(r["count"] or 0),
            a=float(r["ask_volume"] or 0), b=float(r["bid_volume"] or 0),
            c=float(r["close"] or 0), K=float(r["strike"] or 0),
            S=float(r["spot"] or 0), iv=float(r["imp_volatility"] or 0),
            oi=float(r["open_interest"] or 0), dte=float(r["dte"] or 0)))
    except (TypeError, ValueError):
        continue

def feat(days):
    ds = sorted(days)
    if len(ds) < 5: return None
    def prem(sel, dd): return sum(x["v"]*x["c"]*100 for d in dd for x in days[d] if sel(x))
    P = lambda x: x["side"] == "P"; C = lambda x: x["side"] == "C"
    late, early = ds[-3:], ds[:-3]
    pl, cl = prem(P, late), prem(C, late)
    pe, ce = prem(P, early), prem(C, early)
    allr = [x for d in ds for x in days[d] if x["v"] > 0 and x["cnt"] > 0]
    if not allr or (pl+cl) <= 0: return None
    big = max(allr, key=lambda x: x["v"]/x["cnt"])
    ivs = [x["iv"] for x in allr if x["iv"] > 0]
    def ask(sel):
        aa = sum(x["a"] for x in allr if sel(x)); bb = sum(x["b"] for x in allr if sel(x))
        return 100*aa/(aa+bb) if aa+bb else float("nan")
    spot = st.median([x["S"] for x in allr if x["S"] > 0] or [0])
    return dict(
        ramp = (pl/max(pe,1)) / max((cl/max(ce,1)), 1e-9) if ce > 0 and pe > 0 else float("nan"),
        prem_ramp = (pl+cl)/max(pe+ce, 1),
        pc = pl/cl if cl > 0 else float("nan"),
        big_clip = big["v"]/big["cnt"], big_side = big["side"],
        big_otm = 100*(1 - big["K"]/big["S"]) if big["S"] else float("nan"),
        ask_p = ask(P), ask_c = ask(C),
        iv = st.median(ivs) if ivs else float("nan"),
        nstrike = len({x["K"] for x in allr}),
        spot = spot, sessions = len(ds))

pool = []
for k, days in CON.items():
    f = feat(days)
    if f and k in gap and abs(gap[k]) >= 5: pool.append((k, f, gap[k]))
rnd = random.Random(20261107)
rnd.shuffle(pool)
sel = pool[:40]
print("  pool %d cases, drew %d" % (len(pool), len(sel)))

with open("blind_display.txt", "w") as d, open("blind_answers.csv", "w", newline="") as a:
    w = csv.writer(a); w.writerow(["id", "sym", "anchor", "gap"])
    d.write("  BLIND DIRECTION TEST - pre-event features only. UP or DOWN?\n")
    d.write("  ramp = (put premium last3/earlier) / (call premium last3/earlier)\n")
    d.write("  prem_ramp = total option premium last3 / earlier.  pc = put$/call$\n")
    d.write("  ask_p / ask_c = %% of signed volume at the ASK, puts / calls\n\n")
    d.write("  %-5s%8s%10s%8s%8s%6s%8s%8s%8s%7s%8s%6s\n" % (
        "id","ramp","premramp","pc","bigclip","side","bigOTM","ask_p","ask_c","iv","spot","nK"))
    for i, (k, f, g) in enumerate(sel, 1):
        w.writerow([i, k[0], k[1], g])
        d.write("  %-5d%8.2f%10.2f%8.2f%8.0f%6s%8.1f%8.1f%8.1f%7.2f%8.0f%6d\n" % (
            i, f["ramp"], f["prem_ramp"], f["pc"], f["big_clip"], f["big_side"],
            f["big_otm"], f["ask_p"], f["ask_c"], f["iv"], f["spot"], f["nstrike"]))
print("  wrote blind_display.txt and blind_answers.csv (SEALED - do not read)")
