"""CROSS-SECTIONAL baseline: judge a name against its PEERS, not its own past.

The user: "the small-cap case probably needs a cross-sectional baseline rather
than a within-name one" - can you test it now.

Every measure in this project judged a name against its OWN recent history. That
is what thin names defeated: a mid-cap with 5 option bars a session has no
stable "normal", so no deviation from it is measurable. The training sample had a
median 57 bars per contract-session, the out-of-sample small caps had 5.

A cross-sectional baseline sidesteps that. The reference is the OTHER names
reporting in the same period, so:
  - no per-name history is needed, which is the whole point for thin names;
  - the week's market-wide common factor cancels, which is what contaminated
    things when GOOG dragged every name on 2026-10-30.

COHORTS INCLUDE THE CONTROLS. A real cohort is mostly non-movers - only 16.5% of
reporters move 10%+. Demeaning movers against a cohort of movers would be a
fiction, so the control panel is pooled in to form the reference. The cohort
median uses only the PREDICTOR, never any outcome, so this leaks nothing.

Measure: the scale-free tilt, so names of different size are comparable at all,
    TILT = [ (put ask$ - put bid$) - (call ask$ - call bid$) ] / total$
over the final 5 pre-release sessions, and separately over the T-2/T-1 window.

Reported raw against cohort-demeaned, with the majority-class baseline beside
every hit rate - a hit rate without it means nothing.

Usage:  python3.12 study/spoor/crosssec.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import bisect, csv, math, pathlib, statistics as st
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-4))


def measure(src, tag):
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
    out = []
    for key, e in ev.items():
        z = sorted(zip(*e["eq"])) if e["eq"][0] else []
        t, cl = [a for a, _ in z], [b for _, b in z]
        if not t:
            continue
        pre = date.fromisoformat(e["pre"])
        days = sorted({d for _, d, _, _, _, _, _ in e["b"] if d <= pre})
        if len(days) < 2:
            continue
        wk = set(days[-5:]); t1, t2 = days[-1], days[-2]
        acc = {"week": [0.0, 0.0], "win": [0.0, 0.0]}
        for ts, d, side, k, av, bv, c in e["b"]:
            i = bisect.bisect_right(t, ts) - 1
            if i < 0 or (ts - t[i]).total_seconds() > 3 * 3600:
                continue
            sp = cl[i]
            if not ((k < sp) if side == "P" else (k > sp)):
                continue
            aq, bq = av * c * 100, bv * c * 100
            net = (aq - bq) * (1 if side == "P" else -1)
            if d in wk:
                acc["week"][0] += net; acc["week"][1] += aq + bq
            if (d == t2 and ts.hour >= 15) or (d == t1 and ts.hour < 10):
                acc["win"][0] += net; acc["win"][1] += aq + bq
        row = dict(sym=key[0], anc=key[1], gap=e["gap"], tag=tag,
                   month=key[1][:7])
        ok = False
        for nm in ("week", "win"):
            a = acc[nm]
            row[nm] = (a[0] / a[1]) if a[1] > 0 else None
            ok = ok or row[nm] is not None
        if ok:
            out.append(row)
    return out


def report(rows, lbl):
    print(f"\n  ===== {lbl} =====")
    mv = [r for r in rows if r["tag"] == "MOVER"]
    print(f"  {len(rows)} cases in the cohort pool "
          f"({len(mv)} movers, {len(rows)-len(mv)} controls)")
    for nm, nice in (("week", "final week"), ("win", "T-2/T-1 window")):
        # cohort median from the WHOLE pool (movers + controls), predictor only
        coh = defaultdict(list)
        for r in rows:
            if r.get(nm) is not None:
                coh[r["month"]].append(r[nm])
        med = {m: st.median(v) for m, v in coh.items() if len(v) >= 4}
        print(f"\n    {nice}:  cohorts {len(med)} months, sizes "
              f"{sorted(len(v) for v in coh.values())}")
        print(f"      {'variant':<24}{'n':>4}{'signal':>9}{'trivial':>9}{'edge':>7}")
        for vn, f in (("raw tilt", lambda r: r[nm]),
                      ("cohort-demeaned",
                       lambda r: (r[nm] - med[r["month"]])
                       if r["month"] in med else None)):
            q = [r for r in mv if r.get(nm) is not None and f(r) is not None
                 and f(r) != 0]
            if len(q) < 10:
                print(f"      {vn:<24}{len(q):>4}   thin")
                continue
            n = len(q); ndn = sum(1 for r in q if r["gap"] < 0)
            hit = sum(1 for r in q if (f(r) > 0 and r["gap"] < 0)
                      or (f(r) < 0 and r["gap"] > 0))
            triv = max(ndn, n - ndn)
            print(f"      {vn:<24}{n:>4}{100*hit/n:>8.0f}%{100*triv/n:>8.0f}%"
                  f"{100*(hit-triv)/n:>+6.0f}")


TR = measure(H / "panel_earn5.csv", "MOVER")
CT = measure(H / "panel_ctrl5.csv", "CTRL")
OO = measure(H / "panel_oos1h.csv", "MOVER")
report(TR + CT, "TRAINING period (5-minute), movers + controls as the cohort")
report(OO, "OUT-OF-SAMPLE period (hourly), movers only - no controls collected")
report(TR + CT + OO, "ALL POOLED (interval mismatch - read with care)")
