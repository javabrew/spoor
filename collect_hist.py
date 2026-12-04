"""One continuous ~130-session option history per event. No control windows.

The user's specification: "Unusual relative to same stock in the recent past."

That removes the need for a control window a year earlier - the baseline IS the
name's own trailing history. So this collects ONE continuous run of sessions
instead of two short windows, and makes the baseline six months rather than the
17 sessions spike3 had to use.

Nearly free on the data side: a DXFeed candle subscription returns everything
from the requested start date, so 130 sessions costs the same per symbol as 26.
The extra cost is a WIDER STRIKE GRID, because spot drifts over six months and
the near-money strikes move with it. LO/HI are widened accordingly, and the
grid is centred on the MEDIAN spot across the whole span rather than the spot
at one anchor date.

Writes panel_hist.csv

Usage:  python3.12 study/spoor/collect_hist.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, statistics, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.streamer import DXLinkStreamer

H = pathlib.Path(__file__).parent
D = H / "data"
OUT = H / "panel_hist.csv"
LOOKBACK = 195          # calendar days ~ 130 sessions
AFTER = 8
CHUNK = 35
LO, HI = 0.80, 1.70     # wider: spot drifts over six months
FIELDS = ["sym","event_date","contract","expiry","strike","date",
          "sessions_before","close","volume","open_interest","spot","moneyness","dte"]

def third_friday(y,m):
    d=date(y,m,1)
    while d.weekday()!=4: d+=timedelta(days=1)
    return d+timedelta(days=14)

def monthlies_between(a,b):
    out,y,m=[],a.year,a.month
    while True:
        e=third_friday(y,m)
        if e>b: break
        if e>a: out.append(e)
        m+=1
        if m>12: m,y=1,y+1
    return out

_C=None
def step_for(sym):
    global _C
    if _C is None: _C=json.loads((D/"strike_conv.json").read_text())
    c=_C.get(sym)
    if c is None: return None
    if isinstance(c,dict): return float(c["step"]) if c.get("step") else None
    try: return float(c) or None
    except (TypeError,ValueError): return None

async def candles(session, syms, start):
    got=defaultdict(list)
    for i in range(0,len(syms),CHUNK):
        try:
            async with DXLinkStreamer(session) as st:
                await st.subscribe_candle(syms[i:i+CHUNK],"1d",
                    start_time=datetime.combine(start,datetime.min.time(),tzinfo=timezone.utc))
                it=st.listen(Candle).__aiter__()
                try:
                    while True:
                        c=await asyncio.wait_for(it.__anext__(),timeout=5)
                        if c.volume is None or c.close is None: continue
                        dd=datetime.fromtimestamp(c.time/1000,tz=timezone.utc).date()
                        got[c.event_symbol.split("{")[0]].append(
                            (dd,float(c.close),float(c.volume),float(c.open_interest or 0)))
                except Exception: pass
        except Exception: continue
    return got

async def main():
    ev={k:v for k,v in json.loads((H/"events_final.json").read_text()).items()
        if not k.startswith("_")}
    px={}
    for fn in ("hist_big.json","ma_px_big.json","px_v2.json"):
        f=D/fn
        if f.exists():
            for k,v in json.loads(f.read_text()).items():
                if v: px.setdefault(k,{}).update(v)
    s=await fdj.get_session()
    rows,done,skip=[],0,[]
    for sym,m in sorted(ev.items(), key=lambda kv: kv[1]["date"]):
        if not step_for(sym): skip.append(f"{sym}(grid)"); continue
        ser={date.fromisoformat(k):v for k,v in px.get(sym,{}).items()}
        if not ser: skip.append(f"{sym}(px)"); continue
        anchor=date.fromisoformat(m["date"])
        lo,hi=anchor-timedelta(days=LOOKBACK),anchor+timedelta(days=AFTER)
        span=[v for k,v in ser.items() if lo<=k<=anchor]
        if len(span)<60: skip.append(f"{sym}(short px)"); continue
        mid=statistics.median(span)
        step=step_for(sym)
        ks,k=[],int(mid*LO/step)*step
        while k<=mid*HI:
            if k>0: ks.append(round(k,2))
            k+=step
        exps=monthlies_between(lo,hi)
        syms=[(f".{sym}{e:%y%m%d}C{kk:g}",e,kk) for e in exps for kk in ks]
        meta={t[0]:(t[1],t[2]) for t in syms}
        data=await candles(s,[t[0] for t in syms],lo)
        sess=sorted({d for rws in data.values() for d,*_ in rws if lo<=d<=hi})
        zero=max([d for d in sess if d<=anchor],default=None)
        if zero is None: skip.append(f"{sym}(no sessions)"); continue
        z=sess.index(zero)
        rank={d:z-i for i,d in enumerate(sess)}
        for con,rws in data.items():
            exp,strike=meta[con]
            for d,close,vol,oi in rws:
                if d not in rank: continue
                sp=ser.get(d) or mid
                rows.append({"sym":sym,"event_date":m["date"],"contract":con,
                    "expiry":exp.isoformat(),"strike":strike,"date":d.isoformat(),
                    "sessions_before":rank[d],"close":close,"volume":vol,
                    "open_interest":oi,"spot":round(sp,4),
                    "moneyness":round(strike/sp,4) if sp else "",
                    "dte":(exp-d).days})
        done+=1
        print(f"  [{done}] {sym:<7}{m['date']:<12}{len(syms):>5} syms  rows {len(rows):>9,}",flush=True)
    with OUT.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    print(f"\n  wrote {len(rows):,} rows to {OUT}")
    print(f"  {len({r['sym'] for r in rows})} names")
    if skip: print(f"  skipped: {' '.join(skip)}")

if __name__=="__main__":
    asyncio.run(main())
