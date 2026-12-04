"""Dealer-hedging test with a LEE-READY TICK TEST standing in for the NBBO.

The quote backfill is blocked on IB's weekend outage, so side-of-quote is
unavailable for 940 of 967 prints. The tick test is the published fallback:
a print above the previous print in the SAME contract is classified a buy,
below it a sell, equal prices inherit the last classification.

IT ATTENUATES. Misclassification pushes any real effect toward zero, so a
positive result here is meaningful and a null is NOT evidence of absence.
Re-run against the true NBBO when IB returns.

    hedge_sign = +1 (dealer BUYS stock)   call bought, or put sold
    hedge_sign = -1 (dealer SELLS stock)  call sold,   or put bought
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, datetime as dt, random, statistics as st, sys
from collections import defaultdict

H = _os.path.join(SPOOR_HOME, "")
FLOOR = int(sys.argv[1]) if len(sys.argv) > 1 else 1
HOR = [10, 30, 60, 300]

path = defaultdict(list)
for r in csv.DictReader(open(H + "tape_FFIV_stock.csv")):
    path[r["date"]].append((r["ts"], float(r["price"])))
for d in path: path[d].sort()
tms = {d: [x[0] for x in path[d]] for d in path}

def px(d, ts):
    a = path.get(d)
    if not a: return None
    i = bisect.bisect_right(tms[d], ts) - 1
    return a[i][1] if i >= 0 else None

def shift(ts, s):
    return (dt.datetime.fromisoformat(ts) + dt.timedelta(seconds=s)).isoformat()

# tick test, per contract per session, in time order
rows = sorted(csv.DictReader(open(H + "tape_FFIV.csv")),
              key=lambda r: (r["date"], r["expiry"], r["strike"], r["side"], r["ts"]))
ev = []
last = {}
for r in rows:
    key = (r["date"], r["expiry"], r["strike"], r["side"])
    p = float(r["price"]); prev, prevdir = last.get(key, (None, 0))
    if prev is None: d = 0
    elif p > prev: d = +1
    elif p < prev: d = -1
    else: d = prevdir
    last[key] = (p, d)
    if d == 0 or float(r["size"]) < FLOOR: continue
    ev.append(dict(date=r["date"], ts=r["ts"], side=r["side"], size=float(r["size"]),
                   buy=(d > 0), sgn=d * (+1 if r["side"] == "C" else -1)))

print("  FFIV  %d of %d prints classified by tick test (size >= %d)" % (len(ev), len(rows), FLOOR))
c = defaultdict(int)
for e in ev: c[(e["side"], "buy" if e["buy"] else "sell")] += 1
print("  " + "   ".join("%s %s: %d" % (k[0], k[1], v) for k, v in sorted(c.items())))

def vals(events, h, before=False):
    o = []
    for e in events:
        p0 = px(e["date"], e["ts"])
        p1 = px(e["date"], shift(e["ts"], -h if before else h))
        if not p0 or not p1 or p0 <= 0 or p1 <= 0: continue
        ret = 1e4 * ((p0 / p1 - 1) if before else (p1 / p0 - 1))
        o.append(e["sgn"] * ret)
    return o

print("\n  mean( hedge_sign x stock return ) in basis points")
print("  positive = stock moved the way a dealer hedge would push it")
print("  the BAR is the permuted 95th percentile, not zero\n")
print("  %-9s%8s%11s%11s%15s%10s" % ("horizon","n","AFTER","BEFORE","permuted 95th","p"))
rnd = random.Random(11)
for h in HOR:
    a = vals(ev, h); b = vals(ev, h, True)
    if not a: continue
    obs = st.mean(a)
    perm = []
    for _ in range(400):
        sg = [e["sgn"] for e in ev]; rnd.shuffle(sg)
        sh = [dict(e, sgn=s) for e, s in zip(ev, sg)]
        v = vals(sh, h)
        if v: perm.append(st.mean(v))
    perm.sort()
    p = (sum(1 for x in perm if x >= obs) + 1) / (len(perm) + 1)
    print("  %-9s%8d%11.2f%11.2f%15.2f%10.3f" % ("%ds" % h, len(a), obs,
          st.mean(b) if b else float("nan"), perm[int(.95*len(perm))], p))

print("\n  BY WING (a hedging mechanism must show in BOTH)")
print("  %-9s%7s%8s%11s%11s" % ("horizon","wing","n","AFTER","BEFORE"))
for h in HOR:
    for sd in ("C","P"):
        s = [e for e in ev if e["side"] == sd]
        a = vals(s, h); b = vals(s, h, True)
        if not a: continue
        print("  %-9s%7s%8d%11.2f%11.2f" % ("%ds" % h, sd, len(a), st.mean(a),
              st.mean(b) if b else float("nan")))
