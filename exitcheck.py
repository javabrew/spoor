"""Did the position exit BEFORE or AFTER the announcement?

The referral screen's CASHED OUT marker compared the pre-event peak with
post-event open interest, so it fired for COIN - which cut 70% of its position
two sessions BEFORE the print and missed a 6x move. Exiting before the news is
the opposite of informed. This separates the two.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
REF = [("CRWV","2025-11-11",".CRWV251114P104"),("TTD","2025-08-08",".TTD250815P82.5"),
       ("COIN","2025-08-01",".COIN250822P345"),("DASH","2025-11-06",".DASH251107P237.5"),
       ("FSLY","2026-05-07",".FSLY260508P32"),("RBLX","2023-08-09",".RBLX230811P39"),
       ("IBM","2026-07-14",".IBM260724P285"),("TRIP","2024-05-08",".TRIP240517P26"),
       ("CVS","2024-05-01",".CVS240503P70"),("NET","2023-04-28",".NET230505P60"),
       ("PLNT","2026-05-07",".PLNT260515P62.5"),("SYM","2024-07-30",".SYM240816P34")]
ROWS=defaultdict(dict)
for r in csv.DictReader(open(H/"panel_sched.csv")):
    if r["grp"]!="EARN_GAP_DOWN": continue
    ROWS[(r["sym"],r["anchor"],r["contract"])][r["date"]]=r
print("  %-6s%-11s%9s%11s%11s%11s%11s   %s"
      % ("sym","anchor","peak OI","at anchor","post min","held thru?","exited","verdict"))
for sym,anch,con in REF:
    days=ROWS.get((sym,anch,con))
    if not days: print("  %-6s%-11s   not in panel"%(sym,anch)); continue
    pre=[d for d in sorted(days) if days[d]["half"]=="PRE"]
    anc=[d for d in sorted(days) if days[d]["half"]=="ANCHOR"]
    post=[d for d in sorted(days) if days[d]["half"]=="POST"]
    oi=lambda d: (f(days[d]["open_interest"]) if f(days[d]["open_interest"])>0 else None)
    pk=max([oi(d) for d in pre if oi(d)] or [0])
    at=next((oi(d) for d in (anc+post) if oi(d)), None)
    pmin=min([oi(d) for d in post if oi(d)] or [0])
    # held through = open interest at the announcement still >= 70% of peak
    held = (at is not None and pk and at >= 0.70*pk)
    exited = (pk and pmin is not None and pmin <= 0.50*pk)
    verdict = ("HELD then exited - informed shape" if held and exited else
               "held, still on" if held else
               "LEFT BEFORE THE NEWS - not informed")
    print("  %-6s%-11s%9s%11s%11s%11s%11s   %s"
          % (sym,anch,("%.0f"%pk) if pk else "-",("%.0f"%at) if at else "-",
             ("%.0f"%pmin) if pmin else "-","YES" if held else "NO",
             "YES" if exited else "no", verdict))
