"""THE WORKING SET (2026-11-17): every CLEAN, SCHEDULED, COMPLETE case in the
PLAYGROUND ONLY. B1/T2 REMOVED (user: "forget it ... do not contaminate with
partial data").
  complete   = 1-min stock bars (IB_eqbar_1min_oct26.csv) AND OI (DX candles /
               oi_exact / oi15) each on >= 4 of the 6 pre-anchor sessions
  clean      = clean_set.py's rule: no TRUNCATED / NO_TICKS, >= 4 pre-anchor
               printing sessions, gap from the daily close series, >= half the
               pre-anchor orders priceable (anchor-day close exists)
  scheduled  = STRICT: the anchor is the first session the SEC 8-K 2.02 release
               could move (released before that session's close, after the
               previous close). data/earn_cal.json.
  sealed TEST156 cases are dropped.
  PAST EARNINGS ONLY: anchor before 2026-11-17 (user, 2026-11-17).
  B1/T2 QUOTE RULE (user, 2026-11-17: "remove B1/T2 IF cannot reconstruct"):
    quoted_share_1k = share of a case's pre-anchor single-leg orders >= $1,000
    that carry a real IB bid/ask (B1/T2: CALLS only - their puts are not quoted). Reported for every case. With
    --enforce-b1t2-quotes, a B1/T2 case below 0.50 is DROPPED. Enforce only after
    the quote sweep has finished on B1/T2 - before that, a low share means
    "not reached yet", not "cannot be reconstructed".
Writes CLEAN_SCHED_cases.csv: one row per case, with the orders file to read."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, datetime as dt
from collections import Counter
H=_os.path.join(SPOOR_HOME, "")
CAL=json.load(open(H+"data/earn_cal.json"))
HOL={dt.date(2026,11,26),dt.date(2026,9,7)}
def is_sess(d): return d.weekday()<5 and d not in HOL
def close_utc(d): return dt.time(20,0) if d < dt.date(2026,11,1) else dt.time(21,0)
def react(z):
    t=dt.datetime.fromisoformat(z.replace("Z","+00:00")).astimezone(dt.timezone.utc); d=t.date()
    if is_sess(d) and t.time()<close_utc(d): return d
    d+=dt.timedelta(1)
    while not is_sess(d): d+=dt.timedelta(1)
    return d
def sched(sym,anchor):
    ev=(CAL.get(sym) or {}).get("ev")
    if not ev: return "unknown"
    a=dt.date.fromisoformat(anchor); near=[react(z) for _,z in ev if z and abs((react(z)-a).days)<=10]
    if a in near: return "yes"
    if near: return "no"
    return "unknown" if max(d for d,_ in ev)<anchor else "no"
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def clean(r): return ("TRUNCATED" not in r["soft_flags"] and "NO_TICKS" not in r["soft_flags"]
                      and int(r["sessions"])>=4 and f(r["gap"]) is not None and f(r["priceable_share"],0)>=0.5)
import sys
ENFORCE = "--enforce-b1t2-quotes" in sys.argv
QS = {}
for of in ("playground_orders.csv",):
    n=Counter(); q=Counter()
    for r in csv.DictReader(open(H+of)):
        if r.get("is_anchor")!="0" or r.get("leg_type")!="SINGLE" or f(r.get("premium"),0)<1000: continue
        # B1/T2 puts are never quoted (calls-only sweep, user: "do not spend many
        # hours"), so for B1/T2 the share is measured on CALLS only.
        if of=="playground_orders_b1t2.csv" and r.get("side")!="C": continue
        c=(r["sym"],r["anchor"]); n[c]+=1; q[c]+= r.get("bid") not in ("","None",None)
    for c in n: QS[(of,c)]=round(q[c]/n[c],4)
out=[]; why=Counter()
import datetime as _d
def pre6(a):
    a=_d.date.fromisoformat(a); out=[]; d=a
    while len(out)<6:
        d-=_d.timedelta(1)
        if d.weekday()<5: out.append(d.isoformat())
    return set(out)
SPOT={}
for r in csv.DictReader(open(H+"IB_eqbar_1min_oct26.csv")): SPOT.setdefault((r["sym"],r["anchor"]),set()).add(r["minute_utc"][:10])
OIN=set()
for fn,u in (("DX_optcandle_perday_oct26.csv","under"),("oi_exact.csv","sym"),("oi15.csv","sym")):
    for r in csv.DictReader(open(H+fn)):
        if f(r.get("open_interest"),0)>0:
            d=r["date"]; OIN.add((r[u], d[:10] if "-" in d else d[:4]+"-"+d[4:6]+"-"+d[6:8]))
for cf,of in (("playground_cases.csv","playground_orders.csv"),):
    for r in csv.DictReader(open(H+cf)):
        if r.get("sealed")=="1": why["sealed TEST156"]+=1; continue
        if not clean(r): why["not clean"]+=1; continue
        p6=pre6(r["anchor"]); c_=(r["sym"],r["anchor"])
        if len(p6 & SPOT.get(c_,set()))<4: why["incomplete: 1-min stock"]+=1; continue
        if sum((r["sym"],d) in OIN for d in p6)<4: why["incomplete: OI"]+=1; continue
        if r["anchor"] >= "2026-11-17": why["anchor not in the past"]+=1; continue
        s=sched(r["sym"],r["anchor"])
        if s!="yes": why["scheduled="+s]+=1; continue
        qs=QS.get((of,(r["sym"],r["anchor"])),0.0)
        if ENFORCE and of=="playground_orders_b1t2.csv" and qs<0.5: why["B1/T2 quotes < 50% (cannot reconstruct)"]+=1; continue
        out.append({"quoted_share_1k":qs,"orders_file":of,"draw":r.get("draw",""),"sym":r["sym"],"anchor":r["anchor"],
                    "gap":r["gap"],"segment":r["segment"],"sessions":r["sessions"],"priceable_share":r["priceable_share"]})
w=csv.DictWriter(open(H+"CLEAN_SCHED_cases.csv","w",newline=""),fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print("dropped:",dict(why))
print("CLEAN + SCHEDULED: %d cases -> CLEAN_SCHED_cases.csv" % len(out))
t=Counter((o["orders_file"],o["segment"]) for o in out)
print("  BY BAND", {s:t[("playground_orders.csv",s)] for s in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10")})
print("  by draw:", Counter(o["draw"] for o in out))
for of in ("playground_orders.csv",):
    v=sorted(o["quoted_share_1k"] for o in out if o["orders_file"]==of)
    if v: print("  quoted_share_1k %-27s median %.2f | cases >= 0.50: %d of %d%s" % (of, v[len(v)//2], sum(x>=0.5 for x in v), len(v), "  (ENFORCED for B1/T2)" if ENFORCE else "  (reported, not enforced)"))
