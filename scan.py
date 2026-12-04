"""SPOOR v1 scan. Reads live_panel.csv, scores every name, logs everything.

The log is the point, not the shortlist. When a deal is announced in a name we
were watching, you need that name's score on each of the prior ten days to tell
whether Spoor caught it, nearly caught it, or was nowhere near. Without the
rejected rows that post-mortem is guesswork.

GATE (universe)
  spot $5-$150                       sub-$150 paid 2.25x median per name
                                     against 1.32x above, with a 43% loss rate
  >= 8 active sessions in trailing 20, >= 100 contracts
                                     below that there is nothing to buy

SIGNAL, cheap near-money calls (0-30% out, <= $2.00)
  spike3  = mean(volume, last 3 sessions) / mean(volume, prior 17)   >= 3
  vol/OI  = volume(last 3 sessions) / peak open interest             >= 0.5
  Both are multiples of the name's own baseline, so they do not depend on
  assuming a dollar size for the trade - which is unknowable.

REPORTED, not scored
  footprint = contracts $200k buys at the nearest strike above spot, over that
              strike's open interest. At any size from $50k to $500k the
              purchase exceeds the whole near-money book in 65-90% of names, so
              it does not discriminate - it is a sanity note.

NOT YET WIRED: the earnings exclusion. data/filings.json covers 344 names and
the universe is 861, so most names have no earnings date on file. Until that is
filled, treat any fire near a known report date with suspicion - 19 of 108 real
announcements landed within 2 days of earnings, and excluding them costs ~20% of
deals.

Usage:  python3.12 study/spoor/scan.py [--all]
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
SPIKE_MIN, VOI_MIN = 3.0, 0.5
SIG_N, BASE_N = 3, 17
MIN_SESS, MIN_VOL = 8, 100
BUDGET = 200_000
LOG = H / "scan_log.csv"


def main():
    rows = list(csv.DictReader((H / "live_panel.csv").open()))
    sessions = sorted({r["date"] for r in rows})
    sig_days = set(sessions[-SIG_N:])
    base_days = set(sessions[-(SIG_N + BASE_N):-SIG_N])
    print(f"SPOOR v1 scan   signal {min(sig_days)}..{max(sig_days)}   "
          f"baseline {min(base_days)}..{max(base_days)}\n")

    vol = defaultdict(lambda: defaultdict(float))
    oi = defaultdict(float)
    strikes = defaultdict(dict)          # sym -> strike -> (px, oi)
    spot = {}
    for r in rows:
        try:
            m = float(r["moneyness"]); px = float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        spot[r["sym"]] = float(r["spot"])
        if not (1.00 <= m < 1.30) or px <= 0 or px > 2.00:
            continue
        vol[r["sym"]][r["date"]] += float(r["volume"] or 0)
        o = float(r["open_interest"] or 0)
        oi[r["sym"]] = max(oi[r["sym"]], o)
        if r["date"] in sig_days:
            k = float(r["strike"])
            cur = strikes[r["sym"]].get(k)
            if cur is None or o > cur[1]:
                strikes[r["sym"]][k] = (px, o)

    out = []
    for sym, byday in vol.items():
        act = [d for d, v in byday.items() if v > 0]
        tot = sum(byday.values())
        gate = "ok"
        if len(act) < MIN_SESS:
            gate = f"thin ({len(act)} sessions)"
        elif tot < MIN_VOL:
            gate = f"quiet ({tot:.0f} contracts)"
        bd = [byday.get(d, 0.0) for d in base_days]
        sd = [byday.get(d, 0.0) for d in sig_days]
        base = statistics.mean(bd) if bd else 0.0
        sp3 = (statistics.mean(sd) / base) if base > 0 else (
            float("inf") if sum(sd) > 0 else 0.0)
        voi = (sum(sd) / oi[sym]) if oi[sym] > 0 else 0.0
        # footprint on the nearest strike above spot
        fp = None
        ks = sorted(strikes[sym])
        if ks:
            px_, o_ = strikes[sym][ks[0]]
            if px_ > 0:
                fp = (BUDGET / (px_ * 100)) / max(o_, 1)
        fires = (gate == "ok" and sp3 >= SPIKE_MIN and voi >= VOI_MIN)
        out.append(dict(sym=sym, spot=spot.get(sym, 0), gate=gate,
                        sessions=len(act), vol20=tot, base=base,
                        sig=sum(sd), spike3=sp3, voi=voi, oi=oi[sym],
                        fp=fp, fires=fires))

    with LOG.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    elig = [o for o in out if o["gate"] == "ok"]
    fired = [o for o in out if o["fires"]]
    print(f"{len(out)} names scored | {len(elig)} passed the gate | "
          f"{len(fired)} FIRED\n")
    print(f"  {'sym':<7}{'spot':>8}{'base/day':>10}{'last3':>8}"
          f"{'spike3':>8}{'vol/OI':>8}{'OI':>8}{'footprint':>11}")
    print("  " + "-" * 70)
    for o in sorted(fired, key=lambda x: -x["spike3"]):
        f_ = f"{o['fp']:.0f}x" if o["fp"] else "-"
        s3 = "inf" if o["spike3"] == float("inf") else f"{o['spike3']:.1f}"
        print(f"  {o['sym']:<7}{o['spot']:>8.2f}{o['base']:>10.1f}"
              f"{o['sig']:>8,.0f}{s3:>8}{o['voi']:>8.2f}{o['oi']:>8,.0f}{f_:>11}")
    if not fired:
        print("  nothing fired")
    print(f"\n  near misses (one condition met):")
    near = [o for o in elig if not o["fires"] and
            (o["spike3"] >= SPIKE_MIN or o["voi"] >= VOI_MIN)]
    for o in sorted(near, key=lambda x: -max(x["spike3"] if x["spike3"] != float('inf') else 0, x["voi"]))[:12]:
        s3 = "inf" if o["spike3"] == float("inf") else f"{o['spike3']:.1f}"
        print(f"    {o['sym']:<7}spike3 {s3:>6}   vol/OI {o['voi']:>6.2f}")
    print(f"\n  wrote {LOG} - {len(out)} rows, every name with its score")
    print(f"  gate failures: "
          + ", ".join(f"{k} {sum(1 for o in out if o['gate'].startswith(k))}"
                      for k in ("thin", "quiet")))


if __name__ == "__main__":
    main()
