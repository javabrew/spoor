"""How many option symbols can we actually subscribe to? Escalating probe.

Sizing the forward collection needs this number and we have never measured it.
856 subscribed cleanly; the one "Your subscription rate is too high" error came
from an earlier probe at an unknown scale. Subscription does not need the
market open, so this runs at any hour.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, sys, datetime as dt
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import TimeAndSale
from tastytrade.streamer import DXLinkStreamer
from anyio import Event as AnyioEvent
def fridays(d,n):
    out,x=[],d+dt.timedelta(days=1)
    while len(out)<n:
        if x.weekday()==4: out.append(x)
        x+=dt.timedelta(days=1)
    return out
async def main():
    s=await fdj.get_session()
    exps=fridays(dt.date.today(),6)
    syms=[]
    for base,lo,hi,step in (("SPY",600,760,1),("QQQ",500,640,1),("IWM",200,280,1),
                            ("AAPL",300,400,2.5),("NVDA",150,260,2.5),("TSLA",350,500,5),
                            ("AMD",150,260,2.5),("MSFT",400,560,5)):
        k=lo
        while k<=hi:
            for e in exps:
                for sd in ("C","P"):
                    syms.append(".%s%s%s%g" % (base,e.strftime("%y%m%d"),sd,k))
            k+=step
    print("  built %d candidate symbols" % len(syms), flush=True)
    async with DXLinkStreamer(s) as st_:
        cs="TimeAndSale"
        st_._subscription_state[cs]=AnyioEvent()
        await st_._channel_request(cs,0.1)
        await st_._subscription_state[cs].wait()
        sent=0
        try:
            for i in range(0,len(syms),100):
                chunk=syms[i:i+100]
                await st_._websocket.send_json({"type":"FEED_SUBSCRIPTION",
                    "channel":st_._channels[cs],
                    "add":[{"symbol":x,"type":cs} for x in chunk]})
                sent+=len(chunk)
                if sent % 500 == 0:
                    print("    %d symbols subscribed, still alive" % sent, flush=True)
                await asyncio.sleep(1.0)
            print("\n  SUBSCRIBED %d SYMBOLS with no error" % sent, flush=True)
        except Exception as e:
            print("\n  FAILED at %d symbols: %s: %s" % (sent,type(e).__name__,str(e)[:200]), flush=True)
        await asyncio.sleep(3)
asyncio.run(main())
