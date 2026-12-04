"""The user's rule, stated exactly: signal Tuesday, still there Friday, buy Friday,
exit Monday EOD.

  Tuesday  = session 4 before a Monday announcement
  Friday   = session 1
  the two 3-session signal windows are [4,5,6] and [1,2,3] - ADJACENT and
  NON-OVERLAPPING, so this is two independent volume bursts, not one smeared
  across six days.  That is a materially better test than the pre-registered
  early(5-8)+late(1-3) double, whose windows overlapped.

Three things measured:

  A  GENERALISED, for power.  Fire at session s AND at s+3, any s, any weekday.
     pre vs ctrl gives the likelihood ratio of a persistence-confirmed fire.
  B  DOES PERSISTENCE ADD ANYTHING?  The same for the late fire ALONE.  If the
     single fire separates as well, "still there on Friday" is decoration.
  C  THE CONFOUND the pre-registration demanded: total firing sessions per
     window.  A window with more fires of any kind shows more pairs by chance.
  D  THE EXACT TRADE: session 4 and session 1 both firing, Monday-announced
     names only.  Tiny sample, reported anyway.

Economics use the measured unconditional weekend return of -2.93% (breakeven
1 in 376) and the 1.74x Monday hazard.

Usage:  python3.12 study/spoor/persist_weekend.py
"""
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_N = 3, 7
MIN_SESS, MIN_VOL = 4, 50
SPIKE_MIN, VOI_MIN = 3.0, 0.5
GAP = 3
LOSS, PAYOFF = 0.0293, 12.0
iso = lambda s: date(*map(int, s.split("-")))


def fisher_one_sided(a, b, c, d):
    n = a + b + c + d; r1 = a + b; c1 = a + c
    tot = num = 0.0
    for x in range(max(0, c1 - b), min(r1, c1) + 1):
        p = (math.comb(r1, x) * math.comb(n - r1, c1 - x)) / math.comb(n, c1)
        tot += p
        if x >= a:
            num += p
    return num / tot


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


def fired(byday, byoi, s):
    hist = list(range(s, s + SIG_N + BASE_N))
    if hist[-1] > 20:
        return None
    sig = [byday.get(x, 0.0) for x in hist[:SIG_N]]
    base = [byday.get(x, 0.0) for x in hist[SIG_N:]]
    act = [x for x in hist if byday.get(x, 0.0) > 0]
    tot = sum(byday.get(x, 0.0) for x in hist)
    if not (len(act) >= MIN_SESS and tot >= MIN_VOL):
        return None
    b = st.mean(base) if base else 0.0
    sp = (st.mean(sig) / b) if b > 0 else (float("inf") if sum(sig) > 0 else 0.0)
    pk = max([byoi.get(x, 0.0) for x in hist], default=0.0)
    voi = (sum(sig) / pk) if pk > 0 else 0.0
    return sp >= SPIKE_MIN and voi >= VOI_MIN


