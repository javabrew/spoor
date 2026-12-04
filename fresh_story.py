"""'A fresh story not many noticed.' Expressed in data, for a live scan.

  fresh    an 8-K carrying item 1.01 (material agreement / major contract) or
           8.01 (other - awards, FDA, litigation), filed in the last N sessions,
           and NOT carrying 2.02, which is earnings.
  material those item codes are the SEC's own flag that something happened.
  unnoticed volume since the filing has NOT risen against its own 20-session
           baseline, and the stock has NOT already made the move.

This finds candidates. It cannot tell you whether the story is good - that
needs the filing text, and the judgement is yours.
"""
import json, statistics as st, sys
from datetime import date, timedelta
from collections import defaultdict

LOOKBACK = int(sys.argv[1]) if len(sys.argv)>1 else 12     # sessions since filing
fil=json.loads(open('data/filings.json').read())
eq=json.loads(open('data/equity_daily.json').read())
sess=sorted({d for v in eq.values() for d in v})
today=sess[-1]
cut=sess[-LOOKBACK]

def series(sym):
    s=eq.get(sym,{})
    return {d:(v if isinstance(v,list) else [v,0,0,0,0]) for d,v in s.items()}

out=[]
for sym,rows in fil.items():
    hits=[f for f in rows if len(f)>=3 and f[0].startswith("8-K") and f[2] and f[2]>=cut
          and any(i.strip() in ("1.01","8.01") for i in (f[1] or "").split(","))
          and "2.02" not in (f[1] or "")]
    if not hits: continue
    fdate=min(f[2] for f in hits)
    items=",".join(sorted({i.strip() for f in hits for i in (f[1] or "").split(",") if i.strip()}))
    s=series(sym)
    ds=sorted(s)
    if len(ds)<60: continue
    after=[d for d in ds if d>=fdate]
    before=[d for d in ds if d<fdate][-20:]
    if len(after)<2 or len(before)<15: continue
    va=st.mean(s[d][1] for d in after); vb=st.mean(s[d][1] for d in before)
    if vb<=0: continue
    p0=s[before[-1]][0]; p1=s[ds[-1]][0]
    if p0<=0: continue
    dollar=vb*p0
    out.append(dict(sym=sym, filed=fdate, items=items, nsess=len(after),
                    volr=va/vb, ret=p1/p0-1, px=p1, adv=dollar))

out=[o for o in out if o["adv"]>=2e6]          # must be tradeable at all
print(f"{len(out)} names with a material 8-K since {cut} (excl. earnings), ADV>$2M\n")

quiet=[o for o in out if o["volr"]<1.25 and abs(o["ret"])<0.06]
quiet.sort(key=lambda o:o["volr"])
print(f"UNNOTICED - volume under 1.25x baseline AND move under 6%:  {len(quiet)}\n")
print(f"{'sym':<7}{'filed':<12}{'items':<12}{'sess':>5}{'vol vs base':>12}{'move':>8}{'price':>9}{'ADV $m':>9}")
for o in quiet[:30]:
    print(f"{o['sym']:<7}{o['filed']:<12}{o['items']:<12}{o['nsess']:>5}"
          f"{o['volr']:>11.2f}x{o['ret']:>+8.1%}{o['px']:>9,.2f}{o['adv']/1e6:>9.1f}")

loud=[o for o in out if o["volr"]>=2.0 or abs(o["ret"])>=0.12]
print(f"\nfor contrast - ALREADY NOTICED (vol >2x or move >12%): {len(loud)}")
print("   " + ", ".join(f"{o['sym']}({o['volr']:.1f}x,{o['ret']:+.0%})" for o in sorted(loud,key=lambda o:-o['volr'])[:14]))
