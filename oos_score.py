"""Score the FROZEN spec on the out-of-sample draw. No parameters to choose.

The spec is fixed at study/spoor/FROZEN_t2window.md and nothing here may change
it. The only judgement permitted was made before the data existed:

    WINDOW  = T-2 15:00-16:00 ET  plus  T-1 09:30-10:00 ET
    OTM     = put strike < spot AT THE TIME, call strike > spot at the time
    TILT    = [ (put ask$ - put bid$) - (call ask$ - call bid$) ] / total$
    TILT > 0 -> predict DOWN,  TILT < 0 -> predict UP,  no bars -> NO TRADE
    PASS >= 65% on >= 25 cases,  FAIL < 55%,  between -> keep collecting

Hourly bars substitute for 5-minute because 5-minute does not reach back this
far. The window is exactly two hourly candles and the signal sums over it, so
this should be lossless for THIS signal - but it IS a substitution, and the ET
hour alignment is printed below rather than assumed.

Usage:  python3.12 study/spoor/oos_score.py [panel.csv]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st, sys
from collections import defaultdict, Counter
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_oos1h.csv")

ev = defaultdict(lambda: {"b": [], "eq": ([], []), "pre": "", "gap": 0.0})
hours = Counter()
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"])
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if c <= 0:
        continue
    hours[ts.strftime("%H:%M")] += 1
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
for e in ev.values():
    z = sorted(zip(*e["eq"])) if e["eq"][0] else []
    e["eq"] = ([a for a, _ in z], [b for _, b in z])

print(f"  source {SRC.name}   {len(ev)} cases")
print(f"\n  ET bar-start times present (alignment check, must contain 15:xx "
      f"and 09:xx):")
for t, n in sorted(hours.items()):
    print(f"     {t}  {n:>7}")

res = []
for key, e in ev.items():
    t, cl = e["eq"]
    if not t:
        continue
    pre = date.fromisoformat(e["pre"])
    days = sorted({d for _, d, _, _, _, _, _ in e["b"] if d <= pre})
    if len(days) < 2:
        continue
    t1, t2 = days[-1], days[-2]
    net = tot = 0.0
    nbars = 0
    for ts, d, side, k, av, bv, c in e["b"]:
        if not ((d == t2 and ts.hour >= 15) or (d == t1 and ts.hour < 10)):
            continue
        i = bisect.bisect_right(t, ts) - 1
        if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
            continue
        sp = cl[i]
        if not ((k < sp) if side == "P" else (k > sp)):
            continue
        aq, bq = av * c * 100, bv * c * 100
        net += (aq - bq) * (1 if side == "P" else -1)
        tot += aq + bq
        nbars += 1
    if tot <= 0 or net == 0:
        continue
    tl = net / tot
    gap = e["gap"]
    res.append(dict(sym=key[0], anc=key[1], gap=gap, tilt=tl, nbars=nbars,
                    call="DOWN" if tl > 0 else "UP",
                    ok=(tl > 0 and gap < 0) or (tl < 0 and gap > 0)))

n = len(res); c = sum(1 for r in res if r["ok"])
print(f"\n  {n} of {len(ev)} cases produced a signal in the window")
if n == 0:
    sys.exit(0)
p = sum(math.comb(n, i) for i in range(c, n + 1)) / 2 ** n
dn = [r for r in res if r["gap"] < 0]; up = [r for r in res if r["gap"] > 0]
print(f"\n  ===== FROZEN SPEC, OUT OF SAMPLE =====")
print(f"    hit {c}/{n} = {100*c/n:.0f}%      binom p {p:.4f}")
print(f"    on DOWN cases {sum(1 for r in dn if r['ok'])}/{len(dn)}"
      f"      on UP cases {sum(1 for r in up if r['ok'])}/{len(up)}")
print(f"    training sample was 73% of 44, controls 49%")
verdict = ("PASS" if (c / n >= 0.65 and n >= 25)
           else "FAIL" if c / n < 0.55 else "AMBIGUOUS - keep collecting")
print(f"\n    VERDICT: {verdict}")
print(f"\n  by |tilt| strength (NOT part of the spec, reported only)")
for fl in (0.0, 0.10, 0.25, 0.50):
    s = [r for r in res if abs(r["tilt"]) >= fl]
    if len(s) < 8:
        continue
    cc = sum(1 for r in s if r["ok"])
    pp = sum(math.comb(len(s), i) for i in range(cc, len(s) + 1)) / 2 ** len(s)
    print(f"    |tilt| >= {fl:.2f}   {cc}/{len(s)} = {100*cc/len(s):.0f}%"
          f"   p {pp:.4f}")
print(f"\n  CASE DETAIL")
print(f"    {'sym':<7}{'anchor':<12}{'move%':>8}{'tilt':>8}{'call':>7}"
      f"{'bars':>6}  ok")
for r in sorted(res, key=lambda z: z["gap"]):
    print(f"    {r['sym']:<7}{r['anc']:<12}{r['gap']:>+8.2f}{r['tilt']:>+8.3f}"
          f"{r['call']:>7}{r['nbars']:>6}  {'YES' if r['ok'] else 'no'}")
