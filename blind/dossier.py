"""Per-fire trade-by-trade dossier, outcome-blind (data ends before the anchor session)."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import pandas as pd, numpy as np
H=_os.path.join(SPOOR_HOME, "blind/")
r=pd.read_csv(H+"blind_trades_signed.csv"); oi=pd.read_csv(H+"blind_oi.csv"); f=pd.read_csv(H+"blind_fires.csv")
ns={}; exec(open(_os.path.join(SPOOR_HOME, "dormant_v3.py")).read().split("def arg(")[0], ns)
_,_=ns["fires"](r,oi)
src=open(_os.path.join(SPOOR_HOME, "dormant_v3.py")).read().split("def arg(")[0].replace("    return c[c.total > 5000], dict(","    global ZZ; ZZ=z\n    return c[c.total > 5000], dict(")
ns2={}; exec(src,ns2); ns2["fires"](r,oi); z=ns2["ZZ"]
pd.set_option("display.width",220)
for fr in f.itertuples():
    s,a=fr.sym,fr.anchor
    zz=z[(z.sym==s)&(z.anchor==a)]
    w=r[(r.sym==s)&(r.anchor==a)&(r.sessions_before.between(1,5))]
    print(f"\n################ {s}  anchor {a}  fire total ${fr.total:,.0f}  orders {fr.orders}")
    print("spot range in window:", round(w.spot_at_trade.min(),2), "-", round(w.spot_at_trade.max(),2), "| first", round(w.sort_values('ts').spot_at_trade.iloc[0],2), "last", round(w.sort_values('ts').spot_at_trade.iloc[-1],2))
    for (e,k),g in zz.groupby(["expiry","strike"]):
        o=oi[(oi.sym==s)&(oi.expiry==e)&(oi.strike==k)].sort_values("date")
        allc=r[(r.sym==s)&(r.anchor==a)&(r.expiry==e)&(r.strike==k)&(r.side=="C")].sort_values("ts")
        print(f"  -- {e} {k:g}C   OI stamps: " + " ".join(f"{d[5:]}:{int(v) if v==v else '-'}" for d,v in zip(o.date.tail(9),o.open_interest.tail(9))))
        for t in allc.itertuples():
            mark="Q" if t.ts in set(zz.ts) else " "
            print(f"   {mark} {t.ts[5:19]} s-{int(t.sessions_before) if t.sessions_before==t.sessions_before else '?'} {int(t.lots):4d} @ {t.price:7.2f} ${t.premium:>9,.0f}  {t.aggr if isinstance(t.aggr,str) else 'unsigned':7s} bid {t.bid if t.bid==t.bid else '-'} ask {t.ask if t.ask==t.ask else '-'} legs {t.legs} cond {t.cond if isinstance(t.cond,str) else ''} spot {t.spot_at_trade:.2f}")
    # context: same-day call vs put single-leg flow (all signs), days of fire
    days=set(zz.date)
    ctx=w[w.date.isin(days)]
    piv=ctx.assign(sg=ctx.aggr.fillna("unsigned")).pivot_table(index=["side","legs"],columns="sg",values="premium",aggfunc="sum",fill_value=0).round(0)
    print("  fire-day flow ($):"); print(piv.to_string())
    big=w[w.premium>=20000].sort_values("ts")[["ts","side","expiry","strike","lots","price","premium","aggr","legs","otm_at_trade"]]
    print(f"  orders >= $20k in window ({len(big)}):"); print(big.assign(ts=big.ts.str[5:19]).to_string(index=False) if len(big) else "   none")
