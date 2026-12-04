"""What does the gate throw away, and is it the small names?

123 verified events -> 71 with both windows -> 47 passing the gate.  That is a
62% loss BEFORE any signal test runs.  If the loss is size-correlated then
every "at chance" result today was measured on the half of the sample where the
signal should be weakest.

Three separate losses, measured separately because the fixes differ:

  COLLECTION  no listed option chain, no strike convention, no candles.
              A microcap with no chain cannot be scanned at all - that is a
              universe problem, not a threshold problem.
  WINDOW      data in one window but not the other, so no paired test.
  GATE        >= 8 active sessions and >= 100 contracts in the trailing 20 on
              the cheap near-money band.  This one is a free parameter.

Then the question that matters: does RELAXING the gate raise or lower the
likelihood ratio, and how many more events come in?

Usage:  python3.12 study/spoor/gate_audit.py
"""
import csv
import json
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_LO, BASE_HI = 3, 4, 20
SPIKE_MIN, VOI_MIN = 3.0, 0.5


def load():
    vol = defaultdict(lambda: defaultdict(float))
    oi = defaultdict(lambda: defaultdict(float))
    spot, anyrow = {}, defaultdict(set)
    with (H / "panel_full.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); p = float(r["close"] or 0)
                v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
                sp = float(r["spot"] or 0)
            except (TypeError, ValueError):
                continue
            anyrow[r["sym"]].add(r["window"])
            if 1 <= s <= 20 and sp > 0:
                spot.setdefault((r["sym"], r["window"]), {})[s] = sp
            if not (1 <= s <= 20) or d <= 0:
                continue
            if not (MNY_LO <= m < MNY_HI) or p <= 0 or p > PX_MAX:
                continue
            k = (r["sym"], r["window"])
            vol[k][s] += v
            oi[k][s] = max(oi[k][s], o)
    return vol, oi, spot, anyrow


def score(byday, byoi):
    act = [s for s in range(1, 21) if byday.get(s, 0.0) > 0]
    tot = sum(byday.get(s, 0.0) for s in range(1, 21))
    sig = [byday.get(s, 0.0) for s in range(1, SIG_N + 1)]
    base = [byday.get(s, 0.0) for s in range(BASE_LO, BASE_HI + 1)]
    b = st.mean(base) if base else 0.0
    sp = (st.mean(sig) / b) if b > 0 else (float("inf") if sum(sig) > 0 else 0.0)
    pk = max([byoi.get(s, 0.0) for s in range(1, 21)], default=0.0)
    voi = (sum(sig) / pk) if pk > 0 else 0.0
    return len(act), tot, sp, voi


def main():
    ev = json.loads((H / "events_final.json").read_text())
    vol, oi, spot, anyrow = load()

    # ---- the three losses ----
    have_both = [s for s in ev if "pre" in anyrow.get(s, ()) and "ctrl" in anyrow.get(s, ())]
    have_one = [s for s in ev if anyrow.get(s) and s not in have_both]
    have_none = [s for s in ev if not anyrow.get(s)]
    print(f"VERIFIED EVENTS                {len(ev)}")
    print(f"  no panel data at all         {len(have_none):>4}  "
          f"(no chain / no convention / no candles)")
    print(f"  one window only              {len(have_one):>4}")
    print(f"  both windows                 {len(have_both):>4}")

    rows = []
    for s in have_both:
        a = score(vol[(s, "pre")], oi[(s, "pre")])
        c = score(vol[(s, "ctrl")], oi[(s, "ctrl")])
        px = st.median(list(spot.get((s, "pre"), {1: 0}).values())) or 0
        rows.append((s, px, ev[s].get("gap", 0), a, c))
    gated = [r for r in rows if r[3][0] >= 8 and r[3][1] >= 100
             and r[4][0] >= 8 and r[4][1] >= 100]
    print(f"  ... of which pass the gate   {len(gated):>4}"
          f"   -> {len(gated)/len(ev):.0%} of all events survive to be tested")

    # ---- is the loss size-correlated? ----
    print("\n\nIS THE LOSS SIZE-CORRELATED?  bucketed by pre-announcement price")
    print(f"  {'price band':<14}{'events':>8}{'no data':>9}{'both wins':>11}"
          f"{'gated':>8}{'gate pass %':>13}{'median gap':>12}")
    print("  " + "-" * 76)
    # price for ALL events, including uncollected, from the px files
    px_all = {}
    for fn in ("ma_px_big.json", "px_v2.json", "hist_big.json"):
        p = H / "data" / fn
        if not p.exists():
            continue
        for sym, ser in json.loads(p.read_text()).items():
            if sym in ev and sym not in px_all:
                d = dict(ser) if isinstance(ser, list) else ser
                pre = [v for k, v in sorted(d.items()) if k <= ev[sym]["date"]]
                if pre:
                    px_all[sym] = pre[-1]
    bands = [(0, 10), (10, 25), (25, 50), (50, 100), (100, 10_000)]
    gset, bset = {r[0] for r in gated}, set(have_both)
    for lo, hi in bands:
        grp = [s for s in ev if lo <= px_all.get(s, -1) < hi]
        if not grp:
            continue
        nod = sum(1 for s in grp if not anyrow.get(s))
        bw = sum(1 for s in grp if s in bset)
        g = sum(1 for s in grp if s in gset)
        gaps = [ev[s].get("gap", 0) for s in grp if ev[s].get("gap")]
        print(f"  ${lo}-{hi if hi < 9999 else '+':<10}{len(grp):>8}{nod:>9}{bw:>11}"
              f"{g:>8}{g/len(grp):>12.0%}"
              f"{(st.median(gaps) if gaps else 0):>12.1%}")
    miss = [s for s in ev if s not in px_all]
    print(f"  {'no price':<14}{len(miss):>8}")

    # ---- does relaxing the gate help? ----
    print("\n\nGATE SWEEP  does relaxing it raise the likelihood ratio?")
    print(f"  {'min_sess':>9}{'min_vol':>9}{'names':>8}{'pre fired':>11}{'sens':>8}"
          f"{'ctl fired':>11}{'FPR':>8}{'LR':>7}{'events kept':>13}")
    print("  " + "-" * 84)
    for ms, mv in ((8, 100), (6, 100), (6, 50), (4, 50), (4, 25), (2, 25), (0, 0)):
        keep = [r for r in rows if r[3][0] >= ms and r[3][1] >= mv
                and r[4][0] >= ms and r[4][1] >= mv]
        if len(keep) < 10:
            continue
        pf = sum(1 for r in keep if r[3][2] >= SPIKE_MIN and r[3][3] >= VOI_MIN)
        cf = sum(1 for r in keep if r[4][2] >= SPIKE_MIN and r[4][3] >= VOI_MIN)
        sens = pf / len(keep); fpr = cf / len(keep)
        lr = sens / fpr if fpr else float("nan")
        print(f"  {ms:>9}{mv:>9}{len(keep):>8}{pf:>11}{sens:>7.1%}"
              f"{cf:>11}{fpr:>7.1%}{lr:>7.2f}{len(keep)/len(ev):>12.0%}")

    # ---- do the gate-failing names fire differently? ----
    print("\n\nTHE DISCARDED HALF  names with data that FAIL the 8/100 gate")
    out = [r for r in rows if r[0] not in gset]
    if out:
        pf = sum(1 for r in out if r[3][2] >= SPIKE_MIN and r[3][3] >= VOI_MIN)
        cf = sum(1 for r in out if r[4][2] >= SPIKE_MIN and r[4][3] >= VOI_MIN)
        print(f"  n={len(out)}   pre fired {pf} ({pf/len(out):.0%})   "
              f"ctrl fired {cf} ({cf/len(out):.0%})   "
              f"LR {(pf/cf if cf else float('nan')):.2f}")
        print(f"  median price ${st.median([r[1] for r in out if r[1]]):.2f}"
              f"   vs gated ${st.median([r[1] for r in gated if r[1]]):.2f}")
        print(f"  median band volume {st.median([r[3][1] for r in out]):.0f}"
              f"   vs gated {st.median([r[3][1] for r in gated]):.0f}")


if __name__ == "__main__":
    main()
