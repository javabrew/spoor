"""One row per takeover. Just-OTM, short-dated calls. No pooling, no averaging.

Band: moneyness 1.05-1.25 at entry, DTE <= 30.
Entry: close on session 1, the last session before the announcement.
Exit:  best close in the five sessions after.
A contract that printed before and went silent after is counted as a ZERO.

The CTRL columns are the same band, same rule, in the same name's window 120
days earlier - what that name's just-OTM short-dated calls did when there was
no deal.

Usage:  python3.12 study/spoor/per_name.py [--all]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics, sys
from collections import defaultdict

P = pathlib.Path(_os.path.join(SPOOR_HOME, "panel.csv"))
LO, HI, DTE_MAX = 1.05, 1.25, 30


def collect(win):
    by = defaultdict(dict)
    ev = {}
    with P.open() as f:
        for r in csv.DictReader(f):
            if r["window"] == win:
                by[(r["sym"], r["contract"])][int(r["sessions_before"])] = r
                ev[r["sym"]] = r["event_date"]
    spot_by = {}
    with P.open() as f:
        for r in csv.DictReader(f):
            if r["window"] == win:
                spot_by[(r["sym"], int(r["sessions_before"]))] = float(r["spot"])
    out = defaultdict(list)
    for (sym, con), d in by.items():
        e = d.get(1) or d.get(2)
        if not e:
            continue
        ep = float(e["close"] or 0)
        if ep <= 0 or not (LO <= float(e["moneyness"]) < HI) \
           or int(e["dte"]) > DTE_MAX:
            continue
        post = [float(d[k]["close"] or 0) for k in d if k < 0]
        # A contract with no post-window print is NOT automatically worthless.
        # MKTX gapped +29% and its calls simply stopped printing - a 5-15% OTM
        # strike under that gap is deep in the money and exercisable. So the
        # floor is INTRINSIC value against the post-event spot, which is the
        # least the holder could realise. Absence means "did not trade", and
        # scoring it zero understated the sample.
        if post:
            exit_px = max(post)
        else:
            k = float(e["strike"])
            sp = max((spot_by[(sym, j)] for j in range(-5, 0)
                      if (sym, j) in spot_by), default=0.0)
            exit_px = max(0.0, sp - k)
        mult = exit_px / ep
        out[sym].append(dict(con=con, entry=ep, mult=mult,
                             mny=float(e["moneyness"]), dte=int(e["dte"]),
                             spot=float(e["spot"]), silent=not post,
                             imputed=not post))
    return out, ev


def main():
    pre, ev = collect("pre")
    ctl, _ = collect("ctrl")
    rows = []
    for sym, g in pre.items():
        m = [x["mult"] for x in g]
        best = max(g, key=lambda x: x["mult"])
        c = [x["mult"] for x in ctl.get(sym, [])]
        rows.append(dict(sym=sym, date=ev[sym], spot=g[0]["spot"], n=len(g),
                         med_entry=statistics.median([x["entry"] for x in g]),
                         med=statistics.median(m), best=max(m),
                         bcon=best["con"], bentry=best["entry"],
                         hit5=sum(x >= 5 for x in m) / len(m),
                         cn=len(c),
                         cmed=statistics.median(c) if c else None))
    rows.sort(key=lambda r: -r["med"])
    show = rows if "--all" in sys.argv else rows
    print(f"JUST-OTM SHORT-DATED CALLS, one row per takeover")
    print(f"moneyness {LO}-{HI}, DTE <= {DTE_MAX}, entry = close session 1, "
          f"exit = best of next 5, silent = 0\n")
    print(f"  {'sym':<6}{'announced':<12}{'spot':>7}{'n':>4}{'med entry':>10}"
          f"{'med mult':>9}{'>=5x':>6}{'best':>8}{'ctrl n':>7}{'ctrl med':>9}")
    print("  " + "-" * 80)
    for r in show:
        cm = f"{r['cmed']:.2f}x" if r["cmed"] is not None else "-"
        print(f"  {r['sym']:<6}{r['date']:<12}{r['spot']:>7.2f}{r['n']:>4}"
              f"{r['med_entry']:>10.2f}{r['med']:>8.1f}x{r['hit5']:>6.0%}"
              f"{r['best']:>7.0f}x{r['cn']:>7}{cm:>9}")
    nimp = sum(1 for g in pre.values() for x in g if x["imputed"])
    ntot = sum(len(g) for g in pre.values())
    print(f"\n  {nimp} of {ntot} contracts had no post print and were valued at "
          f"INTRINSIC against the post-event spot")
    med = [r["med"] for r in rows]
    paired = [(r["med"], r["cmed"]) for r in rows if r["cmed"] is not None]
    print(f"\n  {len(rows)} names with a tradeable contract in the band")
    print(f"  median of the per-name medians: {statistics.median(med):.1f}x")
    print(f"  names whose median contract paid >= 5x: "
          f"{sum(x >= 5 for x in med)}/{len(med)} "
          f"({sum(x >= 5 for x in med)/len(med):.0%})")
    print(f"  names whose median contract LOST: "
          f"{sum(x < 1 for x in med)}/{len(med)} "
          f"({sum(x < 1 for x in med)/len(med):.0%})")
    if paired:
        up = sum(1 for a, b in paired if a > b)
        print(f"\n  {len(paired)} names have the band in BOTH windows")
        print(f"    pre median beat its own control in {up}/{len(paired)}")
        print(f"    median pre  {statistics.median([a for a,_ in paired]):.1f}x")
        print(f"    median ctrl {statistics.median([b for _,b in paired]):.2f}x")


if __name__ == "__main__":
    main()
