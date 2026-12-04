"""NET directional flow: bearish vs bullish dollars, not one wing at a time.

The user: "If we only could see that some RAMP down (long puts, short calls
with OI up) metric goes up with post-announcement stock fall, and other RAMP up
metric (long calls, short puts) goes up with post-announcement rally (possibly
relative to volume) that would help to decide are we going short or long or no
trade."

WHY THIS IS DIFFERENT FROM RAMP. RAMP used only BOUGHT flow on each wing -
ask-side puts, ask-side calls - and treated bid-side volume only as a rejection
filter. So a sold call, which is a bearish position, counted for nothing. Here
each side of the market contributes to the direction it actually expresses:

    bearish$ = OTM puts bought at the ASK  +  OTM calls sold at the BID
    bullish$ = OTM calls bought at the ASK +  OTM puts sold at the BID

AND IT ATTACKS THE REASON RAMP DIED. The sweep showed trace counts rise in ALL
FOUR cells before every earnings release - a level effect from the known date.
A level common to both wings CANCELS in a share or a difference, so
bear_share = bearish / (bearish + bullish) is immune to it by construction.
That is the point of measuring the contrast rather than the level.

TWO HONEST WEAKNESSES, stated before any result:
  1. OPRA does not publish trade side. bid_volume / ask_volume is DXFeed's own
     quote-rule inference, so "sold" is an estimate. It is the same data the
     ask-side half of RAMP already relied on, no worse and no better.
  2. A sold call is not always bearish. Covered-call writing is routine income,
     and cash-secured put selling is routine too. So both scores carry a large
     non-directional component that no filter here removes.

Reports the level (week 1 bear share) and the SHIFT (week 1 minus week 2), each
with a sign test, an AUC against the luck band, and a permutation.

Usage:  python3.12 study/spoor/direction_net.py [panel.csv] [min_leg_$] [oi_on]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, random, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")
MINLEG = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
OION = (sys.argv[3].lower() in ("1", "true", "on")) if len(sys.argv) > 3 else False

ev = defaultdict(lambda: {"b": [], "oi": defaultdict(dict),
                          "eq": ([], []), "pre": "", "gap": 0.0})
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if r["side"] == "EQ":
        if c > 0:
            e["eq"][0].append(ts); e["eq"][1].append(c)
        continue
    if r["side"] not in ("P", "C"):
        continue
    try:
        d = date.fromisoformat(r["date"]); k = float(r["strike"])
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if c > 0 and (av + bv) > 0:
        e["b"].append((ts, d, r["expiry"], r["side"], k, av, bv, c))
for e in ev.values():
    z = sorted(zip(*e["eq"])) if e["eq"][0] else []
    e["eq"] = ([a for a, _ in z], [b for _, b in z])


def spot_at(e, ts):
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def oi_rose(e, side, exp, k, d):
    s2 = e["oi"].get((side, exp, k), {})
    ds = sorted(s2)
    nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
    return bool(nx and pv) and s2[nx[0]] - s2[pv[-1]] > 0


def score(e):
    """per-session bearish and bullish dollars, pre-release only"""
    bear, bull = defaultdict(float), defaultdict(float)
    pre = date.fromisoformat(e["pre"])
    for ts, d, exp, side, k, av, bv, c in e["b"]:
        if d > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            continue
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        if OION and not oi_rose(e, side, exp, k, d):
            continue
        aq, bq = av * c * 100, bv * c * 100
        if side == "P":
            if aq >= MINLEG:
                bear[d] += aq          # puts BOUGHT -> bearish
            if bq >= MINLEG:
                bull[d] += bq          # puts SOLD   -> bullish
        else:
            if bq >= MINLEG:
                bear[d] += bq          # calls SOLD   -> bearish
            if aq >= MINLEG:
                bull[d] += aq          # calls BOUGHT -> bullish
    days = sorted(set(bear) | set(bull))
    days = [d for d in days if (bear[d] + bull[d]) > 0 and d <= pre]
    if len(days) < 10:
        return None
    w1, w2 = days[-5:], days[-10:-5]
    def sh(ws):
        a = sum(bear[d] for d in ws); b = sum(bull[d] for d in ws)
        return (a / (a + b)) if (a + b) > 0 else None, a + b
    s1, t1 = sh(w1); s2_, t2 = sh(w2)
    if s1 is None or s2_ is None:
        return None
    return s1, s2_, s1 - s2_, t1, t2


def sign_p(v):
    a = sum(1 for z in v if z > 0); b = sum(1 for z in v if z < 0); n = a + b
    p = (sum(math.comb(n, i) for i in range(a, n + 1)) / 2 ** n) if n else 1.0
    return a, n, p


def auc(a, b):
    a2 = sorted(a); t = 0.0
    for z in b:
        l = bisect.bisect_left(a2, z); r = bisect.bisect_right(a2, z)
        t += (len(a2) - r) + 0.5 * (r - l)
    return t / (len(a) * len(b))


rows = []
for key, e in ev.items():
    s = score(e)
    if s is None:
        continue
    rows.append(dict(sym=key[0], anc=key[1], gap=e["gap"], w1=s[0], w2=s[1],
                     shift=s[2], t1=s[3], t2=s[4]))

print(f"  source {SRC.name}   min leg ${MINLEG:,.0f}   OI clause "
      f"{'ON' if OION else 'OFF'}")
print(f"  {len(ev)} cases, {len(rows)} scored\n")
if len(rows) < 10:
    sys.exit(0)

dn = [r for r in rows if r["gap"] < 0]
up = [r for r in rows if r["gap"] > 0]
print(f"  BEAR SHARE = bearish$ / (bearish$ + bullish$),  OTM only")
print(f"    {'':<22}{'DOWN cases':>16}{'UP cases':>16}{'   gap':>10}")
for lbl, f in (("week 1 level", "w1"), ("week 2 level", "w2"),
               ("SHIFT w1 - w2", "shift")):
    a = st.median([r[f] for r in dn]); b = st.median([r[f] for r in up])
    print(f"    {lbl:<22}{a:>16.4f}{b:>16.4f}{a-b:>+10.4f}")

print(f"\n  n {len(dn)} down vs {len(up)} up")
random.seed(5)
for lbl, f in (("week 1 level", "w1"), ("SHIFT w1 - w2", "shift")):
    d2 = [r[f] for r in dn]; u2 = [r[f] for r in up]
    a = auc(d2, u2)
    fl = 0.5 + 1.96 * math.sqrt((0.25 + (len(d2)-1)/12 + (len(u2)-1)/12)
                                / (len(d2) * len(u2)))
    pool = d2 + u2
    null = []
    for _ in range(5000):
        random.shuffle(pool)
        null.append(auc(pool[:len(d2)], pool[len(d2):]))
    p = sum(1 for q in null if q >= a) / len(null)
    print(f"    {lbl:<16} AUC {a:.3f}   luck band reaches {fl:.3f}   "
          f"permuted p {p:.3f}")

print(f"\n  SIGN TEST - is the shift toward bearish on DOWN and bullish on UP?")
ad, nd, pd_ = sign_p([r["shift"] for r in dn])
au, nu, pu = sign_p([-r["shift"] for r in up])
print(f"    DOWN cases, shift > 0 (more bearish):  {ad}/{nd}  p={pd_:.3f}")
print(f"    UP   cases, shift < 0 (more bullish):  {au}/{nu}  p={pu:.3f}")

print(f"\n  CASE DETAIL  (bear share: w2 -> w1)")
print(f"    {'sym':<7}{'anchor':<12}{'move%':>8}{'w2':>8}{'w1':>8}{'shift':>9}"
      f"{'$ wk1':>14}")
for r in sorted(rows, key=lambda z: z["gap"]):
    print(f"    {r['sym']:<7}{r['anc']:<12}{r['gap']:>+8.2f}{r['w2']:>8.3f}"
          f"{r['w1']:>8.3f}{r['shift']:>+9.3f}{r['t1']:>14,.0f}")
