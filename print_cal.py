"""PRINT's window and its dollar bar, measured before either is changed.

Two defects, both found 2026-10-28:

1. PRINT reads only the last SIG_N=3 sessions. KNX put 40,691 contracts into one
   hour on 2026-10-08 and 17,085 more on 10-15 - about $8.6M, 57,776 of it
   sticking as new open interest - and the screen logged `blatant` as $63,420,
   because both blocks were 8 and 13 sessions back. A 3-session window was built
   when the screen was replayed at ONE session of lead. We now enter at 5-10, so
   a print 8 sessions old is exactly the one we want.

2. BLATANT_MIN = $10,000 sits at the 68th percentile of all contract-days at
   moneyness >= 1.12 - a third of them clear it. On its own it selects OPENING
   trades WORSE than baseline (10% vs 17%). All of PRINT's measured
   discrimination is in the volume >= 2x PRIOR OI condition.

Measured at the lead the trade needs, liquidity-controlled, bootstrapped by
NAME, on the panel's 420 events (10%+ gap) against 648 controls.

WHAT THIS CANNOT SEE: the live false-positive cost. A wider window will fire on
more controls too, and that is in the control rate here - but the panel's
controls were built with a 40-day guard around known events, so they are cleaner
than live.

Usage:  python3.12 study/spoor/print_cal.py [lead]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, sys
from collections import defaultdict
import numpy as np

H=pathlib.Path(SPOOR_HOME); D=H/"data"
SIG_MNY, MIN_GAP = 1.12, 0.10

def main():
    lead=int(sys.argv[1]) if len(sys.argv)>1 else 10
    gap={}
    for r in json.loads((D/"events_any.json").read_text()):
        if r.get("gap"): gap[(r["sym"],r["date"])]=float(r["gap"])
    win=defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader((H/"panel_mine.csv").open()):
        try:
            v=float(r["volume"] or 0); o=float(r["open_interest"] or 0)
            c=float(r["close"]); m=float(r["moneyness"])
            s=int(r["sessions_before"]); dte=float(r["dte"])
        except (TypeError,ValueError): continue
        if dte<7 or not (0<=s<=20): continue
        win[(r["group"],r["sym"],r["anchor"])][r["contract"]][s]=(v,o,c,m)
    P=[w for w in win if w[0]=="POS" and gap.get((w[1],w[2]),0)>=MIN_GAP]
    F=[w for w in win if w[0]=="FAKE"]
    both={w[1] for w in P}&{w[1] for w in F}
    P=[w for w in P if w[1] in both]; F=[w for w in F if w[1] in both]
    names=sorted({w[1] for w in P+F})

    def best_print(cons, span):
        """largest qualifying contract-day within `span` sessions of `lead`"""
        bl=0.0
        for con,by in cons.items():
            ss=sorted([s for s in by if s>=lead])
            for s in ss:
                if s>=lead+span: continue
                v,o,c,m=by[s]
                if v<=0 or c<=0 or m<SIG_MNY: continue
                older=[x for x in ss if x>s]
                poi=by[older[0]][1] if older else 0.0
                if poi>=1 and v/poi<2: continue      # the 2x PRIOR OI condition
                bl=max(bl, v*c*100)
        return bl

    rng=np.random.default_rng(2910)
    def ev(fn,lab):
        rp=np.array([fn(x) for x in fp]); rf=np.array([fn(x) for x in ff])
        byn=defaultdict(lambda:([],[]))
        for w,a in zip(P,rp): byn[w[1]][0].append(a)
        for w,a in zip(F,rf): byn[w[1]][1].append(a)
        bs=[]
        for _ in range(2000):
            pick=rng.choice(names,len(names),replace=True)
            a=np.array([t for s in pick for t in byn[s][0]])
            b=np.array([t for s in pick for t in byn[s][1]])
            if len(a)<15 or len(b)<15 or b.mean()==0: continue
            bs.append(a.mean()/b.mean())
        lo,hi=np.percentile(bs,[2.5,97.5]) if bs else (np.nan,np.nan)
        lr=rp.mean()/rf.mean() if rf.mean() else float("nan")
        print(f"  {lab:<34}{rp.mean():>8.0%}{rf.mean():>7.0%}{lr:>7.2f}"
              f"{f'[{lo:.2f}, {hi:.2f}]':>18}{'  <-' if lo>1 else ''}")

    print(f"\n  LEAD {lead}   {len(P)} events, {len(F)} controls, {len(names)} names")
    for span,slab in ((3,"3 sessions (current)"),(6,"6 sessions"),
                      (10,"10 sessions"),(21,"whole window")):
        fp=[best_print(win[w],span) for w in P]
        ff=[best_print(win[w],span) for w in F]
        print(f"\n  PRINT window = {slab}")
        print(f"  {'bar':<34}{'recall':>8}{'ctrl':>7}{'LR':>7}{'95% CI':>18}")
        print("  "+"-"*74)
        for bar in (10_000, 25_000, 100_000, 250_000):
            ev(lambda x,b=bar: x>=b, f"blatant >= ${bar:,}")
    print()

if __name__=="__main__":
    main()
