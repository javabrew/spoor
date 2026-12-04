"""Does dxFeed honour the candle `price` attribute? Probe v2.

v1 built '.SYM{=1m,price=bid}' then subscribed with s.split("{")[0], which
DISCARDED the attribute - so bid and ask were the same request twice and the
identical bar counts proved nothing. This passes the attribute through and
compares VALUES at matching timestamps: if bid < ask bar by bar, it is real.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, pathlib, sys, time, inspect
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer
print("  subscribe_candle signature: %s" % str(inspect.signature(DXLinkStreamer.subscribe_candle)))
SYMS=[".BLDR261120P50",".BLDR261120P55",".TEL261218P210"]
async def pull(sess, attr):
    out=defaultdict(dict)
    syms=["%s{=1m,price=%s}" % (s,attr) for s in SYMS] if attr else SYMS
    t0=time.time()
    try:
        async with DXLinkStreamer(sess) as st:
            await st.subscribe_candle(syms,"1m",
                start_time=datetime.now(timezone.utc)-timedelta(days=20))
            it=st.listen(Candle).__aiter__()
            try:
                while time.time()-t0<25:
                    c=await asyncio.wait_for(it.__anext__(),timeout=3.0)
                    if c.close is None: continue
                    out[c.event_symbol][c.time]=float(c.close)
            except Exception: pass
    except Exception as ex:
        print("    %s FAILED: %s %s" % (attr or "plain",type(ex).__name__,ex)); return {}
    return out
async def main():
    sess=await fdj.get_session()
    res={}
    for attr in ("bid","ask",None):
        d=await pull(sess,attr)
        res[attr]=d
        print("  price=%-6s -> %d distinct event_symbols" % (str(attr),len(d)))
        for k in list(d)[:3]: print("      %-34s %4d bars" % (k,len(d[k])))
    print()
    print("  DO THE VALUES DIFFER?  matching timestamps, bid vs ask")
    b=res.get("bid",{}); a=res.get("ask",{})
    for bs in list(b)[:3]:
        base=bs.split("{")[0]
        match=[k for k in a if k.split("{")[0]==base]
        if not match: print("    %-24s no ask series" % base); continue
        asx=a[match[0]]
        common=sorted(set(b[bs])&set(asx))
        if not common: print("    %-24s no overlapping timestamps" % base); continue
        n=len(common); lower=sum(1 for t in common if b[bs][t]<asx[t])
        eq=sum(1 for t in common if abs(b[bs][t]-asx[t])<1e-9)
        print("    %-24s %4d common bars:  bid<ask %3d   identical %3d" % (base,n,lower,eq))
        for t in common[:3]:
            print("        %s  bid %.2f  ask %.2f" %
                  (datetime.fromtimestamp(t/1000,tz=timezone.utc).strftime("%m-%d %H:%M"),
                   b[bs][t],asx[t]))
    print()
    print("  VERDICT: if 'identical' equals the bar count, the price attribute is")
    print("  being IGNORED and dxFeed cannot give us a bid/ask - only last.")
asyncio.run(main())
