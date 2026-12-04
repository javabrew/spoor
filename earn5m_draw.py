"""Draw EVERY earnings case with retention-safe 5-minute data.

The user, 2026-11-05: "OK, earnings then, no prob. Whatever gives."

Right call, and earnings has the advantage the ambush cell cannot match: the
events are FREQUENT and SCHEDULED. Ambush gives 0.9 events per 100 cases
scanned, so within-segment power is a months-long accumulation. Earnings gives
every name four times a year on a KNOWN date - and a system can position
against a calendar instead of scanning for surprises.

The current earnings cell is only 40 down / 47 up because parts.py inherited a
|gap| >= 10% filter from the ambush work. DIRECTION does not need that filter:
the label is the SIGN of the move, not its size. Dropping it gives 291 events,
137 down / 154 up, in the retention period.

~204 of these have never been collected, so they are a real holdout for the
+22.5 pt earnings result (trace-5min-pooled-only), not a re-fit of it.

Anchor = PRICE-derived, per spoor-vocabulary: an after-16:00 release gaps the
NEXT session and that session is the anchor.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, statistics as st, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

H = pathlib.Path(SPOOR_HOME)
OUT = H / (sys.argv[1] if len(sys.argv) > 1 else "earn5m_draw.json")
PX_MIN, RETAIN, LOOKBACK = 30.0, 90, 24
ET = ZoneInfo("America/New_York")

cal = json.loads((H / "data" / "earn_cal.json").read_text())
px = json.loads((H / "broad_daily.json").read_text())
conv = json.loads((H / "data" / "strike_conv.json").read_text())
sess = sorted({d for v in px.values() for d in v})
idx = {d: i for i, d in enumerate(sess)}


def grid(s):
    c = conv.get(s)
    if c is None:
        return False
    v = c.get("step") if isinstance(c, dict) else c
    try:
        return float(v) > 0
    except (TypeError, ValueError):
        return False


cut = (date.today() - timedelta(days=RETAIN - LOOKBACK)).isoformat()
rows = []
for sym, v in cal.items():
    if not isinstance(v, dict) or not v.get("ev") or sym not in px or not grid(sym):
        continue
    p = px[sym]
    for fdate, acc in v["ev"]:
        if not acc:
            continue
        try:
            a = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
        except ValueError:
            continue
        ad = a.date().isoformat()
        c = [d for d in sess if (d > ad if (a.hour, a.minute) >= (16, 0) else d >= ad)]
        if not c:
            continue
        anchor = c[0]
        if anchor < cut or anchor not in idx or idx[anchor] < 20:
            continue
        pe = sess[idx[anchor] - 1]
        if pe not in p or anchor not in p or not p[pe] or p[pe] < PX_MIN:
            continue
        g = (p[anchor] / p[pe] - 1) * 100
        rows.append(dict(grp=("EARN5_DOWN" if g < 0 else "EARN5_UP"),
                         sym=sym, anchor=anchor, gap=round(g, 2),
                         px=round(p[pe], 2), cal=1, match="earn"))

best = {}
for r in rows:                                   # one case per company
    if r["sym"] not in best or abs(r["gap"]) > abs(best[r["sym"]]["gap"]):
        best[r["sym"]] = r
sel = sorted(best.values(), key=lambda r: -r["px"])
OUT.write_text(json.dumps(sel, indent=0))
dn = sum(1 for r in sel if r["grp"] == "EARN5_DOWN")
print("  retention-safe anchors from %s" % cut)
print("  %d earnings cases, one per company: %d DOWN / %d UP" % (len(sel), dn, len(sel) - dn))
print("  median price $%.0f   median |gap| %.1f%%"
      % (st.median([r["px"] for r in sel]), st.median([abs(r["gap"]) for r in sel])))
for lo in (0, 3, 5, 10):
    s = [r for r in sel if abs(r["gap"]) >= lo]
    print("    |gap| >= %2d%%:  %3d cases  (%d down / %d up)"
          % (lo, len(s), sum(1 for r in s if r["gap"] < 0), sum(1 for r in s if r["gap"] >= 0)))
print("  wrote %s" % OUT.name)
