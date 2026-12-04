"""Read ONE batch-1 case at ORDER level, WITH open interest.

OI adds three things no trade record can supply:
  OPEN%     dOI/size, where dOI = OI(d+1)-OI(d). OI lags one session.
            +100 = the order opened new positions. -100 = it closed them.
            A CLOSE carries no view about the future - it is someone leaving.
  PRIOR     OI(d)/size. Low = a fresh strike; high = adding to an established one.
  SURVIVES  OI at the anchor vs the peak OI built during the span. If the
            position vanished before the event, the actor exited and was never
            positioned for it.

ZEROS ARE MISSING DATA, not zero positions - blank in the file, shown as "-".
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, datetime as dt, statistics as st, sys, pathlib
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
SYM = sys.argv[1]
TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 14

rows = [r for r in csv.DictReader(open(H/"batch1_ticks.csv")) if r["sym"] == SYM]
if not rows: print("no rows for", SYM); sys.exit()
for r in rows:
    r["size"] = float(r["size"]); r["prem"] = float(r["prem"]); r["price"] = float(r["price"])
    r["strike"] = float(r["strike"])
    r["S"] = float(r["spot_at_trade"]) if r["spot_at_trade"] else 0.0
    r["otm"] = float(r["otm_at_trade"]) if r["otm_at_trade"] else 0.0
anchor = rows[0]["anchor"]

# ---- OI by contract and date ----------------------------------------------
OI = defaultdict(dict); VOL = defaultdict(dict)
for r in csv.DictReader(open(H/"batch1_oi.csv")):
    if r["sym"] != SYM: continue
    key = (r["expiry"][:10], float(r["strike"]), r["side"])
    if r["open_interest"]: OI[key][r["date"]] = float(r["open_interest"])
    if r["volume"]: VOL[key][r["date"]] = float(r["volume"])

def iso(e):      # expiry in the tick file is YYYYMMDD
    return "%s-%s-%s" % (e[:4], e[4:6], e[6:8]) if len(e) == 8 else e
def d2(d):       # trade date YYYYMMDD -> ISO
    return "%s-%s-%s" % (d[:4], d[4:6], d[6:8])

def vol_stats(exp, k, side, tradedate, size):
    """share  = this order as a fraction of the contract's WHOLE DAY volume.
              1.0 means one actor was the entire day in that contract.
       vol_oi = day volume / prior OI. The classic unusual-activity ratio:
              >1 means more traded that day than existed in open positions.
       unusual = day volume / that contract's median volume over the span."""
    v = VOL.get((iso(exp), k, side)) or {}
    oim = OI.get((iso(exp), k, side)) or {}
    td = d2(tradedate)
    day = v.get(td)
    if not day: return None, None, None
    share = size/day if day else None
    prior = oim.get(td)
    vol_oi = (day/prior) if prior and prior > 0 else None
    other = [x for d, x in v.items() if d != td and x > 0]
    unusual = (day/st.median(other)) if other else None
    return share, vol_oi, unusual

def oi_stats(exp, k, side, tradedate, size):
    m = OI.get((iso(exp), k, side)) or {}
    if not m: return None, None, None
    ds = sorted(m)
    td = d2(tradedate)
    cur = m.get(td)
    nxt = next((m[x] for x in ds if x > td), None)
    doi = (nxt - cur) if (cur is not None and nxt is not None) else None
    openf = (100*doi/size) if doi is not None and size else None
    prior = (cur/size) if cur is not None and size else None
    pre = [m[x] for x in ds if x <= anchor]
    at = next((m[x] for x in ds if x >= anchor), None)
    surv = (100*at/max(pre)) if (pre and at and max(pre) > 0) else None
    return openf, prior, surv

# ---- orders ----------------------------------------------------------------
O = defaultdict(list)
for r in rows: O[(r["date"], r["ts"], r["expiry"], r["strike"], r["side"])].append(r)
orders = []
for k, g in O.items():
    sz = sum(x["size"] for x in g)
    orders.append(dict(date=k[0], ts=k[1], expiry=k[2], strike=k[3], side=k[4], size=sz,
        prints=len(g), venues=len({x["exch"] for x in g}), prem=sum(x["prem"] for x in g),
        S=g[0]["S"], otm=g[0]["otm"], conds="".join(sorted({x["cond"] for x in g if x["cond"]}))))
byts = defaultdict(list)
for o in orders: byts[(o["date"], o["ts"])].append(o)
pk = {}
for k, g in byts.items():
    for i in range(len(g)):
        for j in range(i+1, len(g)):
            a, b = g[i], g[j]
            if (a["expiry"],a["strike"],a["side"]) == (b["expiry"],b["strike"],b["side"]): continue
            if min(a["size"],b["size"])/max(a["size"],b["size"]) >= 0.9: pk[id(a)]=pk[id(b)]=2

sizes = sorted(o["size"] for o in orders); med = st.median(sizes)
print("  CASE %s   anchor %s   %d prints -> %d ORDERS   $%s premium" % (
    SYM, anchor, len(rows), len(orders), format(int(sum(o['prem'] for o in orders)), ",")))
print("  order size: median %.0f  p90 %.0f  max %.0f    sweeps %d   package legs %d" % (
    med, sizes[int(.9*len(sizes))], sizes[-1],
    sum(1 for o in orders if o["venues"] >= 3), len(pk)))
print()
print("  TOP %d ORDERS. xmed = multiple of this case's median. spot AT THE TRADE." % TOP)
print("  open%  dOI/size: + opened positions, - closed them")
print("  surv%  OI at the anchor / peak OI built - did the position survive to the event")
print("  share  this order / the contract's WHOLE DAY volume (1.00 = one actor was the day)")
print("  v/oi   day volume / prior OI      unus  day volume / that contract's median day")
print()
print("  %-9s%-9s%-9s%6s%4s%7s%7s%6s%6s%8s%7s%6s%6s%6s%6s%5s%6s" % (
    "date","time","expiry","strike","sd","otm%","size","xmed","venue","prem$k",
    "open%","surv%","share","v/oi","unus","cond","type"))
for o in sorted(sorted(orders, key=lambda o: -o["size"])[:TOP], key=lambda o: (o["date"], o["ts"])):
    openf, prior, surv = oi_stats(o["expiry"], o["strike"], o["side"], o["date"], o["size"])
    share, vol_oi, unus = vol_stats(o["expiry"], o["strike"], o["side"], o["date"], o["size"])
    typ = "pkg" if id(o) in pk else ("sweep" if o["venues"]>=3 else
          ("BLOCK" if o["prints"]==1 and o["venues"]==1 else ""))
    print("  %-9s%-9s%-9s%6.0f%4s%7.1f%7.0f%6.0f%6d%8.0f%7s%6s%6s%6s%6s%5s%6s" % (
        o["date"], o["ts"][11:19], o["expiry"], o["strike"], o["side"], o["otm"],
        o["size"], o["size"]/med, o["venues"], o["prem"]/1000,
        ("%+.0f" % openf) if openf is not None else "-",
        ("%.0f" % surv) if surv is not None else "-",
        ("%.2f" % share) if share is not None else "-",
        ("%.1f" % vol_oi) if vol_oi is not None else "-",
        ("%.1f" % unus) if unus is not None else "-",
        o["conds"] or "-", typ))
cov = sum(1 for o in orders if oi_stats(o["expiry"],o["strike"],o["side"],o["date"],o["size"])[0] is not None)
print()
print("  OI coverage: %d of %d orders have a usable dOI (%.0f%%)" % (cov, len(orders), 100*cov/len(orders)))
