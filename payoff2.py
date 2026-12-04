"""Payoff, with missing exits valued at INTRINSIC rather than guessed.

A contract with no print on the exit session is not worthless and is not
worth its stale last trade. Its floor is max(0, spot_exit - strike), which we
can compute from equity_daily.json without any option quote. That removes
both the survivorship drop and the fake total-loss, and it is a LOWER bound,
so every payoff below is conservative on the exit side.

Entry is still the close of the last session strictly before the anchor,
which understates cost - you would pay the ask. So the gain leg is an upper
bound and the loss leg is understated. Both biases flatter the strategy.
"""
import csv, json, statistics as st
from collections import defaultdict

SIG_MNY, PX_FRAC, DTE_MIN = 1.12, 0.015, 21
import sys
ENTRY_MAX = int(sys.argv[1]) if len(sys.argv)>1 else 3
eq=json.loads(open("data/equity_daily.json").read())
rows=list(csv.DictReader(open("panel_mine_post.csv")))
by=defaultdict(lambda: defaultdict(dict)); dates=defaultdict(dict)
for r in rows:
    try:
        sb=int(float(r["sessions_before"])); c=float(r["close"])
        mny=float(r["moneyness"]); dte=float(r["dte"]); spot=float(r["spot"])
        strike=float(r["strike"])
    except (ValueError,TypeError): continue
    if c<=0: continue
    k=(r["group"],r["sym"],r["anchor"])
    by[k][r["contract"]][sb]=(c,mny,dte,spot,strike)
    dates[k][sb]=r["date"]

def px(sym,d):
    v=eq.get(sym,{}).get(d)
    return v[0] if isinstance(v,list) else v

def measure(exit_sb):
    out=defaultdict(list); miss=filled=notrade=0
    for w,cons in by.items():
        grp,sym,anchor=w
        ed=dates[w].get(exit_sb)
        sx=px(sym,ed) if ed else None
        rets=[]
        for con,ser in cons.items():
            pre=[s for s in ser if 1<=s<=ENTRY_MAX]
            if not pre: continue
            e=min(pre); c0,mny,dte,spot,strike=ser[e]
            if mny<SIG_MNY or dte<DTE_MIN or c0>PX_FRAC*spot: continue
            if exit_sb in ser:
                rets.append(ser[exit_sb][0]/c0-1); filled+=1
            elif sx is not None:
                rets.append(max(0.0,sx-strike)/c0-1); miss+=1
            else:
                notrade+=1
        if rets: out[grp].append(st.mean(rets))
    return out,filled,miss,notrade

print("exit valued at the printed close, else INTRINSIC from the stock\n")
print(f"{'exit':>5}{'POS n':>7}{'mean':>10}{'median':>10}{'>0':>6}"
      f"{'FAKE n':>8}{'mean':>9}{'median':>9}{'  breakeven':>12}")
for exit_sb in (-1,-3,-6):
    o,f,m,n=measure(exit_sb)
    P,F=o.get("POS",[]),o.get("FAKE",[])
    gp,gf=st.mean(P),st.mean(F)
    pay=1+gp; loss=-gf
    be=loss/(pay-(1-loss)) if pay-(1-loss)>0 else None
    print(f"{exit_sb:>5}{len(P):>7}{gp:>+9.1%}{st.median(P):>+10.1%}"
          f"{sum(1 for x in P if x>0)/len(P):>6.0%}"
          f"{len(F):>8}{gf:>+8.1%}{st.median(F):>+9.1%}"
          + (f"   1 in {1/be:>4.0f}" if be and be>0 else "       n/a"))
print(f"\n  legs priced from a print: {f:,}   from intrinsic: {m:,}   unpriceable: {n:,}")

# how many events are even TRADEABLE in the band
tot=defaultdict(int); has=defaultdict(int)
for w,cons in by.items():
    tot[w[0]]+=1
    for con,ser in cons.items():
        pre=[s for s in ser if 1<=s<=ENTRY_MAX]
        if not pre: continue
        c0,mny,dte,spot,strike=ser[min(pre)]
        if mny>=SIG_MNY and dte>=DTE_MIN and c0<=PX_FRAC*spot:
            has[w[0]]+=1; break
print(f"\n  windows with ANY tradeable contract in the band at entry:")
for g in ("POS","FAKE"):
    print(f"     {g:<5} {has[g]:>4} of {tot[g]:>4}  ({has[g]/tot[g]:.0%})")
