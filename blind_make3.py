"""BLIND test 3. Individual contract-days, ABSTENTION ALLOWED, precision scored.
Excludes every case used in tests 1 and 2. open% = dOI/volume: +100 = the trade
OPENED positions, -100 = it CLOSED them. A spoor must be opening.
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
for fn in ("blind_answers.csv", "blind2_answers.csv"):
    try:
        for r in csv.DictReader(open(fn)): used.add((r["sym"], r["anchor"]))
    except FileNotFoundError: pass
def prints(cons, topn=6):
    alld = sorted({d for days in cons.values() for d in days})
    if len(alld) < 5: return None
    last = alld[-1]; out = []
    for (con, side, K, exp), days in cons.items():
        ds = sorted(days)
        for i, d in enumerate(ds):
            x = days[d]
            if x["v"] <= 0 or x["cnt"] <= 0 or x["c"] <= 0 or x["S"] <= 0: continue
            tt = x["a"] + x["b"]; nxt = ds[i+1] if i+1 < len(ds) else None
            doi = (days[nxt]["oi"] - x["oi"]) if (nxt and days[nxt]["oi"] > 0 and x["oi"] > 0) else None
            out.append(dict(span=alld.index(last)-alld.index(d)+1, side=side, K=K,
                otm=100*(1-K/x["S"])*(1 if side=="P" else -1), clip=x["v"]/x["cnt"],
                v=x["v"], prem=x["v"]*x["c"]*100, ask=(100*x["a"]/tt) if tt else None,
                opn=(100*doi/x["v"]) if (doi is not None and x["v"]) else None,
                iv=x["iv"], dte=x["dte"], spot=x["S"]))
    if len(out) < topn: return None
    out.sort(key=lambda r: -r["prem"]); return out[:topn]
pool = []
for k, cons in CON.items():
    if k in used or k not in gap or abs(gap[k]) < 5: continue
    p = prints(cons)
    if p: pool.append((k, p, gap[k]))
rnd = random.Random(31337); rnd.shuffle(pool); sel = pool[:60]
print("  pool %d unused cases, drew %d" % (len(pool), len(sel)))
with open("blind3_display.txt","w") as d, open("blind3_answers.csv","w",newline="") as a:
    w = csv.writer(a); w.writerow(["id","sym","anchor","gap"])
    d.write("  BLIND 3 - individual contract-days. ABSTENTION ALLOWED.\n")
    d.write("  span = sessions before event. otm: + = OTM for that side.\n")
    d.write("  ask%% = that row's share of signed volume at the ask.\n")
    d.write("  open%% = dOI/volume: +100 opened positions, -100 closed them.\n")
    for i,(k,ps,g) in enumerate(sel,1):
        w.writerow([i,k[0],k[1],g])
        d.write("\n  CASE %d  spot ~%.0f\n" % (i, ps[0]["spot"]))
        d.write("    %-5s%4s%8s%7s%7s%8s%9s%6s%7s%5s\n" % ("span","sd","strike","otm%","clip","volume","prem$k","ask%","open%","dte"))
        for r in ps:
            d.write("    %-5d%4s%8.0f%7.1f%7.0f%8.0f%9.0f%6s%7s%5.0f\n" % (
                r["span"], r["side"], r["K"], r["otm"], r["clip"], r["v"], r["prem"]/1000,
                ("%.0f" % r["ask"]) if r["ask"] is not None else "-",
                ("%+.0f" % r["opn"]) if r["opn"] is not None else "-", r["dte"]))
print("  wrote blind3_display.txt (60 cases) + blind3_answers.csv SEALED")
