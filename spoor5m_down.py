"""IDENTIFY inside the DOWN cases only. Put PURCHASES.

The user: "If they GAPPED up, you don't even look for put purchases. You only
look for those in DOWN cases." Correct - the identification step uses the
outcome to choose where to look. Put buying in an UP case is by definition not
informed, so it belongs in the comparison, never in the search.

So: within the gapped-DOWN cases, rank every one-sided put PURCHASE bar by how
far it stands out from its own contract and its own chain, and read them.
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
R = defaultdict(list); gap = {}
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["date"] >= r["anchor"]: continue
    k = (r["sym"], r["anchor"]); gap[k] = f(r["gap"]); R[k].append(r)
DOWN = [k for k in R if gap[k] <= -10]
UP   = [k for k in R if gap[k] >= 10]
print("  %d DOWN cases, %d UP cases\n" % (len(DOWN), len(UP)))

def hits(cases, want_buy=True):
    out = []
    for k in cases:
        rs = R[k]
        puts = [r for r in rs if r["side"] == "P" and f(r["volume"]) > 0]
        if len(puts) < 20: continue
        allv = [f(r["volume"]) for r in rs if f(r["volume"]) > 0]
        cm = st.median(allv)
        bycon = defaultdict(list)
        for r in puts: bycon[r["contract"]].append(r)
        for con, cr in bycon.items():
            med = st.median([f(x["volume"]) for x in cr])
            for x in cr:
                v = f(x["volume"]); a = f(x["ask_volume"]); b = f(x["bid_volume"])
                if v < 100 or a+b <= 0: continue
                ask = a/(a+b)
                if want_buy and ask < 0.75: continue
                if not want_buy and ask > 0.25: continue
                out.append(dict(case=k, con=con, ts=x["ts"], vol=v, ask=ask,
                    K=f(x["strike"]), spot=f(x["spot"]) if "spot" in x else 0.0,
                    c=f(x["close"]), oi=f(x["open_interest"]),
                    x_con=v/max(med,1), x_chain=v/max(cm,1),
                    score=(v/max(med,1))*(v/max(cm,1))))
    out.sort(key=lambda h: -h["score"])
    return out

hd = hits(DOWN, True)
print("  PUT PURCHASES inside DOWN cases: %d one-sided bars >=100 in %d of %d cases"
      % (len(hd), len({h['case'] for h in hd}), len(DOWN)))
print("\n  %-6s%-11s%7s%-13s%-17s%8s%7s%10s%10s%9s"
      % ("sym","anchor","gap","contract","timestamp","vol","ask%","x its con","x chain","% OTM"))
seen=set()
for h in hd:
    if h["case"] in seen: continue
    seen.add(h["case"])
    otm = (1-h["K"]/h["spot"])*100 if h["spot"] else 0.0
    print("  %-6s%-11s%+7.0f%-13s%-17s%8.0f%7.2f%10.0f%10.0f%8.1f%%"
          % (h["case"][0], h["case"][1], gap[h["case"]], h["con"][-12:],
             h["ts"][:16].replace("T"," "), h["vol"], h["ask"],
             h["x_con"], h["x_chain"], otm))
    if len(seen) >= 15: break
hu = hits(UP, True)
print("\n  THE SAME SEARCH IN UP CASES (the false positives)")
print("    DOWN: %d cases of %d have a put-buy bar >=%s x its chain"
      % (len({h['case'] for h in hd if h['x_chain']>=500}), len(DOWN), "500"))
print("    UP  : %d cases of %d" % (len({h['case'] for h in hu if h['x_chain']>=500}), len(UP)))
for thr in (100,250,500,1000,2000):
    d=len({h['case'] for h in hd if h['x_chain']>=thr}); u=len({h['case'] for h in hu if h['x_chain']>=thr})
    print("    x_chain >= %-6d  DOWN %2d/%d (%2.0f%%)   UP %2d/%d (%2.0f%%)   ratio %.2fx"
          % (thr,d,len(DOWN),100*d/len(DOWN),u,len(UP),100*u/len(UP),
             (d/len(DOWN))/(u/len(UP)) if u else 0))
