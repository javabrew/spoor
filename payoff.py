"""What does a Spoor candidate actually PAY at real option prices?

Every economic claim in this project rests on a 7.12x payoff and an -11.9%
loss leg that were measured on a different sample. This measures both on the
labelled panel, under rules chosen to avoid the two errors we have already made:

  NO MAX-OVER-WINDOW EXIT. Taking the best of the next six sessions is
  look-ahead and it made control baskets look profitable. Exits here are at a
  FIXED session count after the anchor, reported across several horizons.

  NO SURVIVORSHIP DROP. A contract that has an entry print but no exit print
  is not discarded - discarding it is what flattered the loss leg before.
  Both bounds are reported: missing-exit as a total loss, and missing-exit
  carried at its last known price.

Entry: close of the last session STRICTLY BEFORE the anchor.
Contract: the live scan's tradeable band - moneyness >= 1.12, DTE >= 21 at
entry, close <= 1.5% of spot. Equal-weighted across every contract that
qualifies, so one window is one observation.

Entry at the CLOSE understates cost - you would pay the ask. Treat every
payoff here as an upper bound.
"""
import csv, statistics as st
from collections import defaultdict

SIG_MNY, PX_FRAC, DTE_MIN = 1.12, 0.015, 21
rows=list(csv.DictReader(open("panel_mine_post.csv")))
by=defaultdict(lambda: defaultdict(dict))     # window -> contract -> sb -> row
for r in rows:
    try:
        sb=int(float(r["sessions_before"])); c=float(r["close"])
        mny=float(r["moneyness"]); dte=float(r["dte"]); spot=float(r["spot"])
    except (ValueError,TypeError): continue
    if c<=0: continue
    by[(r["group"],r["sym"],r["anchor"])][r["contract"]][sb]=(c,mny,dte,spot)

def measure(exit_sb, missing):
    out=defaultdict(list)
    for w,cons in by.items():
        rets=[]
        for con,ser in cons.items():
            pre=[s for s in ser if s>=1]
            if not pre: continue
            e=min(pre)                                   # closest session before
            c0,mny,dte,spot=ser[e]
            if mny<SIG_MNY or dte<DTE_MIN or c0>PX_FRAC*spot: continue
            if exit_sb in ser:
                rets.append(ser[exit_sb][0]/c0-1)
            else:
                post=[s for s in ser if s<=0]
                if missing=="zero" or not post:
                    rets.append(-1.0)
                else:
                    rets.append(ser[max(post)][0]/c0-1)   # last known
        if rets: out[w[0]].append(st.mean(rets))
    return out

print(f"{'exit':>6}{'missing':>9}{'POS n':>7}{'mean':>9}{'median':>9}"
      f"{'FAKE n':>8}{'mean':>9}{'breakeven':>12}")
for exit_sb in (-1,-3,-6):
    for missing in ("zero","carry"):
        o=measure(exit_sb,missing)
        P,F=o.get("POS",[]),o.get("FAKE",[])
        if not P or not F: continue
        gp=st.mean(P); gf=st.mean(F)
        pay=1+gp; loss=-gf
        be=loss/(pay-(1-loss)) if pay-(1-loss)>0 else float("nan")
        print(f"{exit_sb:>6}{missing:>9}{len(P):>7}{gp:>+8.1%}{st.median(P):>+9.1%}"
              f"{len(F):>8}{gf:>+8.1%}" + (f"   1 in {1/be:>5.0f}" if be==be and be>0 else "        n/a"))
