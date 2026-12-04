"""The session-1 spike test, with earnings windows excluded.

The spike fires on 81% of pre-earnings windows against 61% of pre-takeover ones,
so earnings is the largest competing explanation for anything a live scanner
would see. Earnings dates are public, so the exclusion is free.

TWO EXCLUSIONS, because they mean different things:

  ABOUT TO REPORT   an earnings release within 10 calendar days AFTER the last
                    session of the window. This is the one that matters live:
                    the session-1 spike would just be people positioning for a
                    scheduled report.
  EARNINGS INSIDE   a release anywhere in the 20 sessions. Distorts the
                    window's own baseline, which is what session 1 is measured
                    against.

Foreign private issuers file 6-K, not 8-K, so ALC / IHS / MANU / SSYS have no
item 2.02 history. They are DROPPED rather than treated as never reporting.

Usage:  python3.12 study/spoor/spike_clean.py
"""
import csv
import json
import math
import pathlib
import statistics
from collections import defaultdict
from datetime import date, timedelta

HERE = pathlib.Path(__file__).parent
LO, HI, NEXP = 1.00, 1.15, 2
EARN = json.loads((HERE / "data" / "earnings_dates.json").read_text())
NO_DATA = {s for s, v in EARN.items() if not v}


def load(panel, win):
    rows, spot, dates = defaultdict(list), defaultdict(dict), defaultdict(dict)
    with (HERE / panel).open() as f:
        for r in csv.DictReader(f):
            if r["window"] != win:
                continue
            s = int(r["sessions_before"])
            rows[r["sym"]].append(r)
            spot[r["sym"]][s] = float(r["spot"])
            dates[r["sym"]][s] = r["date"]
    out = {}
    for sym, rs in rows.items():
        ref = spot[sym].get(20) or spot[sym].get(19)
        at1 = [r for r in rs if int(r["sessions_before"]) in (1, 2, 3)
               and int(r["dte"]) > 0]
        if not ref or not at1:
            continue
        exps = {e for _, e in sorted({(int(r["dte"]), r["expiry"])
                                      for r in at1})[:NEXP]}
        keep = {r["contract"] for r in rs if r["expiry"] in exps
                and LO <= float(r["strike"]) / ref < HI}
        v = defaultdict(float)
        for r in rs:
            if r["contract"] in keep:
                s = int(r["sessions_before"])
                if 1 <= s <= 20:
                    v[s] += float(r["volume"] or 0)
        if len(v) < 4 or sum(v.values()) <= 0:
            continue
        ds = sorted(dates[sym].values())
        out[sym] = dict(vol=v, lo=ds[0], hi=max(dates[sym][s] for s in dates[sym]
                                                if 1 <= s <= 20))
    return out


def iso(s):
    return date(*map(int, s.split("-")))


def flags(sym, w):
    e = EARN.get(sym, [])
    inside = any(w["lo"] <= d <= w["hi"] for d in e)
    last = iso(w["hi"])
    soon = any(0 <= (iso(d) - last).days <= 10 for d in e)
    return inside, soon


def ratio(v):
    return v.get(1, 0.0) / (sum(v.values()) / len(v))


def sgn(up, n):
    return (min(1.0, 2 * sum(math.comb(n, k)
                             for k in range(min(up, n - up) + 1)) / 2 ** n)
            if n else 1.0)


def fisher(a, b, c, d):
    f = math.factorial
    pr = lambda a, b, c, d: (f(a+b)*f(c+d)*f(a+c)*f(b+d)
                             / (f(a)*f(b)*f(c)*f(d)*f(a+b+c+d)))
    obs, tot = pr(a, b, c, d), 0.0
    for i in range(min(a+b, a+c) + 1):
        j, k, l = a+b-i, a+c-i, d-a+i
        if min(j, k, l) < 0:
            continue
        q = pr(i, j, k, l)
        if q <= obs * 1.0000001:
            tot += q
    return min(1.0, tot)


def main():
    pre, ctl = load("panel.csv", "pre"), load("panel.csv", "ctrl")
    print(f"dropped for no 8-K history (foreign filers): "
          f"{' '.join(sorted(NO_DATA & (set(pre) | set(ctl))))}\n")

    def cut(d, mode):
        out = {}
        for sym, w in d.items():
            if sym in NO_DATA or sym not in EARN:
                continue
            inside, soon = flags(sym, w)
            if mode == "all":
                out[sym] = w
            elif mode == "not_about_to_report" and not soon:
                out[sym] = w
            elif mode == "no_earnings_at_all" and not (inside or soon):
                out[sym] = w
        return out

    print(f"  {'sample':<26}{'pre':>14}{'ctrl':>14}{'LR at 3x':>10}"
          f"{'Fisher p':>10}")
    print("  " + "-" * 76)
    for mode, lab in (("all", "all names"),
                      ("not_about_to_report", "not about to report"),
                      ("no_earnings_at_all", "no earnings in window")):
        p, c = cut(pre, mode), cut(ctl, mode)
        ra = [ratio(w["vol"]) for w in p.values()]
        rb = [ratio(w["vol"]) for w in c.values()]
        if len(ra) < 8 or len(rb) < 8:
            print(f"  {lab:<26} too few: pre {len(ra)}, ctrl {len(rb)}")
            continue
        ua, ub = sum(x > 1 for x in ra), sum(x > 1 for x in rb)
        s3 = sum(x > 3 for x in ra) / len(ra)
        f3 = sum(x > 3 for x in rb) / len(rb)
        lr = s3 / f3 if f3 else float("inf")
        print(f"  {lab:<26}{ua:>5}/{len(ra):<3} {statistics.median(ra):>4.2f}"
              f"{ub:>7}/{len(rb):<3} {statistics.median(rb):>4.2f}"
              f"{lr:>10.2f}{fisher(ua, len(ra)-ua, ub, len(rb)-ub):>10.4f}")
    print("\n  'pre' and 'ctrl' show   n_above_own_average/n   median ratio")
    print("  LR at 3x = sensitivity / false-positive rate at a 3x threshold")

    # how many windows the exclusion actually removes
    for lab, d in (("pre", pre), ("ctrl", ctl)):
        tot = [s for s in d if s not in NO_DATA and s in EARN]
        soon = [s for s in tot if flags(s, d[s])[1]]
        ins = [s for s in tot if flags(s, d[s])[0]]
        print(f"\n  {lab}: {len(tot)} usable, {len(soon)} about to report "
              f"({len(soon)/len(tot):.0%}), {len(ins)} with earnings inside "
              f"({len(ins)/len(tot):.0%})")
        if lab == "pre" and soon:
            print(f"    about to report: {' '.join(sorted(soon))}")


if __name__ == "__main__":
    main()
