"""Turn the option panel into a feature matrix. No hypothesis about what matters.

The user, after watching Claude propose peak volume, then volume-vs-baseline,
then breadth-and-persistence: "it may not be for us to directly find the
pattern. Collect the data and run serious data-mining."

So this computes everything cheaply derivable from the panel and leaves the
selection to a model.  Each hand-picked filter so far produced a different
answer, and each answer was an artifact of the pick.

One row per (name, window).  Label: 1 if the window precedes a takeover, 0 if
it is the control 120 days earlier.  Features, grouped only for readability -
nothing here asserts that any group is the signal:

  level        total / peak / mean daily volume, notional
  shape        peak over median, last-5 over first-15, slope of daily volume
  breadth      distinct contracts traded, contracts over various volume floors
  persistence  longest run of consecutive active sessions, active-day count
  openinterest start-to-end OI change, max single-contract OI build
  moneyness    volume-weighted mean, share of volume ITM / ATM / OTM
  tenor        volume-weighted DTE, share in nearest expiry
  price        volume-weighted option price, share of volume under $1
  concentration  Herfindahl of volume across contracts and across days

CAUTION ON SAMPLE SIZE.  39 deals gives ~78 rows against ~30 features.  That
overfits trivially - any model will find something.  The event list has to grow
(13D filings reuse the same EDGAR path) and validation has to be out-of-sample
by time, not by random split.

Writes study/uoa_features.csv.

Usage:  python3.12 study/spoor/features.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import math
import pathlib
import statistics
from collections import defaultdict

PANEL = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
OUT = pathlib.Path(_os.path.join(SPOOR_HOME, "features.csv"))


def herfindahl(xs):
    t = sum(xs)
    return sum((x / t) ** 2 for x in xs) if t > 0 else 0.0


def slope(pairs):
    """OLS slope of volume against session index, normalised by mean volume."""
    if len(pairs) < 3:
        return 0.0
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0 or my == 0:
        return 0.0
    return (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den) / my


def _by_contract(rs):
    d = defaultdict(list)
    for r in rs:
        d[r["contract"]].append(r)
    return d


def build():
    rows = list(csv.DictReader(PANEL.open()))
    for r in rows:
        for k in ("gap", "strike", "close", "volume", "open_interest", "spot",
                  "moneyness"):
            r[k] = float(r[k]) if r[k] not in ("", None) else 0.0
        r["sessions_before"] = int(r["sessions_before"])
        r["dte"] = int(r["dte"])

    groups = defaultdict(list)
    for r in rows:
        if 1 <= r["sessions_before"] <= 20:          # strictly BEFORE the event
            groups[(r["sym"], r["event_date"], r["window"])].append(r)

    out = []
    for (sym, ev, window), rs in groups.items():
        vols = [r["volume"] for r in rs]
        tot = sum(vols)
        if tot <= 0:
            continue
        by_day = defaultdict(float)
        by_con = defaultdict(float)
        oi_first, oi_last = {}, {}
        for r in rs:
            by_day[r["sessions_before"]] += r["volume"]
            by_con[r["contract"]] += r["volume"]
            c = r["contract"]
            if c not in oi_first or r["sessions_before"] > oi_first[c][0]:
                oi_first[c] = (r["sessions_before"], r["open_interest"])
            if c not in oi_last or r["sessions_before"] < oi_last[c][0]:
                oi_last[c] = (r["sessions_before"], r["open_interest"])

        days = sorted(by_day)
        dvals = [by_day[d] for d in days]
        med = statistics.median([v for v in dvals if v > 0] or [0])
        active = sorted(by_day)
        runs, cur = [], 1
        for a, b in zip(active, active[1:]):
            cur = cur + 1 if b == a + 1 else (runs.append(cur) or 1)
        runs.append(cur)

        notional = sum(r["volume"] * r["close"] * 100 for r in rs)
        vw = lambda f: sum(r["volume"] * f(r) for r in rs) / tot
        share = lambda pred: sum(r["volume"] for r in rs if pred(r)) / tot
        oi_chg = sum(oi_last[c][1] - oi_first[c][1] for c in oi_first)
        oi_max = max((oi_last[c][1] - oi_first[c][1] for c in oi_first), default=0.0)
        last5 = sum(by_day[d] for d in by_day if d <= 5)
        first15 = sum(by_day[d] for d in by_day if d > 5)
        near = min((r["dte"] for r in rs), default=0)

        # ---- DRIFT features ------------------------------------------------
        # The user's extension: "we may even end up trading that drift only."
        # If followers notice the same flow, the option reprices BEFORE any
        # announcement - so the contract's own price path is a signal
        # independent of whether a deal ever arrives.  That trade has a STOP,
        # which the hold-to-event trade does not, and the stop is what collapses
        # the required hit rate.
        #
        # Measured net of the stock's move so this is the option's OWN drift
        # (vol and demand), not delta doing the work.
        drifts, runs_up, best_run = [], [], 0
        for con, rs_c in _by_contract(rs).items():
            seq = sorted(rs_c, key=lambda r: -r["sessions_before"])
            run = 0
            for a, b in zip(seq, seq[1:]):
                if a["close"] <= 0 or a["spot"] <= 0:
                    continue
                opt_ret = b["close"] / a["close"] - 1
                stk_ret = (b["spot"] / a["spot"] - 1) if a["spot"] else 0.0
                d = opt_ret - 4.0 * stk_ret          # crude delta scrub, OTM call
                drifts.append(d)
                run = run + 1 if d > 0 else 0
                best_run = max(best_run, run)
            runs_up.append(best_run)
        pos = [d for d in drifts if d > 0]

        out.append({
            "sym": sym, "event_date": ev, "window": window,
            "label": 1 if window == "pre" else 0,
            "vol_total": tot,
            "vol_peak_day": max(dvals),
            "vol_mean_day": tot / max(len(days), 1),
            "notional": notional,
            "peak_over_median": max(dvals) / med if med else 0.0,
            "last5_over_first15": (last5 / 5) / ((first15 / 15) or 1),
            "vol_slope": slope([(d, by_day[d]) for d in days]),
            "n_contracts": len(by_con),
            "n_contracts_100": sum(1 for v in by_con.values() if v >= 100),
            "n_contracts_500": sum(1 for v in by_con.values() if v >= 500),
            "n_active_days": len(days),
            "longest_run": max(runs),
            "oi_change": oi_chg,
            "oi_max_build": oi_max,
            "mny_vw": vw(lambda r: r["moneyness"]),
            "share_itm": share(lambda r: r["moneyness"] < 1.0),
            "share_atm": share(lambda r: 1.0 <= r["moneyness"] < 1.10),
            "share_otm20": share(lambda r: r["moneyness"] >= 1.20),
            "dte_vw": vw(lambda r: r["dte"]),
            "share_nearest": share(lambda r: r["dte"] <= near + 5),
            "price_vw": vw(lambda r: r["close"]),
            "share_cheap": share(lambda r: r["close"] <= 1.00),
            "hhi_contracts": herfindahl(list(by_con.values())),
            "hhi_days": herfindahl(dvals),
            "drift_mean": (sum(drifts) / len(drifts)) if drifts else 0.0,
            "drift_share_up": (len(pos) / len(drifts)) if drifts else 0.0,
            "drift_longest_run": best_run,
            "drift_max": max(drifts) if drifts else 0.0,
        })
    return out


def main():
    rows = build()
    if not rows:
        raise SystemExit("no rows - run collect.py first")
    keys = list(rows[0].keys())
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    pre = sum(1 for r in rows if r["label"] == 1)
    print(f"wrote {len(rows)} rows x {len(keys)-4} features to {OUT}")
    print(f"  {pre} pre-event windows, {len(rows)-pre} controls, "
          f"{len({r['sym'] for r in rows})} names")
    print(f"\n  {len(keys)-4} features on {len(rows)} rows will overfit.")
    print("  Grow the event list before trusting anything fitted here.")


if __name__ == "__main__":
    main()
