"""The exact trade: buy Friday's close, exit Monday's close if no deal.

The previous test - "fired at least once in the 10 sessions before day 0" - was
wrong for this.  It gives both arms ten independent chances to fire, so a
session-10 fire counts the same as a session-1 fire and the control window
catches up purely on shots.  The trade needs a lead of EXACTLY ONE SESSION:
the fire is visible at Friday's close, the announcement lands Monday.

So the test is narrow and the sample is small by construction.  There are only
29 Monday-announced deals among the gated names, and each contributes one
trial.  Reported either way.

Usage:  python3.12 study/spoor/friday_monday.py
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
    gate = len(act) >= MIN_SESS and tot >= MIN_VOL
    return gate, sp, voi


def fisher_one_sided(a, b, c, d):
    n = a + b + c + d; r1 = a + b; c1 = a + c
    tot = num = 0.0
    for x in range(max(0, c1 - b), min(r1, c1) + 1):
        p = (math.comb(r1, x) * math.comb(n - r1, c1 - x)) / math.comb(n, c1)
        tot += p
        if x >= a:
            num += p
    return num / tot


def main():
    vol, oi, when, ev = load()
    syms = sorted({k[0] for k in vol})
    both = [s for s in syms if (s, "pre") in vol and (s, "ctrl") in vol]

    def fired(sym, w, s):
        t = trial(vol[(sym, w)], oi[(sym, w)], s)
        if t is None or not t[0]:
            return None
        return t[1] >= SPIKE_MIN and t[2] >= VOI_MIN

    # LEAD-TIME DISTRIBUTION, every gated trial, so the shape is visible
    print("LEAD-TIME of a fire, by session before the announcement")
    print("  a fire at session 1 is the only one a Friday-close entry can use\n")
    print(f"  {'session':<9}{'pre gated':>11}{'pre fired':>11}{'rate':>8}"
          f"{'ctl gated':>11}{'ctl fired':>11}{'rate':>8}{'LR':>7}")
    print("  " + "-" * 76)
    for s in range(1, 12):
        pg = pf = cg = cf = 0
        for sym in both:
            for w, (g, fr) in (("pre", (0, 0)), ("ctrl", (0, 0))):
                r = fired(sym, w, s)
                if r is None:
                    continue
                if w == "pre":
                    pg += 1; pf += r
                else:
                    cg += 1; cf += r
        a = pf / pg if pg else 0; b = cf / cg if cg else 0
        print(f"  {s:<9}{pg:>11}{pf:>11}{a:>7.1%}{cg:>11}{cf:>11}{b:>7.1%}"
              f"{(a/b if b else float('nan')):>7.2f}")

    # THE TRADE: fire visible at the Friday close, announcement the next session
    print("\n\nTHE TRADE  fire at session 1, and session 1 is a Friday")
    mon = [s for s in both if iso(ev[s]).weekday() == 0]
    hit = [s for s in mon if fired(s, "pre", 1)]
    print(f"  Monday-announced gated names        {len(mon)}")
    print(f"  of which fired on the prior Friday  {len(hit)}   "
          f"= {len(hit)/len(mon) if mon else 0:.0%}")
    if hit:
        print(f"    {', '.join(hit)}")
    # control: a Friday fire with no deal behind it
    cg = cf = 0
    for sym in both:
        for s in range(1, 14):
            d = when[(sym, "ctrl")].get(s)
            if not d or iso(d).weekday() != 4:
                continue
            r = fired(sym, "ctrl", s)
            if r is None:
                continue
            cg += 1; cf += r
    print(f"\n  control Friday trials               {cg}")
    print(f"  of which fired                      {cf}   = {cf/cg if cg else 0:.1%}")
    if mon and cg:
        sens = len(hit) / len(mon); fpr = cf / cg
        lr = sens / fpr if fpr else float("nan")
        p = fisher_one_sided(len(hit), len(mon) - len(hit), cf, cg - cf)
        print(f"\n  sensitivity {sens:.1%}   FPR {fpr:.1%}   LR {lr:.2f}"
              f"   one-sided p {p:.3f}")

        # expectancy of the weekend trade
        print("\n\nEXPECTANCY  buy Friday close, exit Monday close if no deal")
        LOSS, PAYOFF = 0.0769, 12.0        # measured weekend decay, BRZE payoff
        be = (1 - (1 - LOSS)) / (PAYOFF - (1 - LOSS))
        print(f"  weekend decay when wrong   -{LOSS:.1%}  (measured, n=709)")
        print(f"  payoff when right           {PAYOFF:.0f}x")
        print(f"  breakeven hit rate          {be:.2%}  = 1 in {1/be:.0f}")
        # per-Monday base rate, scaled from the 10-session figure
        for _ in ():
            pass
        per_sess = 1 / 6250.0            # 1-in-625 over 10 sessions
        monday = per_sess * 1.74
        print(f"\n  unconditional, per session  1 in {1/per_sess:,.0f}")
        print(f"  a Monday specifically       1 in {1/monday:,.0f}  (1.74x hazard)")
        for L, lab in ((lr, "measured Friday-fire LR"), (1.42, "weekday-cell LR")):
            if L and not math.isnan(L):
                h = monday * L
                print(f"  x {lab:<26} 1 in {1/h:,.0f}"
                      f"   {'PASSES' if h > be else f'short by {be/h:.0f}x'}")


if __name__ == "__main__":
    main()
