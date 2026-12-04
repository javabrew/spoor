"""Prints TICKS_OK or TICKS_DEAD. One reqHistoricalTicks on a contract known to
have data, because a plain connect SUCCEEDS during the TWS nightly reset.

HARD SELF-TIMEOUT, added 2026-11-14. ib_insync's connect() can block past its
own timeout argument, and when it did, ib_watch.sh stalled for 3.5 HOURS with
no probe and the backfill never restarted even though ticks had come back. A
watchdog that can hang is not a watchdog, so this exits on SIGALRM come what
may."""
import asyncio as aio, signal, sys

def _bail(*_):
    print("TICKS_DEAD", flush=True)
    import os; os._exit(0)
signal.signal(signal.SIGALRM, _bail)
signal.alarm(45)
from ib_insync import IB, Option
try:
    ib=IB(); ib.connect("127.0.0.1",7497,clientId=911,timeout=12,readonly=True)
except Exception as e:
    print("no connect: %s"%type(e).__name__); print("TICKS_DEAD"); sys.exit()
try:
    c=Option("FLEX","20261120",80.0,"C","SMART",currency="USD")
    if not ib.qualifyContracts(c): print("TICKS_DEAD"); sys.exit()
    t=ib.run(aio.wait_for(ib.reqHistoricalTicksAsync(c,"","20261023-19:00:00",10,"BID_ASK",useRth=True),timeout=15))
    print("TICKS_OK" if t else "TICKS_DEAD")
except Exception:
    print("TICKS_DEAD")
finally:
    try: ib.disconnect()
    except Exception: pass
