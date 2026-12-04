"""Trailing option history for the LIVE universe. The last piece before a scan.

spike3 and vol/OI both need a trailing window per name: sessions 4-20 for the
baseline, 1-3 for the signal. Everything collected so far was anchored on
historical event dates; this is anchored on TODAY, for every optionable name in
the universe.

Strikes are chosen from the CURRENT spot, which is what a live scan does, on
each name's real strike spacing. Expiries: the next three monthlies.

Saves incrementally every 25 names so an overnight failure loses nothing.

Writes live_panel.csv
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H=pathlib.Path(__file__).parent; D=H/"data"
OUT=H/"live_panel.csv"
LOOKBACK=40          # calendar days ~ 27 sessions
CHUNK=100          # 35/4.0 cost 15.5s per 100 symbols; 100/1.5 does it in 2.6s
                   # and returns MORE candles. Measured 2026-10-25 (collect_mine.py).
LO,HI=1.00,1.30      # strike / spot
NEXP=3
FIELDS=["sym","contract","expiry","strike","date","close","volume",
        "open_interest","spot","moneyness","dte"]

def third_friday(y,m):
    d=date(y,m,1)
    while d.weekday()!=4: d+=timedelta(days=1)
    return d+timedelta(days=14)

def monthlies_after(d,n=3):
    out,y,m=[],d.year,d.month
    while len(out)<n:
        e=third_friday(y,m)
        if e>d: out.append(e)
        m+=1
        if m>12: m,y=1,y+1
    return out

RETRY_WAIT=5.0       # one quick retry per chunk inside the main pass
END_PASSES=2         # then whole failed NAMES are retried at the end...
END_WAIT=60.0        # ...after a pause and on a FRESH session
MAX_FAIL=0.02        # more than 2% of attempted names still failing -> exit 2
# WHY, 2026-12-02. candles() used to `except Exception: continue`, so a dead
# stream looked exactly like a name with no options. On 2026-12-01 three feed
# outages returned NOTHING for 355 of 1,067 names in three solid alphabetical
# blocks (AMN-BIOA, BTGO-FRHC, GATX-GTLB); the run printed "0 skipped", exited
# 0, scan2 wrote a 700-name day, and roll_watch.py dropped six live cases
# (DCI GTLB CNM AVAV CHWY CPB) for "vol20 < 250". A failure is now a FAILURE:
# retried, counted, listed, and if it survives the retries the exit code stops
# run_spoor.py from scanning a partial panel - the scan REPLACES the day.

async def _chunk(session,syms,start):
    """One subscription. Raises on a broken stream; a quiet stream (no event
    for 1.5s) is the normal end and returns what arrived."""
    got=defaultdict(list)
    async with DXLinkStreamer(session) as st:
        await st.subscribe_candle(syms,"1d",
            start_time=datetime.combine(start,datetime.min.time(),
                                        tzinfo=timezone.utc))
        it=st.listen(Candle).__aiter__()
        while True:
            try:
                c=await asyncio.wait_for(it.__anext__(),timeout=1.5)
            except (asyncio.TimeoutError,StopAsyncIteration):
                break
            if c.volume is None or c.close is None: continue
            dd=datetime.fromtimestamp(c.time/1000,tz=timezone.utc).date()
            got[c.event_symbol.split("{")[0]].append(
                (dd,float(c.close),float(c.volume),
                 float(c.open_interest or 0)))
    return got

async def candles(session,syms,start):
    """Returns (got, errors). errors is empty on success. A chunk that fails
    twice discards its partial rows - a half-read chunk is not data."""
    got,errors=defaultdict(list),[]
    for i in range(0,len(syms),CHUNK):
        part=syms[i:i+CHUNK]
        for attempt in (1,2):
            try:
                for k,v in (await _chunk(session,part,start)).items():
                    got[k].extend(v)
                break
            except Exception as e:
                if attempt==2:
                    errors.append(f"{type(e).__name__}: {str(e)[:80]}")
                else:
                    await asyncio.sleep(RETRY_WAIT)
    return got,errors

async def main():
    uni=json.loads((H/"universe_optionable.json").read_text())
    quotes=json.loads((D/"universe_quotes.json").read_text())
    conv=json.loads((D/"strike_conv.json").read_text())
    def step(x):
        c=conv.get(x)
        return None if c is None else ((c.get("step") if isinstance(c,dict) else c) or None)
    today=date.today()
    start=today-timedelta(days=LOOKBACK)
    exps=monthlies_after(today,NEXP)
    print(f"universe {len(uni)} optionable names")
    print(f"expiries {[e.isoformat() for e in exps]}")
    print(f"candles from {start}\n")
    s=await fdj.get_session()
    # historical daily closes, for the per-row spot (see the fix below)
    try:
        _eq=json.loads((D/"equity_daily.json").read_text())
        hist={k:{d:(v[0] if isinstance(v,list) else v) for d,v in b.items()
                 if (v[0] if isinstance(v,list) else v)} for k,b in _eq.items()}
    except Exception:
        hist={}
    rows=[]; done=0; skipped=[]
    def flush():
        with OUT.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    async def one(sess,sym):
        """None = skipped (no strike grid), False = feed error, True = done."""
        st=step(sym); spot=quotes.get(sym)
        if not st or not spot: return None
        ks,k=[],int(spot*LO/st)*st
        while k<=spot*HI:
            if k>0: ks.append(round(k,2))
            k+=st
        if not ks: return None
        syms=[(f".{sym}{e:%y%m%d}C{kk:g}",e,kk) for e in exps for kk in ks]
        meta={t[0]:(t[1],t[2]) for t in syms}
        data,errors=await candles(sess,[t[0] for t in syms],start)
        if errors:
            last_err[sym]=errors[-1]
            return False
        for con,rws in data.items():
            exp,strike=meta[con]
            for d,close,vol,oi in rws:
                # BUG FIX 2026-10-27. This stamped the CURRENT spot on every
                # historical row, so one constant price covered all 29 sessions
                # (KNSA: one value across 26 dates). Moneyness in the baseline
                # window was then measured against the wrong price, and any
                # per-session price logic - "did the stock fall that day" -
                # silently read zero. Strikes are still CHOSEN from the current
                # spot, which is what a live scan does; only the per-row spot
                # and moneyness are now historical.
                hs=hist.get(sym,{}).get(d.isoformat()) or spot
                rows.append({"sym":sym,"contract":con,"expiry":exp.isoformat(),
                    "strike":strike,"date":d.isoformat(),"close":close,
                    "volume":vol,"open_interest":oi,"spot":round(hs,4),
                    "moneyness":round(strike/hs,4),"dte":(exp-d).days})
        return True

    last_err={}; failed=[]
    for sym in uni:
        r=await one(s,sym)
        if r is None: skipped.append(sym)
        elif r is False: failed.append(sym)
        done+=1
        if done%25==0:
            flush()
            print(f"  [{done}/{len(uni)}] {sym:<7} rows {len(rows):>9,}"
                  f"  failed so far {len(failed)}",flush=True)
    for p in range(1,END_PASSES+1):
        if not failed: break
        print(f"\n  RETRY pass {p}: {len(failed)} names failed, waiting "
              f"{END_WAIT:.0f}s, fresh session",flush=True)
        await asyncio.sleep(END_WAIT)
        s=await fdj.get_session()
        again=[]
        for sym in failed:
            if await one(s,sym) is False: again.append(sym)
        print(f"  RETRY pass {p}: recovered {len(failed)-len(again)}, "
              f"still failing {len(again)}",flush=True)
        failed=again
    flush()
    FAILF=H/"collect_live_failed.txt"
    FAILF.write_text("".join(f"{x}\t{last_err.get(x,'')}\n" for x in failed))
    attempted=len(uni)-len(skipped)
    print(f"\n  wrote {len(rows):,} rows to {OUT}")
    print(f"  {len({r['sym'] for r in rows})} names with data, "
          f"{len(skipped)} skipped, {len(failed)} FAILED after retries"
          + (f" -> {FAILF.name}" if failed else ""))
    if failed and len(failed)>MAX_FAIL*attempted:
        print(f"  *** {len(failed)}/{attempted} names failed (> {MAX_FAIL:.0%}): "
              f"exit 2 so run_spoor does NOT scan a partial panel. First: "
              f"{failed[0]} {last_err.get(failed[0],'')}",flush=True)
        sys.exit(2)

if __name__=="__main__":
    asyncio.run(main())
