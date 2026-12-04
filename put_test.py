"""Does far-OTM put buying the session BEFORE earnings mark the ones that crash?

GOOG and INTC both showed it: volume into put lines that barely existed, far
out of the money, on the last session before the event.

    INTC 10-29, spot 92.08   71 strike (-22.9%)  10,328 vol into 276 OI = 37x
    GOOG 10-28, spot 322.35  265 strike (-17.8%)  2,374 vol into 646 OI = 3.7x

Two cases prove nothing. Far-OTM puts the night before a print are a standard
cheap lottery, so if every reporting company looks like this the ratio carries
no information. This measures the same thing across names that DID crash and
names that did not.

GROUPS: 8-K item 2.02 filed since 2026-10-01, universe names, with a next-day
close-to-close move. CRASH = -7% or worse. FLAT = within +/-3%.

MEASURE, on the last session BEFORE the filing date:
    max vol/OI over OTM put strikes (below MNY x spot), min volume MIN_VOL
    total OTM put volume, and that as a multiple of the prior session

WHAT THIS CANNOT SEE: expired contracts. get_option_chain serves only LIVE
expiries, so the weeklies that existed at the time are gone and this measures
only the longer-dated strikes that survive. That biases both groups the same
way but shrinks the volume on the near-dated lines where the action usually is.

Writes put_test.csv.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import Candle
from tastytrade.instruments import get_option_chain
from tastytrade.streamer import DXLinkStreamer

H=pathlib.Path(__file__).parent; D=H/"data"
MNY, MIN_VOL, CHUNK, TIMEOUT = 0.90, 200, 90, 6.0
N_FLAT = 45

def groups():
    fil=json.loads((D/"filings.json").read_text())
    eq=json.loads((D/"equity_daily.json").read_text())
    uni=set(json.loads((H/"universe_optionable.json").read_text()))
    def ser(s):
        return {k:(v[0] if isinstance(v,list) else v) for k,v in (eq.get(s) or {}).items()
                if len(k)==10 and (v[0] if isinstance(v,list) else v)}
    out=[]
    for s in uni:
        ds=sorted({r[2] for r in fil.get(s,[]) if len(r)>=3 and r[2]
                   and str(r[0]).startswith("8-K") and "2.02" in str(r[1] or "")})
        for d in ds:
            if d<"2026-10-01": continue
            p=ser(s); ks=sorted(p)
            if d not in ks: continue
            i=ks.index(d)
            if i+1>=len(ks) or i<2: continue
            out.append(dict(sym=s, evt=d, prev=ks[i-1], prev2=ks[i-2],
                            spot=p[ks[i-1]], move=p[ks[i+1]]/p[ks[i]]-1))
    crash=[r for r in out if r["move"]<=-0.07]
    flat=sorted([r for r in out if abs(r["move"])<0.03],
                key=lambda r:-r["spot"])[:N_FLAT]
    for r in crash: r["grp"]="CRASH"
    for r in flat:  r["grp"]="FLAT"
    return crash+flat

async def main():
    tgt=groups()
    print(f"  {len(tgt)} names: {sum(1 for r in tgt if r['grp']=='CRASH')} crash, "
          f"{sum(1 for r in tgt if r['grp']=='FLAT')} flat\n", flush=True)
    s=await fdj.get_session()
    rows=[]
    for i,r in enumerate(tgt,1):
        try:
            ch=await get_option_chain(s, r["sym"])
        except Exception:
            continue
        cons=[]
        for e in sorted(ch)[:4]:
            for o in ch[e]:
                if str(o.option_type).upper().startswith("P") and o.streamer_symbol:
                    k=float(o.strike_price)
                    if k < r["spot"]*MNY:
                        cons.append((o.streamer_symbol,k))
        if not cons: continue
        start=datetime.fromisoformat(r["prev2"]).replace(tzinfo=timezone.utc)-timedelta(days=3)
        seen=defaultdict(dict)
        for j in range(0,len(cons),CHUNK):
            b=cons[j:j+CHUNK]; m=dict(b)
            try:
                async with DXLinkStreamer(s) as st:
                    await st.subscribe_candle([c[0] for c in b],"1d",start_time=start)
                    it=st.listen(Candle).__aiter__()
                    try:
                        while True:
                            k=await asyncio.wait_for(it.__anext__(),timeout=TIMEOUT)
                            if k.volume is None: continue
                            es=k.event_symbol.split("{")[0]
                            if es not in m: continue
                            d=datetime.fromtimestamp(k.time/1000,tz=timezone.utc).date().isoformat()
                            seen[d][es]=(float(k.volume), float(k.open_interest or 0), m[es])
                    except Exception: pass
            except Exception: pass
        day=seen.get(r["prev"],{}); prv=seen.get(r["prev2"],{})
        if not day: continue
        best=0.0; bk=0.0
        for es,(v,oi,k) in day.items():
            if v<MIN_VOL: continue
            ratio=v/max(oi,1.0)
            if ratio>best: best,bk=ratio,k
        rows.append(dict(sym=r["sym"], grp=r["grp"], evt=r["evt"], prev=r["prev"],
                         spot=round(r["spot"],2), move=round(r["move"],4),
                         otm_put_vol=round(sum(v for v,_,_ in day.values())),
                         otm_put_vol_prev=round(sum(v for v,_,_ in prv.values())),
                         max_vol_oi=round(best,2), at_strike=bk, n_strikes=len(day)))
        if i%10==0: print(f"    [{i}/{len(tgt)}]", flush=True)
    with (H/"put_test.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"\n  wrote put_test.csv: {len(rows)} names")

asyncio.run(main())
