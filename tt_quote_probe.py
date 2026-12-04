"""CAN dxFeed/TastyTrade SUPPLY THE BID/ASK WHERE IB RETURNED NOTHING?

The user, 2026-11-08: "You can try some failed on TT"

IB gave a quote for only 32% of attempted orders (1,604 of 5,006). dxFeed
candles carry a `price` ATTRIBUTE - last, bid, ask, mark - so the same contract
can be requested as a BID series and an ASK series:

    .ENPH261120C32.5{=1m,price=bid}
    .ENPH261120C32.5{=1m,price=ask}

If that works, the lean can be computed from the minute bracketing each order
instead of from an IB tick, and the 68% IB failures may be recoverable. Coarser
than a tick NBBO - a 1-minute bid/ask bar, not the quote at the instant - so the
lean becomes approximate and that has to be stated wherever it is used.

Probed on orders IB FAILED, so this is a straight head-to-head.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer
H = pathlib.Path(SPOOR_HOME)
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
# orders IB could NOT quote, largest first
fails=[]
for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
    if r.get("lean") in (None,""):
        fails.append(r)
fails.sort(key=lambda r:-f(r.get("order_prem")))
print("  %d orders IB returned no quote for; probing the %d largest" % (len(fails),8))
cands=[]
for r in fails[:8]:
    e=r["expiry"]; k=f(r["strike"])
    base=".%s%s%s%s%g" % (r["sym"],e[2:4],e[4:6],e[6:8],r["side"],k) if False else \
         ".%s%s%s%g" % (r["sym"], e[2:8], r["side"], k)
    cands.append((base,r))
    print("    %-6s %-10s %-9s %6g%s  $%-10s  ts %s"
          % (r["sym"],r["date"],e,k,r["side"],f"{f(r.get('order_prem')):,.0f}",r["ts"][11:19]))
async def main():
    sess=await fdj.get_session()
    for attr in ("bid","ask"):
        syms=["%s{=1m,price=%s}" % (b,attr) for b,_ in cands]
        got=defaultdict(int); rng=defaultdict(lambda:[None,None])
        t0=time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                start=datetime.now(timezone.utc)-timedelta(days=30)
                await st.subscribe_candle([s.split("{")[0] for s in syms],"1m",start_time=start)
                it=st.listen(Candle).__aiter__()
                try:
                    while time.time()-t0 < 25:
                        c=await asyncio.wait_for(it.__anext__(),timeout=3.0)
                        if c.close is None: continue
                        key=c.event_symbol.split("{")[0]
                        got[key]+=1
                        d=datetime.fromtimestamp(c.time/1000,tz=timezone.utc)
                        r=rng[key]
                        if r[0] is None or d<r[0]: r[0]=d
                        if r[1] is None or d>r[1]: r[1]=d
                except Exception: pass
        except Exception as ex:
            print("    price=%s subscription FAILED: %s" % (attr,type(ex).__name__))
            continue
        print("\n  price=%s : %d symbols returned bars" % (attr,len(got)))
        for k,n in sorted(got.items(),key=lambda t:-t[1])[:8]:
            a,b=rng[k]
            print("      %-26s %5d bars  %s .. %s" % (k,n,
                  a.date().isoformat() if a else "-", b.date().isoformat() if b else "-"))
        if not got: print("      none - the price attribute may not be supported on this feed")
asyncio.run(main())
