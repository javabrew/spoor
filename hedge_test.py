"""Is the stock move after an option print attributable to dealer hedging?

MECHANICS. A customer who BUYS a put leaves the dealer short the put = long
delta, so the dealer SELLS stock. A customer who BUYS a call leaves the dealer
short the call = short delta, so the dealer BUYS stock. Reverse both if the
customer sold. So:

    hedge_sign = +1  (dealer BUYS stock)   call at ASK, or put at BID
    hedge_sign = -1  (dealer SELLS stock)  call at BID, or put at ASK

TEST. mean( hedge_sign * forward stock return ) > 0.

THREE CONTROLS, because the effect is easy to manufacture:
  BEFORE  the same quantity on the return BEFORE the print. A hedge acts only
          afterwards; if before looks the same, it is momentum, not hedging.
  PERMUTED  shuffle print timestamps within the session, keep the stock path.
          The bar is this distribution, never zero.
  SPLIT   calls and puts separately. If only one wing shows it, it is not a
          hedging mechanism.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, random, statistics as st, sys
from collections import defaultdict

H = _os.path.join(SPOOR_HOME, "")
EPS = 0.005
FLOOR = int(sys.argv[1]) if len(sys.argv) > 1 else 10
HORIZONS = [10, 30, 60, 300]

# ---- stock path per session ------------------------------------------------
path = defaultdict(list)
for r in csv.DictReader(open(H + "tape_FFIV_stock.csv")):
    path[r["date"]].append((r["ts"], float(r["price"])))
for d in path:
    path[d].sort()
times = {d: [x[0] for x in path[d]] for d in path}

def px_at(d, ts):
    a = path.get(d)
    if not a: return None
    i = bisect.bisect_right(times[d], ts) - 1
    return a[i][1] if i >= 0 else None

def shift(ts, secs):
    # ts is ISO with offset: 2026-10-27T13:30:03+00:00
    import datetime as dt
    t = dt.datetime.fromisoformat(ts)
    return (t + dt.timedelta(seconds=secs)).isoformat()

def qside(px, bid, ask):
    if bid == "" or ask == "": return None
    px, bid, ask = float(px), float(bid), float(ask)
    if ask <= bid: return None
    if px > ask + EPS or px < bid - EPS: return None      # outside NBBO, side unclear
    if px >= ask - EPS: return "ASK"
    if px <= bid + EPS: return "BID"
    return None                                            # inside, side unclear

# ---- events ---------------------------------------------------------------
ev = []
for r in csv.DictReader(open(H + "tape_FFIV.csv")):
    if float(r["size"]) < FLOOR: continue
    q = qside(r["price"], r["bid"], r["ask"])
    if q is None: continue
    sgn = (+1 if q == "ASK" else -1) * (+1 if r["side"] == "C" else -1)
    ev.append(dict(date=r["date"], ts=r["ts"], side=r["side"], q=q, sgn=sgn,
                   size=float(r["size"])))

print("  FFIV, prints of %d+ lots with an unambiguous side of the quote: %d" % (FLOOR, len(ev)))
if not ev:
    print("  nothing to test"); sys.exit()
bq = defaultdict(int)
for e in ev: bq[(e["side"], e["q"])] += 1
print("  " + "   ".join("%s at %s: %d" % (k[0], k[1], v) for k, v in sorted(bq.items())))

def stat(events, h, before=False):
    vals = []
    for e in events:
        p0 = px_at(e["date"], e["ts"])
        p1 = px_at(e["date"], shift(e["ts"], -h if before else h))
        if not p0 or not p1 or p0 <= 0: continue
        ret = 1e4 * ((p0 / p1 - 1) if before else (p1 / p0 - 1))
        vals.append(e["sgn"] * ret)
    return vals

print("\n  mean( hedge_sign x stock return ), in basis points")
print("  positive = the stock moved the way a dealer hedge would push it\n")
print("  %-10s%10s%12s%12s%14s%14s" % ("horizon", "n", "AFTER", "BEFORE", "permuted 95th", "verdict"))
rnd = random.Random(3)
for h in HORIZONS:
    a = stat(ev, h); b = stat(ev, h, before=True)
    if not a: continue
    obs = st.mean(a)
    perm = []
    for _ in range(400):
        sh = [dict(e) for e in ev]
        sgns = [e["sgn"] for e in sh]; rnd.shuffle(sgns)
        for e, s in zip(sh, sgns): e["sgn"] = s
        v = stat(sh, h)
        if v: perm.append(st.mean(v))
    perm.sort()
    p95 = perm[int(.95 * len(perm))] if perm else float("nan")
    p = (sum(1 for x in perm if x >= obs) + 1) / (len(perm) + 1)
    print("  %-10s%10d%12.2f%12.2f%14.2f%14s" % (
        "%ds" % h, len(a), obs, st.mean(b) if b else float("nan"), p95,
        "p=%.3f" % p))

print("\n  SPLIT BY WING (same quantity, calls and puts separately)")
print("  %-10s%8s%12s%10s%12s" % ("horizon", "wing", "n", "AFTER", "BEFORE"))
for h in HORIZONS:
    for sd in ("C", "P"):
        s = [e for e in ev if e["side"] == sd]
        a = stat(s, h); b = stat(s, h, before=True)
        if not a: continue
        print("  %-10s%8s%12d%10.2f%12.2f" % ("%ds" % h, sd, len(a), st.mean(a),
              st.mean(b) if b else float("nan")))

print("\n  SIZE-WEIGHTED (a hedge should scale with contracts)")
print("  %-10s%10s%14s%14s" % ("horizon", "n", "weighted bp", "permuted 95th"))
for h in HORIZONS:
    num = den = 0.0; parts = []
    for e in ev:
        p0 = px_at(e["date"], e["ts"]); p1 = px_at(e["date"], shift(e["ts"], h))
        if not p0 or not p1 or p0 <= 0: continue
        parts.append((e["size"], e["sgn"] * 1e4 * (p1 / p0 - 1)))
    if not parts: continue
    obs = sum(w * v for w, v in parts) / sum(w for w, _ in parts)
    perm = []
    for _ in range(400):
        vs = [v for _w, v in parts]; rnd.shuffle(vs)
        perm.append(sum(w * v for (w, _), v in zip(parts, vs)) / sum(w for w, _ in parts))
    perm.sort()
    print("  %-10s%10d%14.2f%14.2f" % ("%ds" % h, len(parts), obs, perm[int(.95 * len(perm))]))
