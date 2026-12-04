"""What a directional long option into earnings actually pays. Real prints.

The user: "If I have a signal on say 20 names, and I buy 8 calls: 5-6 right +
2-3 wrong; and also 8 puts, and skip the other 4. Not possible?"

The hit rate is not the question - 62-75% sits inside what the fires showed
(5/6, 5/7). The question is the PAYOFF RATIO, because that sets the breakeven
hit rate, and nothing in this project has measured it.

METHOD. For each case, at the last pre-release 5-minute bar:
  - take the nearest expiry AFTER the reaction session
  - buy the OTM call nearest +TGT% from spot, and separately the OTM put
    nearest -TGT%
  - price = that contract's last pre-release close
  - exit  = that contract's LAST TRADED close on the reaction session
EXITS USE ACTUAL PRINTS, NEVER INTRINSIC. Marking a post-event option at
intrinsic has been wrong three times in this project: the holder closes into the
post-announcement market, which carries residual premium.

Breakeven hit rate = loss / (win + loss) on the directional leg.

Usage:  python3.12 study/spoor/earn_pnl.py [panel.csv] [target_otm_pct]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st, sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))
SRC = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_earn5.csv")
TGT = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0

ev = defaultdict(lambda: {"o": defaultdict(dict), "eq": {}, "pre": "",
                          "gap": 0.0, "anc": ""})
for r in csv.DictReader(open(SRC)):
    e = ev[(r["sym"], r["anchor"])]
    e["pre"] = r["pre_end"]; e["gap"] = float(r["gap"]); e["anc"] = r["anchor"]
    try:
        ts = datetime.fromisoformat(r["ts"]).astimezone(ET)
        c = float(r["close"] or 0)
    except (TypeError, ValueError):
        continue
    if c <= 0:
        continue
    if r["side"] == "EQ":
        e["eq"][ts] = c
        continue
    if r["side"] not in ("P", "C"):
        continue
    # last close per (contract, session) - the day's final print
    key = (r["side"], r["expiry"], float(r["strike"]))
    d = r["date"]
    prev = e["o"][key].get(d)
    if prev is None or ts > prev[0]:
        e["o"][key][d] = (ts, c)

rows = []
for (sym, anc), e in ev.items():
    pre, a = e["pre"], e["anc"]
    pb = [t for t in e["eq"] if t.date() <= date.fromisoformat(pre)]
    if not pb:
        continue
    spot = e["eq"][max(pb)]
    # nearest expiry strictly after the reaction session
    exps = sorted({k[1] for k in e["o"]})
    def edate(x):
        return date(2000 + int(x[:2]), int(x[2:4]), int(x[4:6]))
    fwd = [x for x in exps if edate(x) > date.fromisoformat(a)]
    if not fwd:
        continue
    exp = fwd[0]
    out = {}
    for side, sgn in (("C", 1), ("P", -1)):
        tgt = spot * (1 + sgn * TGT / 100)
        cands = [k for k in e["o"] if k[0] == side and k[1] == exp
                 and (k[2] > spot if side == "C" else k[2] < spot)
                 and pre in e["o"][k] and a in e["o"][k]]
        if not cands:
            continue
        k = min(cands, key=lambda z: abs(z[2] - tgt))
        entry = e["o"][k][pre][1]; exit_ = e["o"][k][a][1]
        if entry <= 0.05:
            continue
        out[side] = (k[2], entry, exit_, exit_ / entry - 1)
    if "C" in out and "P" in out:
        rows.append(dict(sym=sym, anc=anc, gap=e["gap"], spot=spot, exp=exp,
                         **{f"{s}_{f}": out[s][i]
                            for s in "CP"
                            for i, f in enumerate(("k", "in", "out", "ret"))}))

print(f"  source {SRC.name}   target {TGT:.0f}% OTM   "
      f"{len(rows)} of {len(ev)} cases priced both wings\n")
if not rows:
    sys.exit(0)

# the DIRECTIONALLY CORRECT leg vs the wrong one
win = [r["C_ret"] if r["gap"] > 0 else r["P_ret"] for r in rows]
los = [r["P_ret"] if r["gap"] > 0 else r["C_ret"] for r in rows]
print(f"  the CORRECT directional leg: median {100*st.median(win):+7.1f}%   "
      f"mean {100*st.mean(win):+7.1f}%")
print(f"  the WRONG   directional leg: median {100*st.median(los):+7.1f}%   "
      f"mean {100*st.mean(los):+7.1f}%")
w, l = st.mean(win), st.mean(los)
if w > 0 > l:
    be = -l / (w - l)
    print(f"\n  BREAKEVEN HIT RATE on means = {100*be:.1f}%")
    print(f"  at 50% (a coin): {100*0.5*(w+l):+.1f}% per trade")
    for h in (0.55, 0.60, 0.65, 0.70, 0.75):
        print(f"  at {100*h:.0f}%:            {100*(h*w+(1-h)*l):+.1f}% per trade")
wm, lm = st.median(win), st.median(los)
if wm > 0 > lm:
    print(f"\n  on MEDIANS breakeven = {100*(-lm/(wm-lm)):.1f}%  "
          f"(medians are the honest guide - the mean is dragged by one tail)")
print(f"\n  both-legs-bought straddle, for reference: median "
      f"{100*st.median([(r['C_ret']+r['P_ret'])/2 for r in rows]):+.1f}%")
print(f"\n  CASE DETAIL   spot at the last pre-release bar, expiry after the event")
print(f"    {'sym':<7}{'exp':<8}{'spot':>9}{'move%':>8}"
      f"{'call K':>9}{'in':>7}{'out':>8}{'ret%':>8}"
      f"{'put K':>9}{'in':>7}{'out':>8}{'ret%':>8}")
for r in sorted(rows, key=lambda z: z["gap"]):
    print(f"    {r['sym']:<7}{r['exp']:<8}{r['spot']:>9.2f}{r['gap']:>+8.2f}"
          f"{r['C_k']:>9.1f}{r['C_in']:>7.2f}{r['C_out']:>8.2f}"
          f"{100*r['C_ret']:>+8.0f}"
          f"{r['P_k']:>9.1f}{r['P_in']:>7.2f}{r['P_out']:>8.2f}"
          f"{100*r['P_ret']:>+8.0f}")
