"""RAMP on the RANDOM EARNINGS sample - with the false-positive arm.

WHAT IS DIFFERENT FROM ramp_2x2.py, which scored the gap-selected panel:

  1. SELECTION WAS BLIND. Cases came off the SEC earnings calendar, not off a
     list of 10% moves. So "RAMP fired and nothing happened" is observable here
     for the first time, and the 2x2 of fired/not against moved/not can be
     filled in. The gap-selected panels could only ever show false negatives.

  2. SPOT IS INTRADAY. ramp_2x2.py judged OTM against the prior close held
     fixed all session. That was the 4th occurrence of the same error and 39% of
     traces sit closer to spot than a typical one-day move, so it mattered.
     Here moneyness uses the underlying's own 5-minute close at the time of the
     bar, from the EQ rows in the same panel.

  3. THE BOUNDARY IS PRE_END, NOT THE ANCHOR. pre_end is the last session that
     closed BEFORE the release - the report date for an after-close release, the
     prior session for a before-open one. It is carried per case rather than
     re-derived, because deriving it wrong once already dated an outcome a
     session early.

  4. THE OUTCOME IS CONTINUOUS. With a blind draw most cases do not move 10%,
     so thresholding throws away most of the sample. The headline is the rank
     correlation between RAMP and the realised move, with the threshold 2x2
     reported underneath it.

Every statistic is permuted, never read off a p-value alone: AUC significance is
not P&L significance and a classification score is not an edge.

Usage:  python3.12 study/spoor/earn_ramp.py [min_prem] [min_span_prem] [min_traces]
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
MD = float(sys.argv[1]) if len(sys.argv) > 1 else 25000
FLOOR = float(sys.argv[2]) if len(sys.argv) > 2 else 250000
MINTR = int(sys.argv[3]) if len(sys.argv) > 3 else 3
SRC = H / "panel_earn5.csv"

ev = defaultdict(lambda: {"b": defaultdict(list), "oi": defaultdict(dict),
                          "eq": ([], []), "gap": 0.0, "pre": ""})
for r in csv.DictReader(open(SRC)):
    key = (r["sym"], r["anchor"])
    e = ev[key]
    e["gap"] = float(r["gap"]); e["pre"] = r["pre_end"]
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
        d = date.fromisoformat(r["date"])
        k = float(r["strike"]); v = float(r["volume"] or 0)
        bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        o = float(r["open_interest"] or 0)
    except (TypeError, ValueError):
        continue
    if o > 0:
        e["oi"][(r["side"], r["expiry"], k)][d] = o
    if v > 0 and c > 0 and av + bv > 0:
        e["b"][(ts, r["expiry"], r["side"])].append((k, v, (av - bv) / (av + bv), c))

for e in ev.values():
    z = sorted(zip(*e["eq"])) if e["eq"][0] else []
    e["eq"] = ([a for a, _ in z], [b for _, b in z])


def spot_at(e, ts):
    """the underlying's price AT THE TIME of the bar, never a stale close"""
    t, c = e["eq"]
    if not t:
        return None
    i = bisect.bisect_right(t, ts) - 1
    if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
        return None
    return c[i]


def ramp(e, side):
    per, prem = defaultdict(int), defaultdict(float)
    pre = date.fromisoformat(e["pre"])
    miss = 0
    for (ts, exp, sd), legs in e["b"].items():
        if sd != side or ts.date() > pre:
            continue
        sp = spot_at(e, ts)
        if sp is None:
            miss += 1
            continue
        d = ts.date()
        for k, v, imb, c in legs:
            if not ((k < sp) if side == "P" else (k > sp)):
                continue
            prem[d] += v * c * 100
            if v * c * 100 < MD or imb < 0.50:
                continue
            if [1 for k2, v2, i2, _ in legs
                if k2 != k and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            s2 = e["oi"].get((side, exp, k), {})
            ds = sorted(s2)
            nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
            if not (nx and pv) or s2[nx[0]] - s2[pv[-1]] <= 0:
                continue
            per[d] += 1
    sess = sorted(d for d in prem if prem[d] > 0 and d <= pre)
    if len(sess) < 10:
        return None, 0
    w1, w2 = sess[-5:], sess[-10:-5]
    p1 = sum(prem[d] for d in w1); p2 = sum(prem[d] for d in w2)
    if p1 < FLOOR or p2 < FLOOR:
        return None, 0
    n1, n2 = sum(per[d] for d in w1), sum(per[d] for d in w2)
    # A TRACE FLOOR. Without it the $250k premium floor let through cases
    # decided by one trace against zero, and those signs ran the table.
    if n1 + n2 < MINTR:
        return None, n1 + n2
    return (n1 / p1 * 1e6) - (n2 / p2 * 1e6), n1 + n2


rows = []
for (sym, anc), e in ev.items():
    rp, np_ = ramp(e, "P")
    rc, nc = ramp(e, "C")
    if rp is None and rc is None:
        continue
    rows.append(dict(sym=sym, anc=anc, gap=e["gap"], P=rp, C=rc,
                     nP=np_, nC=nc))

print(f"  source {SRC.name}   trace >= ${MD:,.0f}   span >= ${FLOOR:,.0f}   "
      f"min traces {MINTR}")
print(f"  {len(ev)} cases collected, {len(rows)} with at least one wing scored")
if not rows:
    sys.exit(0)

mv = [r["gap"] for r in rows]
print(f"\n  OUTCOMES in the scored set (selection was blind to these)")
print(f"    median move {st.median(mv):+.2f}%   "
      f">=10% {sum(1 for x in mv if abs(x)>=10)}   "
      f">=5% {sum(1 for x in mv if abs(x)>=5)}   "
      f"up {sum(1 for x in mv if x>0)} / down {sum(1 for x in mv if x<0)}")


def spearman(a, b):
    def rk(v):
        s = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v); i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and v[s[j + 1]] == v[s[i]]:
                j += 1
            for q in range(i, j + 1):
                r[s[q]] = (i + j) / 2 + 1
            i = j + 1
        return r
    ra, rb = rk(a), rk(b)
    ma, mb = st.mean(ra), st.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra)
                    * sum((y - mb) ** 2 for y in rb))
    return num / den if den else 0.0


