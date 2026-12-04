"""Permanent IV impact, CROSS-WING MATCHED at the bar. Removes the vol ramp.

Version 1 (impact.py) measured each contract's permanent IV step against its own
recent past and found the step POSITIVE everywhere - both wings, both outcomes
(+0.009 to +0.013). That is the earnings vol ramp leaking in: any post-minus-pre
window inherits the drift. Same trap as the previous eight measures, which all
compared a name to its own past.

So the control here is CONTEMPORANEOUS and CROSS-WING. For a put trade in some
5-minute bar, the reference is what the CALL wing's IV did over the same two
windows, in the same name, at the same minute:

    excess_put(t) = perm_put(t) - perm_call(t)

Same ramp, same session, same liquidity - and crucially the control cannot be
polluted by the put buyer's own sweep, which an "other contracts trading now"
control would be.

Also measured: the PERSISTENCE RATIO per wing,

    perm / (|perm| + |reverted|)

which is the shape that should separate information from hedging. A hedger's
step reverts, so the ratio is low. Information does not come back, so it is
high. This is the specific distinction that defeated every volume-based measure
today, where one-sided put buying preceded CRM +22%, OKTA +28%, CRWD +20%.

DEVELOPMENT ONLY on the existing panel - ~70 queries deep, so no p-values are
quoted and the MEDIANS are what matter, not the hit rate. If the medians do not
separate, the measure is not promising and iterating further is fitting.

Usage:  python3.12 study/spoor/impact2.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")
PRE, GAP, POST = 6, 6, 12


def run(src):
    ev = defaultdict(lambda: {"c": defaultdict(list), "eq": ([], []),
                              "pre": "", "gap": 0.0})
    for r in csv.DictReader(open(src)):
        e = ev[(r["sym"], r["anchor"])]
        e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
        try:
            ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
            c = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        if c <= 0:
            continue
        if r["side"] == "EQ":
            e["eq"][0].append(ts); e["eq"][1].append(c); continue
        if r["side"] not in ("P", "C"):
            continue
        try:
            k = float(r["strike"]); v = float(r["volume"] or 0)
            av = float(r["ask_volume"] or 0); bv = float(r["bid_volume"] or 0)
            iv = float(r["iv"])
        except (TypeError, ValueError):
            continue
        if not (0.03 < iv < 6) or v <= 0:
            continue
        e["c"][(r["side"], r["expiry"], k)].append(
            (ts, date.fromisoformat(r["date"]), iv, v, av, bv, c))
    out = []
    for key, e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        if not t:
            continue
        for kk in e["c"]:
            e["c"][kk].sort()
        preday = date.fromisoformat(e["pre"])

        # per (session, bar time, wing): premium-weighted perm and rev
        cell = defaultdict(lambda: [0.0, 0.0, 0.0])
        for (side, exp, k), bars in e["c"].items():
            bysess = defaultdict(list)
            for b in bars:
                if b[1] <= preday:
                    bysess[b[1]].append(b)
            for d, seq in bysess.items():
                for i, (ts, _, iv, v, av, bv, c) in enumerate(seq):
                    pre = [x[2] for x in seq[max(0, i - PRE):i]]
                    post = [x[2] for x in seq[i + GAP:i + POST + GAP]]
                    if len(pre) < 3 or len(post) < 3:
                        continue
                    mp, ms = st.median(pre), st.median(post)
                    if mp <= 0:
                        continue
                    j = bisect.bisect_right(t, ts) - 1
                    if j < 0 or (ts - t[j]).total_seconds() > 3 * 3600:
                        continue
                    sp = cl[j]
                    if not ((k < sp) if side == "P" else (k > sp)):
                        continue
                    perm = (ms - mp) / mp
                    rev = (iv - mp) / mp - perm
                    w = v * c * 100
                    a = cell[(ts, side)]
                    a[0] += perm * w; a[1] += rev * w; a[2] += w

        # CROSS-WING MATCH: keep only bars where BOTH wings traded
        ex, pr = [], {"P": [[0.0, 0.0, 0.0]], "C": [[0.0, 0.0, 0.0]]}
        accP = [0.0, 0.0, 0.0]; accC = [0.0, 0.0, 0.0]
        for (ts, side) in list(cell):
            if side != "P":
                continue
            other = cell.get((ts, "C"))
            if not other or other[2] <= 0:
                continue
            p = cell[(ts, "P")]
            if p[2] <= 0:
                continue
            pp, pc = p[0] / p[2], other[0] / other[2]
            w = min(p[2], other[2])
            ex.append(((pp - pc), w))
            accP[0] += p[0]; accP[1] += p[1]; accP[2] += p[2]
            accC[0] += other[0]; accC[1] += other[1]; accC[2] += other[2]
        if len(ex) < 10 or accP[2] <= 0 or accC[2] <= 0:
            continue
        W = sum(w for _, w in ex)
        excess = sum(x * w for x, w in ex) / W

        def ratio(a):
            p, r = a[0] / a[2], a[1] / a[2]
            den = abs(p) + abs(r)
            return (p / den) if den > 0 else 0.0
        out.append(dict(sym=key[0], gap=e["gap"], excess=excess, nbars=len(ex),
                        persP=ratio(accP), persC=ratio(accC),
                        permP=accP[0] / accP[2], permC=accC[0] / accC[2]))
    return out


rows = run(SRC)
dn = [r for r in rows if r["gap"] < 0]; up = [r for r in rows if r["gap"] > 0]
print(f"  DEVELOPMENT on {SRC.name} - no p-values, medians are the point")
print(f"  {len(rows)} cases with >=10 cross-wing matched bars "
      f"({len(dn)} down, {len(up)} up)\n")
if not rows:
    sys.exit(0)
print(f"    {'':<40}{'DOWN median':>14}{'UP median':>12}{'  separation':>13}")
for lbl, f in (("EXCESS put perm minus call perm", "excess"),
               ("put persistence ratio", "persP"),
               ("call persistence ratio", "persC"),
               ("put perm (raw)", "permP"),
               ("call perm (raw)", "permC")):
    a, b = st.median([r[f] for r in dn]), st.median([r[f] for r in up])
    print(f"    {lbl:<40}{a:>+14.4f}{b:>+12.4f}{a-b:>+13.4f}")
print(f"\n    {'rule':<40}{'n':>4}{'signal':>9}{'trivial':>9}{'edge':>7}")
for lbl, f in (("excess > 0 -> DOWN", lambda r: r["excess"]),
               ("put persistence > call -> DOWN",
                lambda r: r["persP"] - r["persC"]),
               ("excess AND persistence both -> DOWN",
                lambda r: r["excess"] + (r["persP"] - r["persC"]))):
    q = [r for r in rows if f(r) != 0]
    if len(q) < 8:
        continue
    n = len(q); ndn = sum(1 for r in q if r["gap"] < 0)
    hit = sum(1 for r in q
              if (f(r) > 0 and r["gap"] < 0) or (f(r) < 0 and r["gap"] > 0))
    triv = max(ndn, n - ndn)
    print(f"    {lbl:<40}{n:>4}{100*hit/n:>8.0f}%{100*triv/n:>8.0f}%"
          f"{100*(hit-triv)/n:>+6.0f}")
