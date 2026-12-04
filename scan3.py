"""SPOOR v2 daily scan, rebuilt to match what the miner found. Flags, never filters.

WHY v1 IS BEING REPLACED. A sweep of 186 mechanically generated features,
ranked on 2023-2025 and scored on 2026, put v1's two criteria near the bottom:

    spike3        rank 158 of 186   train AUC 0.478 (BELOW CHANCE)   test LR 0.66
    vol_over_oi   rank 126 of 186   train AUC 0.458                  test LR 0.84

spike3 only looked useful with earnings included (LR 2.07, stable). Strip
earnings out - which is what we would trade - and it fires on non-events
slightly more often than on deals. It is an earnings-calendar detector.

The gate was separately measured as discrimination-NEUTRAL: controlling for the
fake pool's liquidity bias, 8 active sessions and 100 contracts passes deals and
non-deals at the same rate (LR 0.95-1.00) while costing 27% of the deals. A
neutral filter is economically negative when a caught deal earns 3.5x its stake
and an avoided loser saves 0.12x.

WHAT REPLACED THEM. One feature survived the liquidity control:

    mb34 = share of trailing-20 call volume at moneyness >= 1.12

    all windows          LR@5% 3.17   CI 1.05-5.24   POS 0.358  FAKE 0.270
    liquidity-controlled LR@5% 3.04   CI 0.61-5.03   POS 0.399  FAKE 0.322

1.12 is not chosen - it is the 60th percentile of the observed moneyness
distribution, the edge the data drew. The CI straddles 1.0 under the control, so
this is the best point estimate available and NOT an established effect.

THREE OTHER CHANGES, each from a measured error in v1:

  NO UPPER MONEYNESS BOUND. v1 capped the band at 1.30. The informative region
  starts at 1.12 and is unbounded above - positives put 20% of volume beyond
  1.27 against 9% for non-events. v1 looked just inside the edge of the only
  region that separates.

  PRICE CAP RELATIVE TO SPOT. v1 used an absolute $2.00. On a $15 stock that is
  near the money; on a $150 stock it is far out of it. The cap correlated 0.85
  with share price, manufactured about a third of the cross-event payoff
  variation, and cost half the payoff: switching to 1.5% of spot took the
  measured payoff from 4.15x to 7.12x.

  RANK, DO NOT THRESHOLD. A fixed cut on a ratio put every zero-baseline thin
  chain at the top. Ranking the universe and taking the top slice is what was
  validated, and it keeps the daily candidate count stable.

The exclusion flags are unchanged and still flags, not filters, so each one's
catch-cost stays measurable.

Usage:  python3.12 study/spoor/scan3.py [--csv-only]
"""
import csv
import json
import pathlib
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_MNY = 1.12          # the data's own 60th-percentile moneyness edge
PX_FRAC = 0.015         # tradeable contracts: price <= 1.5% of spot
DTE_MIN = 21            # match the hold; scoring 5-day options was incoherent
MIN_SESS, MIN_VOL = 5, 1000
# THE VOLUME FLOOR IS NOT A DISCRIMINATION FILTER - it is what makes a SHARE
# statistic estimable. Ranking by a share puts every saturated thin window at
# the top by construction: the first live run returned 30 names all at
# mb34=1.00, nearly all single-digit stocks whose only traded contracts were
# far out of the money. Measured on 1,116 research windows:
#
#   floor   windows  pos    POS    FAKE   LR@5%      95% CI
#      25      1116  132  0.375   0.209    2.53   1.46-4.26
#     300      1018  116  0.400   0.217    3.38   1.80-5.11
#    1000       923  104  0.439   0.219    4.42   2.37-6.38
#    3000       736   73  0.497   0.240    4.54   2.35-6.85
#
# Saturation (mb34 == 1.00) runs 9-11% below 100 contracts and 0% above 1,000.
# At the floor, positives put 43.9% of volume beyond 1.12 moneyness against
# 21.9% for non-events, and the interval excludes 1.0 - the only result in this
# project that does.
TOP_FRAC, PRIORITY_FRAC = 0.14, 0.05   # the two validated operating points
LOG = H / "scan_log_v2.csv"
SNAP = H / "snapshots"
MERGER = {"425", "PREM14A", "DEFM14A", "SC 14D9", "SC 13E3", "PREM14C",
          "DEFM14C", "SC TO-T"}
iso = lambda s: date(*map(int, s.split("-")))


