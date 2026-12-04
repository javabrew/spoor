"""UNUSUAL points, judged against each name's OWN history. Not aggregates.

The user: "Aggregates will not tell us. Unusual patterns could."

Every test so far - including the timeline one - compared MEDIANS across cases at
some point in time. That asks "do DOWN cases tilt more than UP cases on average
at T-2", which is still an average. It cannot find what Spoor is actually about:
one name, one session, something that does not belong there.

So nothing here is compared across cases until the very last step. For each case
separately:

  tilt_d  = (net puts bought - net calls bought) / total flow,  that session
  size_d  = total OTM flow that session
  baseline = sessions T-5 .. T-15, that name only
  z       = (tilt_d - mu_baseline) / sigma_baseline

An ANOMALY is a session in T-1..T-3 where BOTH
    |z| >= Z          the tilt is unlike this name's own normal
    size_d >= Sx      the flow is at least Sx times its own baseline median
because a wild tilt on a thin session is an artefact, and heavy flow with a
normal tilt is just the earnings ramp.

Direction = the sign of the anomalous tilt. Put-heavy -> DOWN, call-heavy -> UP.
Cases with NO anomaly are NO TRADE and are excluded from the hit rate, never
guessed.

Then the only cross-case question: among anomalies, is the direction right - and
does the anomaly fire as often on NON-MOVERS, which is what killed every
previous detector.

Usage:  python3.12 study/spoor/anomaly.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))


def build(src):
    ev = defaultdict(lambda: {"b": [], "eq": ([], []), "pre": "", "gap": 0.0})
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
            d = date.fromisoformat(r["date"]); k = float(r["strike"])
            bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
        except (TypeError, ValueError):
            continue
        if av + bv > 0:
            e["b"].append((ts, d, r["side"], k, av, bv, c))
    out = {}
    for key, e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        pre = date.fromisoformat(e["pre"])
        agg = defaultdict(lambda: [0.0, 0.0, 0.0])
        for ts, d, side, k, av, bv, c in e["b"]:
            if d > pre or not t:
                continue
            i = bisect.bisect_right(t, ts) - 1
            if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
                continue
            sp = cl[i]
            if not ((k < sp) if side == "P" else (k > sp)):
                continue
            aq, bq = av * c * 100, bv * c * 100
            s = agg[d]
            s[0 if side == "P" else 1] += aq - bq
            s[2] += aq + bq
        days = sorted(d for d in agg if agg[d][2] > 0)
        if len(days) < 13:
            continue
        tilt = {d: (agg[d][0] - agg[d][1]) / agg[d][2] for d in days}
        size = {d: agg[d][2] for d in days}
        out[key] = (days, tilt, size, e["gap"])
    return out


def anomalies(C, Z, Sx, look=3):
    """returns {case: (signed tilt at the most extreme qualifying session, z)}"""
    hit = {}
    for key, (days, tilt, size, gap) in C.items():
        base = days[-15:-4] if len(days) >= 15 else days[:-4]
        if len(base) < 6:
            continue
        bt = [tilt[d] for d in base]
        mu, sg = st.mean(bt), st.pstdev(bt)
        bsz = st.median([size[d] for d in base])
        if sg <= 0 or bsz <= 0:
            continue
        best = None
        for d in days[-look:]:
            z = (tilt[d] - mu) / sg
            if abs(z) < Z or size[d] < Sx * bsz:
                continue
            if best is None or abs(z) > abs(best[1]):
                best = (tilt[d], z, d)
        if best:
            hit[key] = best
    return hit


M = build(H / "panel_earn5.csv")
K = build(H / "panel_ctrl5.csv")
print(f"  movers {len(M)} cases, controls {len(K)} cases (13+ sessions)\n")
print(f"  {'Z':>4}{'Sx':>5}{'fires':>7}{'correct':>9}{'hit':>7}{'binom p':>9}"
      f"{'ctrl fires':>12}{'LR+':>7}   detail")
best = []
for Z in (1.5, 2.0, 2.5, 3.0):
    for Sx in (1.0, 2.0, 4.0):
        hm = anomalies(M, Z, Sx)
        hk = anomalies(K, Z, Sx)
        f = len(hm)
        if f < 4:
            continue
        c = 0; det = []
        for key, (tl, z, d) in hm.items():
            gap = M[key][3]
            ok = (tl > 0 and gap < 0) or (tl < 0 and gap > 0)
            c += ok
            det.append(f"{key[0]}{'+' if ok else '-'}")
        p = sum(math.comb(f, i) for i in range(c, f + 1)) / 2 ** f
        lr = ((f / len(M)) / (len(hk) / len(K))) if hk else float("inf")
        best.append((p, f, c, Z, Sx, len(hk), lr))
        print(f"  {Z:>4.1f}{Sx:>5.1f}{f:>7}{c:>9}{100*c/f:>6.0f}%{p:>9.3f}"
              f"{len(hk):>7}/{len(K):<4}"
              f"{(f'{lr:.2f}' if hk else 'inf'):>7}   {' '.join(det[:8])}")
if best:
    best.sort()
    p, f, c, Z, Sx, nk, lr = best[0]
    print(f"\n  best cell: Z {Z} Sx {Sx} -> {c}/{f} = {100*c/f:.0f}%, "
          f"binom p {p:.3f}, LR+ {lr:.2f}")
    print(f"  {len(best)} cells printed; best-of-{len(best)} is worth about "
          f"{min(1.0, p*len(best)):.2f} after the search.")
