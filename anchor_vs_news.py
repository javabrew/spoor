"""WHEN did the announcement land, relative to the ANCHOR session?

The user, 2026-11-10: "re ANCHOR date? If it is still before the announcement
we can trade there, no?" - correct in principle. If the 8-K lands AFTER the
anchor session closes, then the anchor's move was not that release, and the
anchor day is itself pre-announcement and tradeable. If it lands before the
anchor opens, the gap IS the reaction and the anchor cannot be entered.

Source: data/earn_cal.json - SEC 8-K item 2.02 acceptance timestamps (UTC) for
2,788 names. Anchors here are 2026-10-14..2026-10-30, all EDT, so the session
is 13:30-20:00 UTC.
"""
import csv, json, datetime as dt
CAL=json.load(open("data/earn_cal.json"))
C=list(csv.DictReader(open("MIXED_tick_pre4_allbands.csv")))
OPEN=dt.time(13,30); CLOSE=dt.time(20,0)
def parse(z): return dt.datetime.fromisoformat(z.replace("Z","+00:00"))
rows=[]; miss=[]
for r in C:
    ev=CAL.get(r["sym"],{}).get("ev")
    if not ev: miss.append(r["sym"]); continue
    a=dt.date.fromisoformat(r["anchor"])
    best=None
    for d,ts in ev:
        t=parse(ts)
        if abs((t.date()-a).days)<=6:
            if best is None or abs((t.date()-a).days)<abs((best.date()-a).days): best=t
    if best is None: miss.append(r["sym"]); continue
    if best.date()<a or (best.date()==a and best.time()<OPEN): cls="BEFORE anchor open"
    elif best.date()==a and best.time()<=CLOSE:               cls="INTRADAY on anchor"
    elif best.date()==a:                                      cls="AFTER anchor close"
    else:                                                     cls="AFTER anchor (later day)"
    rows.append((r["sym"],r["anchor"],r["segment"],float(r["gap"]),best,cls))
from collections import Counter,defaultdict
print("  matched an 8-K within 6 days: %d of %d  (unmatched %d)"
      % (len(rows),len(C),len(C)-len(rows)))
print()
print("  WHEN THE ANNOUNCEMENT LANDED")
for k,v in Counter(x[5] for x in rows).most_common():
    print("    %-26s %3d  (%.0f%%)" % (k,v,100*v/len(rows)))
print()
by=defaultdict(lambda: Counter())
for x in rows: by[x[5]][x[2]]+=1
for k in by: print("    %-26s %s" % (k,dict(by[k])))
tr=[x for x in rows if x[5].startswith("AFTER")]
if tr:
    print()
    print("  CASES WHERE THE ANCHOR DAY IS STILL PRE-ANNOUNCEMENT (tradeable)")
    print("    %-6s %-11s %-8s %7s  %-20s" % ("sym","anchor","band","gap","8-K accepted (UTC)"))
    for s,a,g,gp,t,c in sorted(tr,key=lambda x:-abs(x[3])):
        print("    %-6s %-11s %-8s %7.1f  %-20s" % (s,a,g,gp,t.strftime("%Y-%m-%d %H:%M")))
