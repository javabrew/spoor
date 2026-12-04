"""BLIND test, INDIVIDUAL prints - no case aggregates anywhere.

The user, repeatedly: "Traces are highly individual", "Try not to aggregate
look for individual spoors". Case-level ask share was 0.513 vs 0.513 flat while
contract-days separated +18.8pt, so every number here is per CONTRACT-DAY.

Per case: the 5 most notable individual contract-days, ranked by premium.
Shown for each: span (sessions before the anchor), side, strike, %OTM, clip
(volume/count), volume, THAT ROW'S ask share, dOI = OI(d+1)-OI(d), IV, dte.
No case-level ramp, no put/call ratio, no median IV.
"""
import csv, random
from collections import defaultdict

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open("panel_sched.csv")):
    k = (r["sym"], r["anchor"])
    try: gap[k] = float(r["gap"])
    except (TypeError, ValueError): pass
    if r.get("half") != "PRE": continue
    try:
        CON[k].setdefault((r["contract"], r["side"], float(r["strike"]), r["expiry"]), {})[r["date"]] = dict(
            v=float(r["volume"] or 0), cnt=float(r["count"] or 0),
            a=float(r["ask_volume"] or 0), b=float(r["bid_volume"] or 0),
            c=float(r["close"] or 0), S=float(r["spot"] or 0),
            iv=float(r["imp_volatility"] or 0), oi=float(r["open_interest"] or 0),
            dte=float(r["dte"] or 0))
    except (TypeError, ValueError): continue

used = set()
try:
    for r in csv.DictReader(open("blind_answers.csv")): used.add((r["sym"], r["anchor"]))
except FileNotFoundError: pass

def prints(cons):
    alld = sorted({d for days in cons.values() for d in days})
    if len(alld) < 5: return None
    last = alld[-1]
    out = []
    for (con, side, K, exp), days in cons.items():
        ds = sorted(days)
        for i, d in enumerate(ds):
            x = days[d]
            if x["v"] <= 0 or x["cnt"] <= 0 or x["c"] <= 0 or x["S"] <= 0: continue
            tt = x["a"] + x["b"]
            nxt = ds[i+1] if i+1 < len(ds) else None
            doi = (days[nxt]["oi"] - x["oi"]) if (nxt and days[nxt]["oi"] > 0 and x["oi"] > 0) else None
            out.append(dict(
                span=alld.index(last) - alld.index(d) + 1,
                side=side, K=K, otm=100*(1 - K/x["S"]) * (1 if side == "P" else -1),
                clip=x["v"]/x["cnt"], v=x["v"], prem=x["v"]*x["c"]*100,
                ask=(100*x["a"]/tt) if tt else None, doi=doi, iv=x["iv"], dte=x["dte"],
                spot=x["S"]))
    if not out: return None
    out.sort(key=lambda r: -r["prem"])
    return out[:5]

pool = []
for k, cons in CON.items():
    if k in used or k not in gap or abs(gap[k]) < 5: continue
    p = prints(cons)
    if p and len(p) == 5: pool.append((k, p, gap[k]))
rnd = random.Random(777); rnd.shuffle(pool)
sel = pool[:25]
print("  pool %d unused cases, drew %d" % (len(pool), len(sel)))

with open("blind2_display.txt", "w") as d, open("blind2_answers.csv", "w", newline="") as a:
    w = csv.writer(a); w.writerow(["id","sym","anchor","gap"]); 
    d.write("  BLIND TEST 2 - INDIVIDUAL CONTRACT-DAYS ONLY. No case aggregates.\n")
    d.write("  span = sessions before the event.  otm: + = OTM for that side.\n")
    d.write("  clip = contracts per trade.  ask = %% of signed volume at the ask,\n")
    d.write("  FOR THAT ROW.  dOI = next session's OI minus this one's.\n")
    for i, (k, ps, g) in enumerate(sel, 1):
        w.writerow([i, k[0], k[1], g])
        d.write("\n  CASE %d   spot ~%.0f\n" % (i, ps[0]["spot"]))
        d.write("    %-6s%5s%8s%8s%8s%9s%10s%8s%9s%6s\n" % (
            "span","sd","strike","otm%","clip","volume","prem$k","ask%","dOI","dte"))
        for r in ps:
            d.write("    %-6d%5s%8.0f%8.1f%8.0f%9.0f%10.0f%8s%9s%6.0f\n" % (
                r["span"], r["side"], r["K"], r["otm"], r["clip"], r["v"],
                r["prem"]/1000,
                ("%.0f" % r["ask"]) if r["ask"] is not None else "-",
                ("%+.0f" % r["doi"]) if r["doi"] is not None else "-",
                r["dte"]))
print("  wrote blind2_display.txt + blind2_answers.csv (SEALED)")
