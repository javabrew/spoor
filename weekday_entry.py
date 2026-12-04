"""Does scanning/entering on ONE weekday beat scanning every day?

The question: 35% of M&A announcements land Monday pre-open, so Friday is the
insider's deadline.  Does a Friday-only entry rule raise the likelihood ratio?

A rolling scan is simulated instead of the single 20-session read, so every
(name, window, session) is one trial with a weekday attached.  Fires in the PRE
window are hits, fires in the CTRL window are false positives, and LR =
sensitivity / FPR per weekday.

ONE COMPROMISE, stated because it changes the numbers.  scan2 uses a 3-session
signal against a 17-session base, needing 20 sessions of history before the
first trial.  panel_full holds only 20 pre-announcement sessions, so a rolling
scan with that base can evaluate exactly one day.  The base here is 7 sessions,
which allows trials at sessions 1-13.  spike3 therefore is NOT comparable to
the live scan's spike3 - but it is computed identically in both arms, so the
weekday COMPARISON is valid, which is the only thing being asked.

Reads panel_full.csv.  Collects nothing.

Usage:  python3.12 study/spoor/weekday_entry.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_N = 3, 7
MIN_SESS, MIN_VOL = 4, 50          # scaled from 8/100 on a 20-session window
SPIKE_MIN, VOI_MIN = 3.0, 0.5
HOLD = 10
WD = ["Mon", "Tue", "Wed", "Thu", "Fri"]
iso = lambda s: date(*map(int, s.split("-")))


def load():
    vol = defaultdict(lambda: defaultdict(float))
    oi = defaultdict(lambda: defaultdict(float))
    when, ev = defaultdict(dict), {}
    with (H / "panel_full.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); p = float(r["close"] or 0)
                v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            except (TypeError, ValueError):
                continue
            if not (0 <= s <= 20) or d <= 0:
                continue
            k = (r["sym"], r["window"])
            ev[r["sym"]] = r["event_date"]
            when[k][s] = r["date"]
            if not (MNY_LO <= m < MNY_HI) or p <= 0 or p > PX_MAX:
                continue
            vol[k][s] += v
            oi[k][s] = max(oi[k][s], o)
    return vol, oi, when, ev


def trial(byday, byoi, s):
    """Scan as of session s. Returns (gate, spike3, voi) or None if no history."""
    hist = list(range(s, s + SIG_N + BASE_N))
    if hist[-1] > 20:
        return None
    sig = [byday.get(x, 0.0) for x in hist[:SIG_N]]
    base = [byday.get(x, 0.0) for x in hist[SIG_N:]]
    act = [x for x in hist if byday.get(x, 0.0) > 0]
    tot = sum(byday.get(x, 0.0) for x in hist)
    b = st.mean(base) if base else 0.0
    sp = (st.mean(sig) / b) if b > 0 else (float("inf") if sum(sig) > 0 else 0.0)
    pk = max([byoi.get(x, 0.0) for x in hist], default=0.0)
    voi = (sum(sig) / pk) if pk > 0 else 0.0
    return (len(act) >= MIN_SESS and tot >= MIN_VOL), sp, voi


def main():
    vol, oi, when, ev = load()
    syms = sorted({k[0] for k in vol})
    both = [s for s in syms if (s, "pre") in vol and (s, "ctrl") in vol]

    # trials: weekday -> window -> [gated, fired]
    tab = {w: {x: [0, 0] for x in ("pre", "ctrl")} for w in range(5)}
    fires = defaultdict(list)          # (sym, window) -> [(session, weekday)]
    for sym in both:
        for w in ("pre", "ctrl"):
            for s in range(1, 21):
                t = trial(vol[(sym, w)], oi[(sym, w)], s)
                if t is None:
                    continue
                gate, sp, voi = t
                d = when[(sym, w)].get(s)
                if not d:
                    continue
                wd = iso(d).weekday()
                if wd > 4 or not gate:
                    continue
                tab[wd][w][0] += 1
                if sp >= SPIKE_MIN and voi >= VOI_MIN:
                    tab[wd][w][1] += 1
                    fires[(sym, w)].append((s, wd))

    print(f"{len(both)} names with both windows.  rolling scan, "
          f"{SIG_N}-session signal vs {BASE_N}-session base, sessions 1-13\n")
    print("TRIAL-LEVEL, every (name, session) is one scan")
    print(f"  {'scan day':<10}{'pre gated':>11}{'pre fired':>11}{'sens':>8}"
          f"{'ctl gated':>11}{'ctl fired':>11}{'FPR':>8}{'LR':>8}")
    print("  " + "-" * 78)
    tot = {x: [0, 0] for x in ("pre", "ctrl")}
    for wd in range(5):
        p, c = tab[wd]["pre"], tab[wd]["ctrl"]
        for x, v in (("pre", p), ("ctrl", c)):
            tot[x][0] += v[0]; tot[x][1] += v[1]
        sens = p[1] / p[0] if p[0] else 0
        fpr = c[1] / c[0] if c[0] else 0
        lr = sens / fpr if fpr else float("nan")
        print(f"  {WD[wd]:<10}{p[0]:>11}{p[1]:>11}{sens:>7.1%}"
              f"{c[0]:>11}{c[1]:>11}{fpr:>7.1%}{lr:>8.2f}")
    sens = tot["pre"][1] / tot["pre"][0]; fpr = tot["ctrl"][1] / tot["ctrl"][0]
    print("  " + "-" * 78)
    print(f"  {'ALL DAYS':<10}{tot['pre'][0]:>11}{tot['pre'][1]:>11}{sens:>7.1%}"
          f"{tot['ctrl'][0]:>11}{tot['ctrl'][1]:>11}{fpr:>7.1%}{sens/fpr:>8.2f}")

    # event level: does the name fire at all on that weekday, within the hold
    print(f"\nEVENT-LEVEL, catch at least one fire within {HOLD} sessions of day 0")
    print(f"  {'rule':<16}{'events caught':>15}{'of':>5}{'catch %':>10}"
          f"{'ctrl names firing':>20}{'ratio':>8}")
    print("  " + "-" * 76)
    for lab, days in (("any day", {0, 1, 2, 3, 4}), ("Mon only", {0}),
                      ("Tue only", {1}), ("Wed only", {2}), ("Thu only", {3}),
                      ("Fri only", {4}), ("Thu+Fri", {3, 4}),
                      ("Wed+Thu+Fri", {2, 3, 4})):
        cp = sum(1 for s in both if any(
            wd in days and sess <= HOLD for sess, wd in fires.get((s, "pre"), [])))
        cc = sum(1 for s in both if any(
            wd in days and sess <= HOLD for sess, wd in fires.get((s, "ctrl"), [])))
        print(f"  {lab:<16}{cp:>15}{len(both):>5}{cp/len(both):>9.0%}"
              f"{cc:>20}{(cp/cc if cc else float('nan')):>8.2f}")

    # do Monday-announced deals behave differently?
    print("\nSPLIT BY ANNOUNCEMENT WEEKDAY  (does a weekend-signed deal leak earlier?)")
    print(f"  {'announced':<12}{'names':>7}{'fired <=10 sess':>17}{'rate':>8}"
          f"{'median lead':>13}")
    print("  " + "-" * 57)
    for wd in range(5):
        grp = [s for s in both if iso(ev[s]).weekday() == wd]
        if not grp:
            continue
        f = [s for s in grp if any(sess <= HOLD for sess, _ in fires.get((s, "pre"), []))]
        leads = [min(sess for sess, _ in fires[(s, "pre")] if sess <= HOLD) for s in f]
        print(f"  {WD[wd]:<12}{len(grp):>7}{len(f):>17}{len(f)/len(grp):>7.0%}"
              f"{(st.median(leads) if leads else float('nan')):>13.1f}")


if __name__ == "__main__":
    main()
