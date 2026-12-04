"""Tests 1 and 2 from the insider-psychology list. Shape of the fire, and weekday.

The premise: every metric so far (spike3, vol/OI, footprint, persistence)
measures UNUSUAL, and unusual is dominated by gamblers.  The DTE result proves
it - fires are 2.9x more frequent at 0-7 days to expiry, which is lottery
behaviour, not someone who knows a deal lands in three weeks.

So test the SHAPE of the volume instead of its size.  A tippee does not know
the date or the price, only "big premium, soon".  That forces:

  one expiry, far enough out to be safe   -> few expiries, mid-curve, not front
  one strike inside the expected gap      -> few strikes, moneyness 1.05-1.20
  one decision on the day they were told  -> concentrated, not laddered

A gambler ladders strikes, buys the front weekly, and chases.

TEST 2, weekday.  Deals sign over weekends and after Friday board meetings, so
a leak should land Monday.  The control window is 364 days earlier = 52 weeks,
so pre and ctrl align weekday-for-weekday by construction.  Any difference is
therefore not a calendar artifact.

Band and fire rule copied from scan2.py so the populations match:
  1.00 <= moneyness < 1.30, 0 < close <= 2.00, calls
  gate  >= 8 active sessions and >= 100 contracts in sessions 1-20
  fire  spike3 >= 3.0 and vol/OI >= 0.5

Reads panel_full.csv only.  Collects nothing.

Usage:  python3.12 study/spoor/shape.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict
from datetime import date

H = pathlib.Path(__file__).parent
PANEL = H / "panel_full.csv"
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_LO, BASE_HI = 3, 4, 20
MIN_SESS, MIN_VOL = 8, 100
SPIKE_MIN, VOI_MIN = 3.0, 0.5
WD = ["Mon", "Tue", "Wed", "Thu", "Fri"]
iso = lambda s: date(*map(int, s.split("-")))


def load():
    """rows -> (sym, window) -> session -> list of (dte, strike, mny, vol, oi, date)

    Two collections: `band` is the scan2 band only, `allexp` is every contract
    regardless of band, needed to rank an expiry on the curve the trader
    actually saw that day.
    """
    band = defaultdict(lambda: defaultdict(list))
    allexp = defaultdict(lambda: defaultdict(set))
    ev = {}
    with PANEL.open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); dte = int(r["dte"])
                mny = float(r["moneyness"]); px = float(r["close"] or 0)
                vol = float(r["volume"] or 0); oi = float(r["open_interest"] or 0)
                k = float(r["strike"])
            except (TypeError, ValueError):
                continue
            key = (r["sym"], r["window"])
            ev[r["sym"]] = r["event_date"]
            if 0 <= s <= 20 and dte > 0:
                allexp[key][s].add(dte)
            if not (0 <= s <= 20) or dte <= 0:
                continue
            if not (MNY_LO <= mny < MNY_HI) or px <= 0 or px > PX_MAX:
                continue
            band[key][s].append((dte, k, mny, vol, oi, r["date"]))
    return band, allexp, ev


def score(bs):
    """spike3 / vol-OI / gate on sessions 1-20, exactly as scan2 does it."""
    byday = {s: sum(t[3] for t in bs.get(s, [])) for s in range(1, 21)}
    act = [s for s, v in byday.items() if v > 0]
    tot = sum(byday.values())
    peak_oi = max([t[4] for s in range(1, 21) for t in bs.get(s, [])], default=0.0)
    sig = [byday[s] for s in range(1, SIG_N + 1)]
    base = [byday[s] for s in range(BASE_LO, BASE_HI + 1)]
    b = st.mean(base) if base else 0.0
    sp = (st.mean(sig) / b) if b > 0 else (float("inf") if sum(sig) > 0 else 0.0)
    voi = (sum(sig) / peak_oi) if peak_oi > 0 else 0.0
    gate = len(act) >= MIN_SESS and tot >= MIN_VOL
    return gate, sp, voi, sum(sig), byday


def shape(bs, ae):
    """Shape of the sessions 1-3 band volume. None if nothing traded."""
    rows = [t for s in range(1, SIG_N + 1) for t in bs.get(s, []) if t[3] > 0]
    if not rows:
        return None
    tv = sum(t[3] for t in rows)
    by_exp, by_k = defaultdict(float), defaultdict(float)
    for dte, k, mny, vol, _, _ in rows:
        by_exp[dte] += vol
        by_k[k] += vol
    top_dte = max(by_exp, key=by_exp.get)
    # rank the busiest expiry on the curve listed that session
    ranks = []
    for s in range(1, SIG_N + 1):
        avail = sorted(ae.get(s, []))
        if top_dte in avail:
            ranks.append(avail.index(top_dte) + 1)
    return dict(
        n_exp=len(by_exp),
        exp_top=by_exp[top_dte] / tv,
        vw_dte=sum(t[0] * t[3] for t in rows) / tv,
        top_dte=top_dte,
        exp_rank=(st.median(ranks) if ranks else None),
        n_k=len(by_k),
        k_top=max(by_k.values()) / tv,
        vw_mny=sum(t[2] * t[3] for t in rows) / tv,
        vol=tv)


def cmp(label, pre, ctrl, fmt="{:.2f}"):
    if not pre or not ctrl:
        print(f"  {label:<22}{'-':>10}{'-':>10}")
        return
    mp, mc = st.median(pre), st.median(ctrl)
    arrow = "  <--" if abs(mp - mc) > 0.15 * max(abs(mc), 1e-9) else ""
    print(f"  {label:<22}{fmt.format(mp):>10}{fmt.format(mc):>10}"
          f"{len(pre):>7}{len(ctrl):>7}{arrow}")


def main():
    band, allexp, ev = load()
    syms = sorted({k[0] for k in band})
    both = [s for s in syms if (s, "pre") in band and (s, "ctrl") in band]

    sc, sh = {}, {}
    for s in both:
        for w in ("pre", "ctrl"):
            sc[(s, w)] = score(band[(s, w)])
            sh[(s, w)] = shape(band[(s, w)], allexp[(s, w)])

    gated = [s for s in both if sc[(s, "pre")][0] and sc[(s, "ctrl")][0]]
    fires_pre = [s for s in gated
                 if sc[(s, "pre")][1] >= SPIKE_MIN and sc[(s, "pre")][2] >= VOI_MIN]
    fires_ctrl = [s for s in gated
                  if sc[(s, "ctrl")][1] >= SPIKE_MIN and sc[(s, "ctrl")][2] >= VOI_MIN]
    print(f"panel_full.csv   {len(both)} names with both windows, "
          f"{len(gated)} gated in both")
    print(f"  fires: pre {len(fires_pre)}  ctrl {len(fires_ctrl)}\n")

    # ---------------- TEST 1 ----------------
    print("TEST 1  SHAPE of the sessions 1-3 band volume (medians)")
    print("  prediction: insider = FEWER expiries, FEWER strikes, HIGHER")
    print("  concentration, mid-curve DTE, moneyness 1.05-1.20\n")

    for pop, name in ((gated, "ALL GATED WINDOWS"), (fires_pre, "FIRING WINDOWS ONLY")):
        p = [sh[(s, "pre")] for s in pop if sh[(s, "pre")]]
        c = [sh[(s, "ctrl")] for s in pop if sh[(s, "ctrl")]]
        print(f"  {name}   (n={len(pop)} names)")
        print(f"  {'metric':<22}{'pre':>10}{'ctrl':>10}{'n_pre':>7}{'n_ctl':>7}")
        print("  " + "-" * 58)
        for key, lab, f in (
                ("n_exp", "distinct expiries", "{:.1f}"),
                ("exp_top", "share on top expiry", "{:.0%}"),
                ("vw_dte", "vol-wtd DTE", "{:.0f}"),
                ("exp_rank", "rank of top expiry", "{:.1f}"),
                ("n_k", "distinct strikes", "{:.1f}"),
                ("k_top", "share on top strike", "{:.0%}"),
                ("vw_mny", "vol-wtd moneyness", "{:.3f}")):
            cmp(lab, [x[key] for x in p if x[key] is not None],
                [x[key] for x in c if x[key] is not None], f)
        print()

    # paired: does each name's own pre window differ from its own control?
    print("  PAIRED, same name against itself (sign test, chance = half)")
    for key, lab in (("n_exp", "fewer expiries pre"),
                     ("exp_top", "more concentrated in expiry pre"),
                     ("vw_dte", "longer-dated pre"),
                     ("n_k", "fewer strikes pre"),
                     ("k_top", "more concentrated in strike pre"),
                     ("vw_mny", "lower moneyness pre")):
        pairs = [(sh[(s, "pre")][key], sh[(s, "ctrl")][key]) for s in gated
                 if sh[(s, "pre")] and sh[(s, "ctrl")]
                 and sh[(s, "pre")][key] is not None
                 and sh[(s, "ctrl")][key] is not None]
        if not pairs:
            continue
        flip = key in ("n_exp", "n_k", "vw_mny")   # prediction is pre < ctrl
        w = sum(1 for a, b in pairs if (a < b if flip else a > b))
        print(f"    {lab:<34}{w:>3} of {len(pairs)}   "
              f"({len(pairs)/2:.0f} is chance)")

    # ---------------- TEST 2 ----------------
    print("\n\nTEST 2  WEEKDAY of the band volume, sessions 1-20")
    print("  control is 364 days back = 52 weeks, so weekdays align exactly;")
    print("  any difference is not a calendar artifact.\n")

    tot = {w: defaultdict(float) for w in ("pre", "ctrl")}
    peak = {w: defaultdict(int) for w in ("pre", "ctrl")}
    for s in gated:
        for w in ("pre", "ctrl"):
            bs = band[(s, w)]
            daily = defaultdict(float)
            for sess in range(1, 21):
                for dte, k, mny, vol, oi, d in bs.get(sess, []):
                    if vol > 0:
                        daily[d] += vol
            if not daily:
                continue
            tw = sum(daily.values())
            for d, v in daily.items():
                wd = iso(d).weekday()
                if wd < 5:
                    tot[w][wd] += v / tw      # normalise per name, so one
                                              # huge name cannot carry it
            pk = max(daily, key=daily.get)
            if iso(pk).weekday() < 5:
                peak[w][iso(pk).weekday()] += 1

    print(f"  {'':<22}" + "".join(f"{d:>9}" for d in WD))
    for lab, src in (("share of volume pre", tot["pre"]),
                     ("share of volume ctrl", tot["ctrl"])):
        n = sum(src.values())
        print(f"  {lab:<22}" + "".join(
            f"{src.get(i,0)/n:>8.0%} " for i in range(5)))
    print()
    for lab, src in (("peak day lands pre", peak["pre"]),
                     ("peak day lands ctrl", peak["ctrl"])):
        n = sum(src.values()) or 1
        print(f"  {lab:<22}" + "".join(
            f"{src.get(i,0)/n:>8.0%} " for i in range(5)))
    print(f"  {'(counts pre)':<22}" + "".join(
        f"{peak['pre'].get(i,0):>8} " for i in range(5)))

    wd0 = defaultdict(int)
    for s in gated:
        wd0[iso(ev[s]).weekday()] += 1
    n = sum(wd0.values()) or 1
    print(f"\n  {'announcement weekday':<22}" + "".join(
        f"{wd0.get(i,0)/n:>8.0%} " for i in range(5)))
    print(f"  {'(counts)':<22}" + "".join(f"{wd0.get(i,0):>8} " for i in range(5)))


if __name__ == "__main__":
    main()
