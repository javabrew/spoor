"""DO dxFeed 1-MINUTE BID/ASK BARS REPRODUCE THE IB TICK LEAN?

The user, 2026-11-08: "You can try some failed on TT" - and it works. dxFeed
candles honour a `price` attribute when it is injected through the INTERVAL
argument (the library string-builds '{=<interval>,tho=true}', so passing
"1m,price=bid" yields '{=m,price=bid,tho=true}'). Embedding it in the SYMBOL
produces a malformed double block and 1 bar of 0.00.

Before using dxFeed to fill the 68% of orders IB cannot quote, check it against
the ones IB CAN: take orders with an IB tick lean, compute a lean from the
dxFeed minute bar containing the trade, and compare.

    IB lean      (price - mid) / (ask - mid)  from the tick NBBO AT the trade
    dxFeed lean  same formula from the 1-minute bid/ask bar containing it

The dxFeed version is COARSER - end-of-minute quote, not the instant - so
disagreement is expected. The question is whether the SIGN agrees often enough
to gate on.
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
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer
H=pathlib.Path(SPOOR_HOME)
def f(x,d=0.0):
    try: return float(x)
    except (TypeError,ValueError): return d
# orders with a REAL IB lean, biggest first, one per contract
seen=set(); work=[]
rows=[r for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")) if r.get("lean") not in (None,"")]
rows.sort(key=lambda r:-f(r.get("order_prem")))
for r in rows:
    e=r["expiry"]; k=f(r["strike"])
    sym=".%s%s%s%g" % (r["sym"],e[2:8],r["side"],k)
    if sym in seen: continue
    seen.add(sym); work.append((sym,r))
    if len(work)>=40: break
print("  validating dxFeed leans against %d IB-quoted orders" % len(work))
async def main():
    sess=await fdj.get_session()
    series={}
    for attr in ("bid","ask"):
        out=defaultdict(dict); t0=time.time()
        try:
            async with DXLinkStreamer(sess) as st:
                await st.subscribe_candle([s for s,_ in work],"1m,price=%s"%attr,
                    start_time=datetime.now(timezone.utc)-timedelta(days=32))
                it=st.listen(Candle).__aiter__()
                try:
                    while time.time()-t0<70:
                        c=await asyncio.wait_for(it.__anext__(),timeout=4.0)
                        if c.close is None: continue
                        out[c.event_symbol.split("{")[0]][c.time]=float(c.close)
                except Exception: pass
        except Exception as ex:
            print("    %s failed: %s" % (attr,ex)); return
        series[attr]=out
        print("    price=%s: %d symbols, %d bars" % (attr,len(out),sum(len(v) for v in out.values())))
    bid,ask=series["bid"],series["ask"]
    print()
    print("  %-26s%8s%9s%9s%9s%9s%9s  %s"
          % ("contract","paid","ib lean","dx bid","dx ask","dx lean","agree","minute"))
    agree=0; tot=0; both=[]
    for sym,r in work:
        ts=datetime.fromisoformat(r["ts"]).astimezone(timezone.utc)
        minute=int(ts.replace(second=0,microsecond=0).timestamp()*1000)
        b=bid.get(sym,{}); a=ask.get(sym,{})
        cand=[t for t in b if t in a and abs(t-minute)<=120000]
        if not cand: continue
        t=min(cand,key=lambda x:abs(x-minute))
        bb,aa=b[t],a[t]
        if not (bb>0 and aa>bb): continue
        px=f(r["price"]); mid=(aa+bb)/2; half=(aa-bb)/2
        dxl=(px-mid)/half
        ibl=f(r["lean"])
        ok=(dxl>0)==(ibl>0)
        tot+=1; agree+= 1 if ok else 0
        both.append((ibl,dxl))
        print("  %-26s%8.2f%+9.2f%9.2f%9.2f%+9.2f%9s  %s"
              % (sym,px,ibl,bb,aa,dxl,"yes" if ok else "NO",
                 datetime.fromtimestamp(t/1000,tz=timezone.utc).strftime("%m-%d %H:%M")))
    print()
    if tot:
        print("  SIGN AGREEMENT: %d of %d (%.0f%%)" % (agree,tot,100*agree/tot))
        import statistics as st
        print("  median |IB lean - dxFeed lean| = %.2f"
              % st.median([abs(x-y) for x,y in both]))
        print("  IB leans above 0: %d of %d;  dxFeed leans above 0: %d of %d"
              % (sum(1 for x,_ in both if x>0),tot,sum(1 for _,y in both if y>0),tot))
    else:
        print("  no overlapping minute bars - dxFeed cannot be validated this way")
asyncio.run(main())
