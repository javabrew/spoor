"""Stage 2: look inside the chain of each candidate for informed-looking prints.

Fingerprint from the 2026-10-25 hindsight work on 121 blatant prints:
    volume >= 1x PRIOR-session open interest   (OI reports a day late)
    >= $25,000 in a single contract-day
    inside the last 6 sessions
    median DTE 18, median moneyness 1.06
"""
import csv, sys
from collections import defaultdict
NAMES=sys.argv[1:] or "ATEN SEI CIEN YSS LSCC VIAV AXTI ATEC LRCX AMKR KTOS SNDK ENTG CLS WDC PENG VICR FHN IREN HUT".split()
rows=list(csv.DictReader(open('live_panel.csv')))
sess=sorted({r['date'] for r in rows})
rank={d:i for i,d in enumerate(sess)}
ser=defaultdict(dict)
spot={}
for r in rows:
    try:
        v=float(r['volume'] or 0); o=float(r['open_interest'] or 0)
        c=float(r['close']); m=float(r['moneyness']); d=float(r['dte']); s=float(r['spot'])
    except (ValueError,TypeError): continue
    ser[(r['sym'],r['contract'])][r['date']]=(v,o,c,m,d)
    spot[r['sym']]=s
hits=defaultdict(list)
for (sy,con),by in ser.items():
    ds=sorted(by)
    for i in range(1,len(ds)):
        d=ds[i]; v,o,c,m,dte=by[d]; poi=by[ds[i-1]][1]
        if v<=0 or c<=0: continue
        back=len(sess)-1-rank[d]
        if back>6: continue
        dollars=v*c*100
        voi=v/poi if poi>0 else float('inf')
        if dollars>=25000 and poi>=1 and voi>=1.0:
            hits[sy].append(dict(con=con,date=d,back=back,v=v,poi=poi,voi=voi,
                                 px=c,mny=m,dte=dte,d=dollars))
print(f"blatant-print screen: vol >= 1x prior OI, >= $25k, last 6 sessions\n")
tot=0
for sy in NAMES:
    h=sorted(hits.get(sy,[]),key=lambda x:-x['d'])
    if not h:
        print(f"{sy:<6} spot {spot.get(sy,0):>8.2f}   nothing"); continue
    tot+=len(h)
    print(f"{sy:<6} spot {spot.get(sy,0):>8.2f}   {len(h)} print(s)")
    for x in h[:4]:
        print(f"        {x['date']}  -{x['back']}d  {x['con'][-12:]:<12} mny {x['mny']:>5.2f} "
              f"{x['dte']:>3.0f}d  px {x['px']:>6.2f}  vol {x['v']:>8,.0f}  priorOI {x['poi']:>7,.0f}  "
              f"v/OI {x['voi']:>6.1f}  ${x['d']:>11,.0f}")
print(f"\ntotal prints clearing the screen: {tot}")
