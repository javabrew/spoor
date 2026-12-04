"""Is 5-minute enough? Resample GOOG's 1m tape and re-run the filter.

The user: "Let's collect ourselves right after gap events. Maybe 5 min is
enough?" That is answerable without new data - resample the 1-minute GOOG tape
into coarser bars and see whether the result survives.

What coarsening costs:
  the spread disqualifier  - both legs of one order still land in the same bar,
                             so matching survives; but UNRELATED opposite prints
                             also land together, so it OVER-disqualifies
  the size threshold       - a 5m bar aggregates 5x the time, so a fixed
                             >=100-contract test is a weaker intensity test.
                             Reported at a fixed threshold and a scaled one.
  retention                - 1m ~1 month, 5m ~3 months. Irrelevant if we collect
                             promptly, but it sets how often the job must run.

Usage:  python3.12 study/spoor/resolution_test.py
"""
import csv, pathlib, statistics as st
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(__file__).parent
ET = timezone(timedelta(hours=-4))
GAP = date(2026, 10, 29)
SP = {date(2026, 10, d): v for d, v in
      [(1, 340.72), (2, 334.91), (5, 340.43), (6, 343.89), (7, 344.63),
       (8, 347.23), (9, 344.87), (12, 347.89), (13, 348.97), (14, 349.69),
       (15, 347.0), (16, 343.73), (19, 336.86), (20, 340.18), (21, 336.37),
       (22, 330.88), (23, 320.85), (26, 317.24), (27, 314.19), (28, 316.89)]}

raw = []
oi = defaultdict(dict)
for f in ("goog_1m.csv", "goog_base_1m.csv"):
    p = H / f
    if not p.exists():
        continue
    for r in csv.DictReader(open(p)):
        if "side" in r and r.get("side", "P") != "P":
            continue
        try:
            d = date.fromisoformat(r["date"])
            ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
            k = float(r["strike"]); v = float(r["volume"] or 0)
            bv = float(r["bid_volume"] or 0); av = float(r["ask_volume"] or 0)
            c = float(r["close"] or 0); o = float(r.get("open_interest") or 0)
        except (TypeError, ValueError):
            continue
        ex = r.get("expiry", "")
        if o > 0:
            oi[(ex, k)][d] = o
        if v > 0 and c > 0 and av + bv > 0 and d < GAP:
            raw.append((ts, ex, k, v, bv, av, c, d))

print(f"  GOOG: {len(raw):,} one-minute put bars with flow, {len(SP)} sessions\n")


def run(mins, minv):
    """bucket into `mins`-minute bars, apply the filter, return per-session counts"""
    buck = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for ts, ex, k, v, bv, av, c, d in raw:
        b = ts.replace(second=0, microsecond=0)
        b = b - timedelta(minutes=b.minute % mins)
        g = buck[(b, ex, k)]
        g[0] += v; g[1] += bv; g[2] += av; g[3] = c
    bars = defaultdict(list)
    for (b, ex, k), g in buck.items():
        bars[(b, ex)].append((k, g[0], (g[2] - g[1]) / (g[2] + g[1]) if g[2] + g[1] else 0, g[3]))
    per, vol = defaultdict(int), defaultdict(float)
    for (b, ex), legs in bars.items():
        d = b.date()
        sp = SP.get(d)
        if not sp:
            continue
        for k, v, imb, c in legs:
            if k < sp:
                vol[d] += v
            if v < minv or imb < 0.50 or k >= sp:
                continue
            if [1 for k2, v2, i2, _ in legs
                if k2 != k and i2 < -0.30 and min(v, v2) / max(v, v2) > 0.5]:
                continue
            ser = oi.get((ex, k), {})
            ds = sorted(ser)
            nx = [x for x in ds if x > d]; pv = [x for x in ds if x <= d]
            if not (nx and pv) or ser[nx[0]] - ser[pv[-1]] <= 0:
                continue
            per[d] += 1
    return per, vol


print(f"  {'interval':<10}{'min vol':>9}{'traces':>8}{'wk-1/10k':>10}"
      f"{'wk-2/10k':>10}{'RATIO':>8}{'eve pct':>9}")
print("  " + "-" * 64)
for mins, minv in ((1, 100), (5, 100), (5, 300), (15, 300), (15, 500),
                   (30, 500), (60, 1000)):
    per, vol = run(mins, minv)
    sess = sorted(d for d in vol if vol[d] > 0)
    if len(sess) < 10:
        continue
    w1, w2 = sess[-5:], sess[-10:-5]
    def dens(w):
        n = sum(per[d] for d in w); v = sum(vol[d] for d in w)
        return (n / v * 10000) if v else 0
    r1, r2 = dens(w1), dens(w2)
    eve = per[date(2026, 10, 28)]
    oth = sorted(per[d] / vol[d] * 10000 for d in sess if d != date(2026, 10, 28))
    ed = per[date(2026, 10, 28)] / vol[date(2026, 10, 28)] * 10000
    pct = 100.0 * sum(1 for x in oth if x < ed) / len(oth)
    lbl = f"{mins}m"
    print(f"  {lbl:<10}{minv:>9}{sum(per.values()):>8}{r1:>10.2f}{r2:>10.2f}"
          f"{(r1/r2 if r2 else float('inf')):>8.2f}{pct:>8.0f}%")
