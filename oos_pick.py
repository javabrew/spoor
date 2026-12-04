"""OUT-OF-SAMPLE draw: earlier quarters, different companies.

The user: "Test same on a different uncorrelated 50."

A fresh 50 does not exist in the training window - the pool held 67 movers and
50 were drawn. So this goes BACKWARDS instead, which is possible because the
frozen signal window (T-2 15:00-16:00 plus T-1 09:30-10:00) is exactly TWO
HOURLY CANDLES, and hourly option candles retain ~9 months against 5-minute's
~3. Probed 2026-10-31: .AAPL260417C220 and .AAPL260821C230 both return bars
back to 2026-01-20.

UNCORRELATED on two axes, both enforced here:
  TIME     anchors 2026-02-01 .. 2026-08-10, ending before the training
           window opens on 2026-08-15. Different quarters, different regime.
  COMPANY  every CIK appearing in earn_sample.csv or earn_ctrl.csv is excluded,
           so no company contributes to both samples even in another quarter.

Everything else is identical to the training draw: >=10% move, >=$15, one case
per CIK, anchor from the SEC acceptance instant, pre_end the session before.

Writes oos_sample.csv.
Usage:  python3.12 study/spoor/oos_pick.py [per_side] [seed]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, sys
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
PER = int(sys.argv[1]) if len(sys.argv) > 1 else 25
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 77
LO, HI = "2026-02-01", "2026-08-10"
MOVE, PX_OPT, PX_MIN = 10.0, 15.0, 5.0


def main():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    px = json.loads((H / "broad_daily.json").read_text())
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}
    used = set()
    for f in ("earn_sample.csv", "earn_ctrl.csv"):
        p = H / f
        if p.exists():
            with p.open() as fh:
                used |= {r["cik"] for r in csv.DictReader(fh)}
    rows = []
    for sym, v in cal.items():
        if not isinstance(v, dict) or not v.get("ev") or sym not in px:
            continue
        if str(v["cik"]) in used:
            continue
        p = px[sym]
        for fdate, acc in v["ev"]:
            if not (LO <= fdate <= HI) or not acc:
                continue
            a = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            ad = a.date().isoformat()
            when = ("AC" if (a.hour, a.minute) >= (16, 0)
                    else "BO" if (a.hour, a.minute) < (9, 30) else "ID")
            cand = [d for d in sess if (d > ad if when == "AC" else d >= ad)]
            if not cand:
                continue
            anchor = cand[0]
            i = idx[anchor]
            if i < 3 or anchor > HI or anchor not in p:
                continue
            pre_end = sess[i - 1]
            if pre_end not in p or p[pre_end] < PX_MIN:
                continue
            mv = p[anchor] / p[pre_end] - 1.0
            rows.append(dict(sym=sym, cik=v["cik"], report=fdate,
                             accept_et=a.strftime("%Y-%m-%d %H:%M"), when=when,
                             anchor=anchor, pre_end=pre_end,
                             span_from=sess[i - 2],
                             prev_close=round(p[pre_end], 2),
                             anchor_close=round(p[anchor], 2),
                             move_pct=round(mv * 100, 2)))
    byc = defaultdict(list)
    for r in rows:
        byc[r["cik"]].append(r)
    movers = []
    for c in sorted(byc):
        q = [r for r in byc[c]
             if abs(r["move_pct"]) >= MOVE and r["prev_close"] >= PX_OPT]
        if q:
            movers.append(max(q, key=lambda r: abs(r["move_pct"])))
    dn = [r for r in movers if r["move_pct"] <= -MOVE]
    up = [r for r in movers if r["move_pct"] >= MOVE]
    print(f"  window {LO}..{HI}   {len(byc)} companies not in the training "
          f"samples ({len(used)} CIKs excluded)")
    print(f"  moved >={MOVE:.0f}% and >=${PX_OPT:.0f}: {len(movers)} "
          f"- {len(dn)} down, {len(up)} up")
    if not movers:
        return
    rnd = random.Random(SEED)
    samp = (rnd.sample(dn, min(PER, len(dn))) + rnd.sample(up, min(PER, len(up))))
    for r in samp:
        r["grp"] = "DOWN" if r["move_pct"] < 0 else "UP"
    samp.sort(key=lambda r: (r["grp"], r["anchor"], r["sym"]))
    out = H / "oos_sample.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(samp[0].keys()))
        w.writeheader(); w.writerows(samp)
    print(f"\n  drew {len(samp)} (seed {SEED}): "
          f"{sum(1 for r in samp if r['grp']=='DOWN')} down, "
          f"{sum(1 for r in samp if r['grp']=='UP')} up, "
          f"{len({r['anchor'] for r in samp})} sessions, "
          f"{len({r['sym'] for r in samp})} names")
    print(f"  months covered: "
          f"{sorted({r['anchor'][:7] for r in samp})}")
    print(f"  wrote {out.name}")


if __name__ == "__main__":
    main()