def main():
    rows = list(csv.DictReader((H / "live_panel.csv").open()))
    sessions = sorted({r["date"] for r in rows})
    today = max(sessions)
    win = set(sessions[-20:])
    fil = json.loads((D / "filings.json").read_text())

    vol = defaultdict(float)        # all call volume in the window
    far = defaultdict(float)        # volume at moneyness >= SIG_MNY
    act = defaultdict(set)
    spot, buyable = {}, defaultdict(list)
    for r in rows:
        if r["date"] not in win:
            continue
        try:
            m = float(r["moneyness"]); px = float(r["close"] or 0)
            v = float(r["volume"] or 0); dte = int(r["dte"])
            sp = float(r["spot"])
        except (TypeError, ValueError):
            continue
        if v <= 0 or dte < 7 or sp <= 0:
            continue
        s = r["sym"]
        spot[s] = sp
        vol[s] += v
        act[s].add(r["date"])
        if m >= SIG_MNY:
            far[s] += v
        # what we would actually buy, recorded for the morning list
        if (r["date"] == today and dte >= DTE_MIN and m >= SIG_MNY
                and 0 < px <= PX_FRAC * sp):
            buyable[s].append((px, m, dte, float(r["strike"]), r["expiry"]))

    def flags(sym):
        f = fil.get(sym)
        out = {"x_deal_public": "", "x_earnings": "", "x_expiry_week": ""}
        if isinstance(f, list):
            cut = (iso(today) - timedelta(days=120)).isoformat()
            for form, it, d in f:
                if d < cut:
                    continue
                if form in MERGER or (form.startswith("8-K") and "1.01" in (it or "")):
                    out["x_deal_public"] = d
                if form.startswith("8-K") and "2.02" in (it or "") \
                   and abs((iso(d) - iso(today)).days) <= 5:
                    out["x_earnings"] = d
        d0 = iso(today).replace(day=1)
        while d0.weekday() != 4:
            d0 += timedelta(days=1)
        third = d0 + timedelta(days=14)
        if abs((iso(today) - third).days) <= 3:
            out["x_expiry_week"] = third.isoformat()
        return out

    out = []
    for s, tv in vol.items():
        gate = ("ok" if len(act[s]) >= MIN_SESS and tv >= MIN_VOL
                else f"thin({len(act[s])})" if len(act[s]) < MIN_SESS
                else f"quiet({tv:.0f})")
        rec = dict(date=today, sym=s, spot=round(spot.get(s, 0), 2), gate=gate,
                   sessions=len(act[s]), vol20=round(tv),
                   far_vol=round(far[s]), mb34=round(far[s] / tv, 4),
                   n_buyable=len(buyable[s]),
                   cheapest=(round(min(b[0] for b in buyable[s]), 2)
                             if buyable[s] else ""))
        rec.update(flags(s))
        rec["n_flags"] = sum(1 for k, v in rec.items()
                             if k.startswith("x_") and v)
        out.append(rec)

    elig = [o for o in out if o["gate"] == "ok"]
    elig.sort(key=lambda o: -o["mb34"])
    n_top = max(int(TOP_FRAC * len(elig)), 1)
    n_pri = max(int(PRIORITY_FRAC * len(elig)), 1)
    for i, o in enumerate(out):
        o["rank"] = ""
        o["fires"] = False
        o["priority"] = False
    rankmap = {o["sym"]: i + 1 for i, o in enumerate(elig)}
    for o in out:
        o["rank"] = rankmap.get(o["sym"], "")
        o["fires"] = bool(o["rank"]) and o["rank"] <= n_top
        o["priority"] = bool(o["rank"]) and o["rank"] <= n_pri

    new = not LOG.exists()
    with LOG.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        if new:
            w.writeheader()
        w.writerows(out)
    if "--csv-only" in sys.argv:
        print(f"{len(out)} rows appended to {LOG.name}")
        return
    fired = [o for o in out if o["fires"]]
    clean = [o for o in fired if o["n_flags"] == 0]
    print(f"SPOOR v2  {today}   window {min(win)}..{max(win)}\n")
    print(f"{len(out)} scored | {len(elig)} eligible | top {TOP_FRAC:.0%} "
          f"= {len(fired)} fired | {len(clean)} after flags\n")
    print(f"  {'rk':>3}{'sym':<7}{'spot':>8}{'mb34':>7}{'vol20':>8}"
          f"{'buyable':>8}{'cheapest':>9}  flags")
    print("  " + "-" * 62)
    for o in sorted(fired, key=lambda x: x["rank"])[:30]:
        fl = " ".join(k[2:] for k in ("x_deal_public", "x_earnings",
                                      "x_expiry_week") if o[k])
        star = "*" if o["priority"] else " "
        print(f"  {o['rank']:>3}{star}{o['sym']:<6}{o['spot']:>8.2f}"
              f"{o['mb34']:>7.2f}{o['vol20']:>8}{o['n_buyable']:>8}"
              f"{str(o['cheapest']):>9}  {fl}")
    print(f"\n  * = top {PRIORITY_FRAC:.0%} (the tighter validated operating point)")
    print(f"  TO RESEARCH ({len(clean)}): "
          + (" ".join(o["sym"] for o in clean) or "none"))
    print(f"\n  mb34 = share of trailing-20 call volume at moneyness >= {SIG_MNY}")
    print(f"  buyable = contracts today at <= {PX_FRAC:.1%} of spot, "
          f"DTE >= {DTE_MIN}, moneyness >= {SIG_MNY}")
    print(f"  log appended to {LOG.name}")


if __name__ == "__main__":
    main()
