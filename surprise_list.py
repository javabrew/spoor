"""The SURPRISE-only candidate list, ranked by committed premium.

Scope set 2026-10-28: *"So for now we only work on surprise EVENTS, no
earnings, etc"*, then *"what are the names, let's look at them"*.

Takes the 220 names firing scan2's current rule and removes earnings names in
BOTH directions:

  FORWARD   next earnings ESTIMATED inside EARN_WIN sessions. The date is
            derived - last 8-K item 2.02 plus that name's median filing cadence
            (91 days at the universe median, p25-p75 77-94, so about +/- 2
            weeks on any single name). Not an authoritative calendar.
  BACKWARD  an 8-K item 2.02 ACTUALLY FILED inside the 20-session scan window.
            This uses real filing dates, not an estimate.

THE BACKWARD LEG WAS MISSING UNTIL 2026-10-28 AND IT MATTERED. KNX passed the
forward filter (next earnings ~Jan 20, correct - it had just reported) and
ranked near the top of the list. Its footprint was 40,691 contracts in one hour
at one price on 2026-10-08 and 17,085 more on 2026-10-15, about $8.6M of
premium, 57,776 of it sticking as new open interest. KNX then filed its 8-K
2.02 on 2026-10-21 - INSIDE the signal window. So the signal was a
scheduled-event footprint that had already resolved, not a surprise precursor,
and the calls had collapsed from $1.60 to $0.35.

A forward filter cannot catch that: the scope question is whether the WINDOW
THE SIGNAL WAS MEASURED OVER contains a scheduled event, not whether one lies
ahead of the scan date.

Ranked by CUM_USD, the only phase-2 feature that discriminates on surprise
events: AUC 0.580 [0.515, 0.643] at lead 10, with the event share running 0.80x
base below $50,000 and 1.18x above $200,000. N_DAYS (contract-days carrying OTM
premium) is shown beside it - 33 vs 20 for events against controls, AUC 0.570.

Expiry and underlying price are shown for every row: a strike alone does not
describe a trade.

Usage:  python3.12 study/spoor/surprise_list.py [earn_win] [min_cum_usd]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import json
import pathlib
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

H = pathlib.Path(SPOOR_HOME)
D = H / "data"
SIG_MNY = 1.12
EARN_WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 15
MIN_CUM = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
WINDOW_N = 20          # the scan's own baseline length, for the BACKWARD leg
SCAN_DATE = sys.argv[3] if len(sys.argv) > 3 else "2026-10-28"


def parse_con(c):
    """.KNSA261120C90 -> ('2026-11-20', 90.0)"""
    m = re.match(r"^\.([A-Z]+)(\d{6})([CP])([\d.]+)$", c or "")
    if not m:
        return "", 0.0
    y, mo, d = m.group(2)[:2], m.group(2)[2:4], m.group(2)[4:6]
    return f"20{y}-{mo}-{d}", float(m.group(4))


def main():
    fil = json.loads((D / "filings.json").read_text())
    earn = defaultdict(set)
    for sym, rows in fil.items():
        for r in rows:
            if len(r) >= 3 and r[2] and str(r[0]).startswith("8-K") \
               and "2.02" in str(r[1] or ""):
                earn[sym].add(r[2])

    rows = [r for r in csv.DictReader((H / "scan_log.csv").open())
            if r["date"] == SCAN_DATE]
    today = date.fromisoformat(SCAN_DATE)
    # the exact 20-session window the scan looked at, from the tape itself
    sess = sorted({r["date"] for r in csv.DictReader((H / "live_panel.csv").open())})
    sess = [d for d in sess if d <= today.isoformat()]
    win_start = sess[-WINDOW_N] if len(sess) >= WINDOW_N else sess[0]

    def earned_in_window(sym):
        """an ACTUAL 2.02 filing inside the signal window"""
        return sorted(d for d in earn.get(sym, ()) if win_start <= d <= today.isoformat())

    def next_earn(sym):
        ds = sorted(date.fromisoformat(x) for x in earn.get(sym, ()))
        if len(ds) < 2:
            return None
        gaps = [(ds[i + 1] - ds[i]).days for i in range(len(ds) - 1)]
        cad = int(np.median([g for g in gaps if 40 <= g <= 140] or [91]))
        nxt = ds[-1] + timedelta(days=cad)
        while nxt < today:
            nxt += timedelta(days=cad)
        return nxt

    # CUM_USD and N_DAYS from the live tape, OTM only
    cum, nday, pk = defaultdict(float), defaultdict(int), defaultdict(float)
    for r in csv.DictReader((H / "live_panel.csv").open()):
        try:
            v = float(r["volume"] or 0); c = float(r["close"])
            m = float(r["moneyness"])
        except (TypeError, ValueError):
            continue
        if v <= 0 or c <= 0 or m < SIG_MNY:
            continue
        u = v * c * 100
        cum[r["sym"]] += u
        nday[r["sym"]] += 1
        pk[r["sym"]] = max(pk[r["sym"]], u)

    def f(r, k):
        try:
            return float(r[k] or 0)
        except ValueError:
            return 0.0

    out = []
    for r in rows:
        if r["fires"] != "True":
            continue
        ne = next_earn(r["sym"])
        days = (ne - today).days if ne else 999
        if 0 <= days <= EARN_WIN:
            continue
        if earned_in_window(r["sym"]):          # BACKWARD leg
            continue
        if cum[r["sym"]] < MIN_CUM:
            continue
        exp, strike = parse_con(r["acc_contract"])
        out.append(dict(
            sym=r["sym"], spot=f(r, "spot"), earn=(ne.isoformat() if ne else "?"),
            exp=exp, strike=strike, acc=f(r, "acc"),
            blat=f(r, "blatant"), otm=f(r, "otm_share"),
            cum=cum[r["sym"]], nd=nday[r["sym"]],
            trade=f(r, "tradeable_usd"),
            deal=("deal" if r["x_deal_public"] not in ("", "False", "0") else ""),
            gapd=("gap" if r["x_recent_gap"] not in ("", "False", "0") else "")))
    out.sort(key=lambda z: -z["cum"])
    print(f"\n  SURPRISE-ONLY LIST, scan {SCAN_DATE}")
    fired = sum(1 for r in rows if r["fires"] == "True")
    fwd = sum(1 for r in rows if r["fires"] == "True"
              and (lambda n: n and 0 <= (n - today).days <= EARN_WIN)(next_earn(r["sym"])))
    bwd = sum(1 for r in rows if r["fires"] == "True" and earned_in_window(r["sym"]))
    print(f"  {len(rows)} scanned, {fired} fired")
    print(f"    -{fwd:>4}  earnings ESTIMATED within {EARN_WIN} days ahead")
    print(f"    -{bwd:>4}  earnings ACTUALLY FILED inside the window "
          f"({win_start} .. {today})   [overlaps the above]")
    print(f"    ={len(out):>4}  left")
    print(f"  ranked by CUM_USD = total OTM premium traded over the 20-session "
          f"window (mny >= {SIG_MNY})")
    print(f"  the >= $200k band ran 1.18x base rate on surprise events; "
          f"< $50k ran 0.80x\n")
    hdr = (f"  {'sym':<7}{'spot':>8}{'nxt earn':>12}{'sig expiry':>12}"
           f"{'strike':>8}{'ACC':>8}{'blatant $':>12}{'otm':>6}"
           f"{'CUM_USD':>13}{'days':>6}{'tradeable$':>12}  flags")
    print(hdr)
    print("  " + "-" * (len(hdr) + 4))
    for i, o in enumerate(out):
        if i and out[i-1]["cum"] >= 200_000 > o["cum"]:
            print("  " + "." * 110 + "   below $200k")
        if i and out[i-1]["cum"] >= 50_000 > o["cum"]:
            print("  " + "." * 110 + "   below $50k - under base rate")
        print(f"  {o['sym']:<7}{o['spot']:>8.2f}{o['earn']:>12}{o['exp']:>12}"
              f"{o['strike']:>8.1f}{o['acc']:>8.0f}{o['blat']:>12,.0f}"
              f"{o['otm']:>6.2f}{o['cum']:>13,.0f}{o['nd']:>6}"
              f"{o['trade']:>12,.0f}  {o['deal']} {o['gapd']}")
    print()


if __name__ == "__main__":
    main()
