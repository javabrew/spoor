"""DOES THE EARNINGS BASE RATE DEPEND ON NAME SIZE? Full calendar, 34,603 events.

The user, 2026-11-10: "If 'gapping' more often, with the same or better recall,
that's what we need". Right - precision is what pays, and a higher base rate
lifts precision with no detection skill at all. On 53 cases the thinnest third
gapped up 47% against 26% for the thickest, p=0.121. This tests the same claim
on every 8-K item 2.02 event we have a close for.

ACCEPTANCE TIME SETS THE SESSION, not the filing date. An 8-K accepted after
16:00 ET belongs to the NEXT session's move; dating off the filing date put an
outcome one session early once already.

Thinness is proxied by SHARE PRICE, because broad_daily.json carries closes
only - no volume, no market cap. Price is a weak proxy for size, so this bounds
the question rather than settling it.
"""
import json, datetime as dt, statistics as st, random
from collections import defaultdict
D=json.load(open("broad_daily.json")); C=json.load(open("data/earn_cal.json"))
OPEN=dt.time(13,30); CLOSE=dt.time(20,0)
def ts(z):
    try: return dt.datetime.fromisoformat(z.replace("Z","+00:00"))
    except Exception: return None
rows=[]
for s,v in C.items():
    ser=D.get(s)
    if not ser: continue
    days=sorted(ser)
    idx={d:i for i,d in enumerate(days)}
    for fd,acc in (v.get("ev") or []):
        t=ts(acc)
        if t is None: continue
        d0=t.date().isoformat()
        # the reaction session
        if t.time()>CLOSE:
            nxt=[d for d in days if d>d0]
            react=nxt[0] if nxt else None
        else:
            react=d0 if d0 in idx else None
        if react is None or react not in idx: continue
        i=idx[react]
        if i==0: continue
        prev=days[i-1]
        p0,p1=ser[prev],ser[react]
        if not p0 or not p1: continue
        rows.append((p0, 100.0*(p1/p0-1.0)))
print("  %d events with a priced reaction session" % len(rows))
up=sum(1 for _,g in rows if g>=3); up10=sum(1 for _,g in rows if g>=10)
dn=sum(1 for _,g in rows if g<=-3); dn10=sum(1 for _,g in rows if g<=-10)
n=len(rows)
print("  base rates: UP>=3%% %.1f%%  UP10 %.1f%%  DOWN>=3%% %.1f%%  DOWN10 %.1f%%"
      % (100*up/n,100*up10/n,100*dn/n,100*dn10/n))
print("  (recorded elsewhere from 34,624 events: UP10 11.3%, DOWN10 11.0% - sanity check)")
print()
rows.sort(key=lambda t:t[0])
q=n//5
print("  BY SHARE PRICE QUINTILE (a weak proxy for size)")
print("  %-18s %7s %9s %9s %9s" % ("price band","events","UP>=3%","UP10","DOWN10"))
for i in range(5):
    g=rows[i*q:(i+1)*q] if i<4 else rows[4*q:]
    u=sum(1 for p,x in g if x>=3); u10=sum(1 for p,x in g if x>=10)
    d10=sum(1 for p,x in g if x<=-10)
    print("  $%-6.2f - $%-7.2f %7d %8.1f%% %8.1f%% %8.1f%%"
          % (g[0][0],g[-1][0],len(g),100*u/len(g),100*u10/len(g),100*d10/len(g)))
lo=[x for p,x in rows[:q]]; hi=[x for p,x in rows[4*q:]]
a=sum(1 for x in lo if x>=3)/len(lo); b=sum(1 for x in hi if x>=3)/len(hi)
print()
print("  cheapest quintile UP>=3%%: %.1f%%   priciest: %.1f%%   difference %+.1f pts" % (100*a,100*b,100*(a-b)))
lab=[1 if x>=3 else 0 for _,x in rows]; random.seed(37)
d=a-b
hi_=sum(1 for _ in range(2000) if (lambda s: sum(s[:len(lo)])/len(lo)-sum(s[-len(hi):])/len(hi))(random.sample(lab,len(lab)))>=d)
print("  permutation p: %.4f" % (hi_/2000))
