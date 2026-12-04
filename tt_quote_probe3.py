"""Probe v3: inject price=bid through the INTERVAL argument.

The library builds the attribute block itself - interval "1m" came back as
'{=m,tho=true}' - so embedding price in the SYMBOL produced a malformed double
block and 1 bar of 0.00. If it simply string-formats the interval, passing
"1m,price=bid" should yield '{=1m,price=bid,tho=...}' which dxFeed accepts.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, inspect, pathlib, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer
import tastytrade.streamer as S
src=inspect.getsource(DXLinkStreamer.subscribe_candle)
print("  how the candle symbol is built:")
for ln in src.splitlines():
    if "{" in ln or "interval" in ln: print("   ",ln.strip())
SYMS=[".BLDR261120P50",".BLDR261120P55"]
async def pull(sess,interval):
    out=defaultdict(dict); t0=time.time()
    try:
        async with DXLinkStreamer(sess) as st:
            await st.subscribe_candle(SYMS,interval,
                start_time=datetime.now(timezone.utc)-timedelta(days=20))
            it=st.listen(Candle).__aiter__()
            try:
                while time.time()-t0<20:
                    c=await asyncio.wait_for(it.__anext__(),timeout=3.0)
                    if c.close is None: continue
                    out[c.event_symbol][c.time]=float(c.close)
            except Exception: pass
    except Exception as ex:
        return {},"%s: %s" % (type(ex).__name__,ex)
    return out,None
async def main():
    sess=await fdj.get_session()
    res={}
    for iv in ("1m","1m,price=bid","1m,price=ask"):
        d,err=await pull(sess,iv)
        res[iv]=d
        if err: print("\n  interval=%-16s FAILED %s" % (iv,err)); continue
        print("\n  interval=%-16s %d symbols" % (iv,len(d)))
        for k in list(d)[:2]:
            v=list(d[k].values())
            print("      %-44s %4d bars  first %.2f  last %.2f" % (k,len(d[k]),v[0],v[-1]))
    b=res.get("1m,price=bid",{}); a=res.get("1m,price=ask",{})
    if b and a:
        print("\n  BID vs ASK at matching timestamps:")
        for bs in list(b)[:2]:
            base=bs.split("{")[0]
            m=[k for k in a if k.split("{")[0]==base]
            if not m: continue
            com=sorted(set(b[bs])&set(a[m[0]]))
            if not com: print("    %-22s no overlap" % base); continue
            lo=sum(1 for t in com if b[bs][t]<a[m[0]][t])
            print("    %-22s %4d common, bid<ask in %d" % (base,len(com),lo))
            for t in com[:3]:
                print("        %s  bid %.2f  ask %.2f" %
                      (datetime.fromtimestamp(t/1000,tz=timezone.utc).strftime("%m-%d %H:%M"),
                       b[bs][t],a[m[0]][t]))
asyncio.run(main())
