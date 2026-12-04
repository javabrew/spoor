"""FIND INDIVIDUAL 5-MINUTE TRACKS. Not aggregates.

What a spoor should look like at 5 minutes and cannot look like in a daily bar:
a SINGLE bar carrying volume far beyond anything else that contract or that
chain did, one-sided, in a strike that was quiet before it, and then silence.

Ranks every pre-event 5-minute put bar by how far it stands out from its own
contract AND its own chain, and prints the extremes with their surroundings.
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
R = defaultdict(list); gap = {}; grp = {}
for r in csv.DictReader(open(H / "panel_parts.csv")):
    if r["date"] >= r["anchor"]: continue
    k = (r["sym"], r["anchor"])
    gap[k] = f(r["gap"]); grp[k] = r["grp"]
    R[k].append(r)

HITS = []
for k, rs in R.items():
    puts = [r for r in rs if r["side"] == "P" and f(r["volume"]) > 0]
    if len(puts) < 20: continue
    allv = [f(r["volume"]) for r in rs if f(r["volume"]) > 0]
    chain_med = st.median(allv)
    bycon = defaultdict(list)
    for r in puts: bycon[r["contract"]].append(r)
    for con, cr in bycon.items():
        v = [f(x["volume"]) for x in cr]
        cmed = st.median(v)
        for x in cr:
            vol = f(x["volume"]); a = f(x["ask_volume"]); b = f(x["bid_volume"])
            if vol < 100 or a + b <= 0: continue
            ask = a/(a+b)
            if 0.25 < ask < 0.75: continue              # one-sided only
            # how quiet was this contract before this bar, same session
            prior = [f(y["volume"]) for y in cr if y["ts"] < x["ts"]]
            HITS.append(dict(case=k, con=con, ts=x["ts"], date=x["date"],
                vol=vol, ask=ask, c=f(x["close"]), K=f(x["strike"]),
                spot=f(x["spot"]) if "spot" in x else 0.0,
                oi=f(x["open_interest"]),
                x_con=vol/max(cmed, 1), x_chain=vol/max(chain_med, 1),
                priorvol=sum(prior), nprior=len(prior),
                score=(vol/max(cmed,1))*(vol/max(chain_med,1))))
HITS.sort(key=lambda h: -h["score"])
print("  %d one-sided put bars >=100 contracts across %d cases\n"
      % (len(HITS), len({h['case'] for h in HITS})))
print("  THE TWENTY MOST ANOMALOUS SINGLE BARS")
print("  %-6s%-11s%7s%-13s%-18s%8s%7s%9s%9s%8s"
      % ("sym","anchor","gap","contract","timestamp","vol","ask%","x its con","x chain","prior"))
seen = set()
for h in HITS:
    if h["case"] in seen: continue
    seen.add(h["case"])
    print("  %-6s%-11s%+7.0f%-13s%-18s%8.0f%7.2f%9.0f%9.0f%8.0f"
          % (h["case"][0], h["case"][1], gap[h["case"]], h["con"][-12:],
             h["ts"][:16].replace("T"," "), h["vol"], h["ask"],
             h["x_con"], h["x_chain"], h["priorvol"]))
    if len(seen) >= 20: break