def sg(sel, f):
    v = [x[f] for x in sel if x[f] is not None]
    a = sum(1 for z in v if z > 0); b = sum(1 for z in v if z < 0)
    n = a + b
    pv = (sum(math.comb(n, i) for i in range(a, n + 1)) / 2 ** n) if n else 1.0
    return f"{a}/{n}", pv, (st.median(v) if v else 0.0)


print(f"\n  THE 2x2 - is RAMP positive?   (diagonal = signal, off = control)")
print(f"    {'':<14}{'PUT RAMP':>28}{'CALL RAMP':>28}")
print(f"    {'':<14}{'pos/n':>10}{'p':>8}{'median':>10}"
      f"{'pos/n':>10}{'p':>8}{'median':>10}")
print("    " + "-" * 70)
for lbl, pick in (("DOWN cases", lambda r: r["gap"] < 0),
                  ("UP cases", lambda r: r["gap"] > 0)):
    sel = [r for r in rows if pick(r)]
    ap, pp, mp = sg(sel, "P")
    ac, pc, mc = sg(sel, "C")
    print(f"    {lbl:<14}{ap:>10}{pp:>8.3f}{mp:>10.2f}"
          f"{ac:>10}{pc:>8.3f}{mc:>10.2f}")
print(f"    cells that SHOULD fire: DOWN/PUT and UP/CALL")
print(f"    cells that should NOT:  DOWN/CALL and UP/PUT")

print(f"\n  HEADLINE - does RAMP rank the realised move?  (permuted, 5000 draws)")
print(f"    {'wing':<8}{'n':>5}{'rho':>9}{'perm p':>9}   expected sign")
random.seed(7)
for side, want in (("P", "negative"), ("C", "positive")):
    s = [r for r in rows if r[side] is not None]
    if len(s) < 8:
        print(f"    {side:<8}{len(s):>5}      too few to rank")
        continue
    x = [r[side] for r in s]; y = [r["gap"] for r in s]
    obs = spearman(x, y)
    null = []
    for _ in range(5000):
        z = x[:]; random.shuffle(z)
        null.append(spearman(z, y))
    if want == "negative":
        p = sum(1 for q in null if q <= obs) / len(null)
    else:
        p = sum(1 for q in null if q >= obs) / len(null)
    print(f"    {side:<8}{len(s):>5}{obs:>+9.3f}{p:>9.3f}   {want}")

print(f"\n  THE 2x2 THE GAP-SELECTED PANELS COULD NOT SHOW")
print(f"    PUT RAMP > 0  against a realised drop of 5% or worse")
s = [r for r in rows if r["P"] is not None]
if len(s) >= 8:
    tp = sum(1 for r in s if r["P"] > 0 and r["gap"] <= -5)
    fp = sum(1 for r in s if r["P"] > 0 and r["gap"] > -5)
    fn = sum(1 for r in s if r["P"] <= 0 and r["gap"] <= -5)
    tn = sum(1 for r in s if r["P"] <= 0 and r["gap"] > -5)
    print(f"              {'drop<=-5%':>11}{'no drop':>10}")
    print(f"      fired   {tp:>11}{fp:>10}")
    print(f"      quiet   {fn:>11}{tn:>10}")
    sens = tp / (tp + fn) if tp + fn else 0
    spec = tn / (tn + fp) if tn + fp else 0
    print(f"      sensitivity {sens:.2f}   specificity {spec:.2f}   "
          f"false positives {fp} of {tp+fp} fires")
    if spec < 1 and tp + fn:
        print(f"      LR+ {sens/(1-spec):.2f}" if spec < 1 else "")

print(f"\n  CASE DETAIL")
print(f"    {'sym':<7}{'anchor':<12}{'move%':>8}{'PUT RAMP':>11}{'nP':>5}"
      f"{'CALL RAMP':>11}{'nC':>5}")
for r in sorted(rows, key=lambda z: z["gap"]):
    f = lambda v: f"{v:>+11.2f}" if v is not None else f"{'-':>11}"
    print(f"    {r['sym']:<7}{r['anc']:<12}{r['gap']:>+8.2f}{f(r['P'])}"
          f"{r['nP']:>5}{f(r['C'])}{r['nC']:>5}")