def main():
    vol, oi, when, ev = load()
    syms = sorted({k[0] for k in vol})
    both = [s for s in syms if (s, "pre") in vol and (s, "ctrl") in vol]
    F = {(s, w): {x: fired(vol[(s, w)], oi[(s, w)], x) for x in range(1, 14)}
         for s in both for w in ("pre", "ctrl")}

    # ---- A and B ----
    print(f"{len(both)} names, both windows.  signal {SIG_N} sessions vs "
          f"{BASE_N} base, gap {GAP}\n")
    print("A/B  PERSISTENCE-CONFIRMED FIRE vs SINGLE FIRE")
    print(f"  {'condition':<34}{'pre hit':>9}{'pre n':>7}{'sens':>8}"
          f"{'ctl hit':>9}{'ctl n':>7}{'FPR':>8}{'LR':>7}{'p':>8}")
    print("  " + "-" * 97)
    rows = {}
    for lab, need_pair in (("single fire at s", False),
                           (f"fire at s AND at s+{GAP}", True)):
        tot = {"pre": [0, 0], "ctrl": [0, 0]}
        for sym in both:
            for w in ("pre", "ctrl"):
                for s in range(1, 14 - GAP):
                    a, b = F[(sym, w)].get(s), F[(sym, w)].get(s + GAP)
                    if a is None or (need_pair and b is None):
                        continue
                    tot[w][1] += 1
                    tot[w][0] += bool(a and (b if need_pair else True))
        p, c = tot["pre"], tot["ctrl"]
        sens = p[0] / p[1] if p[1] else 0
        fpr = c[0] / c[1] if c[1] else 0
        lr = sens / fpr if fpr else float("nan")
        pv = fisher_one_sided(p[0], p[1] - p[0], c[0], c[1] - c[0])
        rows[lab] = (sens, fpr, lr)
        print(f"  {lab:<34}{p[0]:>9}{p[1]:>7}{sens:>7.1%}"
              f"{c[0]:>9}{c[1]:>7}{fpr:>7.1%}{lr:>7.2f}{pv:>8.3f}")

    # conditional: given a fire at s, how often does it persist to s+GAP
    print(f"\n  GIVEN a fire at s, does it survive {GAP} sessions?")
    for w in ("pre", "ctrl"):
        n = k = 0
        for sym in both:
            for s in range(1, 14 - GAP):
                a, b = F[(sym, w)].get(s), F[(sym, w)].get(s + GAP)
                if a is None or b is None or not a:
                    continue
                n += 1; k += bool(b)
        print(f"    {w:<6}{k}/{n} = {k/n if n else 0:.0%} persist")

    # ---- C confound ----
    print("\nC  CONFOUND  total firing sessions per window (more fires -> more pairs)")
    for w in ("pre", "ctrl"):
        cnt = [sum(1 for x in F[(s, w)].values() if x) for s in both]
        print(f"    {w:<6} median {st.median(cnt):.1f}   mean {st.mean(cnt):.2f}"
              f"   windows with >=1 fire {sum(1 for c in cnt if c)}/{len(cnt)}")

    # ---- D the exact trade ----
    print("\nD  THE EXACT TRADE  fired at session 4 (Tue) AND session 1 (Fri),")
    print("   Monday-announced names, announcement lands the next session")
    mon = [s for s in both if iso(ev[s]).weekday() == 0]
    hit = [s for s in mon if F[(s, "pre")].get(1) and F[(s, "pre")].get(4)]
    print(f"     Monday-announced gated names   {len(mon)}")
    print(f"     fired both Tue and Fri         {len(hit)}"
          + (f"   {', '.join(hit)}" if hit else ""))
    cg = ch = 0
    for sym in both:
        for s in range(1, 11):
            d = when[(sym, "ctrl")].get(s)
            if not d or iso(d).weekday() != 4:
                continue
            a, b = F[(sym, "ctrl")].get(s), F[(sym, "ctrl")].get(s + GAP)
            if a is None or b is None:
                continue
            cg += 1; ch += bool(a and b)
    print(f"     control Fri trials with a Tue+Fri pair  {ch}/{cg}"
          f" = {ch/cg if cg else 0:.1%}")

    # ---- economics ----
    print("\nECONOMICS  buy Friday close, exit Monday EOD")
    be = LOSS / (PAYOFF - (1 - LOSS))
    per = 1 / 6250.0
    print(f"  unconditional weekend return  -{LOSS:.2%}  (measured, n=1067)")
    print(f"  breakeven hit rate             {be:.2%} = 1 in {1/be:.0f}")
    print(f"  {'signal':<34}{'LR':>7}{'hit rate':>14}{'short':>9}{'E/trade':>10}")
    print("  " + "-" * 76)
    for lab, (sens, fpr, lr) in rows.items():
        if not lr or math.isnan(lr):
            continue
        h = per * 1.74 * lr
        e = h * PAYOFF + (1 - h) * (1 - LOSS) - 1
        print(f"  {lab:<34}{lr:>7.2f}{'1 in '+format(1/h,',.0f'):>14}"
              f"{be/h:>8.1f}x{e:>10.2%}")
    need = be / (per * 1.74)
    print(f"\n  an LR of {need:.1f} would clear it. we have "
          f"{max(r[2] for r in rows.values() if not math.isnan(r[2])):.2f}")


if __name__ == "__main__":
    main()
