"""Positives vs fakes vs earnings: which properties of the option tape differ?

The user: "We need to collect positives and compare them with fakes. And find
the properties that differ." And: every material gap, not just M&A.

THREE GROUPS, and the third is what makes it a real test:

  POSITIVE   an UNSCHEDULED material event follows - a takeover, an FDA
             decision, a contract, a termination. Information existed that the
             public did not have, including the timing.
  FAKE       a control window with no event at the anchor. Fired anyway.
  EARNINGS   a scheduled release follows. Heavy option activity, but the DATE
             IS PUBLIC, so there is no timing edge and the flow is
             overwhelmingly legitimate positioning.

Earnings are deliberately NOT counted as positives. They are the benign-cause
control: a feature that separates POSITIVE from FAKE and also separates
EARNINGS from FAKE in the same direction is just measuring "something is coming"
and cannot help us discard. A feature that separates POSITIVE from BOTH is the
only kind worth having.

Ten features, fixed before looking, chosen for a mechanism rather than scanned.
Family-wise error at 10 features is real and is reported alongside.

Usage:  python3.12 study/spoor/compare_groups.py
"""
import csv
import math
import pathlib
import statistics as st
from collections import defaultdict

H = pathlib.Path(__file__).parent
MNY_LO, MNY_HI, PX_MAX = 1.00, 1.30, 2.00
SIG_N, BASE_N, SPIKE_MIN, VOI_MIN = 3, 7, 3.0, 0.5

SOURCES = [("panel_full.csv", "pre", "POSITIVE"),
           ("panel_nonma.csv", "pre", "POSITIVE"),
           ("panel_full.csv", "ctrl", "FAKE"),
           ("panel_nonma.csv", "ctrl", "FAKE"),
           ("panel_puts.csv", "ctrl", "FAKE"),
           ("panel_earn.csv", "pre", "EARNINGS")]


def load(panel, window):
    """(sym) -> rows, for sessions 1-20."""
    out = defaultdict(list)
    p = H / panel
    if not p.exists():
        return out
    with p.open() as f:
        for r in csv.DictReader(f):
            if window is not None and r.get("window") != window:
                continue
            try:
                s = int(r["sessions_before"]); d = int(r["dte"])
                m = float(r["moneyness"]); px = float(r["close"] or 0)
                v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
                k = float(r["strike"])
            except (TypeError, ValueError):
                continue
            if not (1 <= s <= 20) or d <= 0:
                continue
            out[r["sym"]].append((s, d, m, px, v, o, k, r["expiry"]))
    return out


def band(rows):
    return [t for t in rows if MNY_LO <= t[2] < MNY_HI and 0 < t[3] <= PX_MAX]


def did_fire(rows):
    b = band(rows)
    byday = defaultdict(float); byoi = defaultdict(float)
    for s, d, m, px, v, o, k, e in b:
        byday[s] += v
        byoi[s] = max(byoi[s], o)
    for s0 in range(1, 11):
        hist = list(range(s0, s0 + SIG_N + BASE_N))
        if hist[-1] > 20:
            continue
        sig = [byday.get(x, 0.0) for x in hist[:SIG_N]]
        base = [byday.get(x, 0.0) for x in hist[SIG_N:]]
        bm = st.mean(base) if base else 0.0
        sp = (st.mean(sig) / bm) if bm > 0 else (
            float("inf") if sum(sig) > 0 else 0.0)
        pk = max([byoi.get(x, 0.0) for x in hist], default=0.0)
        voi = (sum(sig) / pk) if pk > 0 else 0.0
        if sp >= SPIKE_MIN and voi >= VOI_MIN:
            return True, (sp if sp != float("inf") else 999.0), voi, s0
    return False, 0.0, 0.0, None


def features(rows, s0):
    """Tape properties over the 3 signal sessions ending at s0."""
    sig = [t for t in band(rows) if s0 <= t[0] < s0 + SIG_N and t[4] > 0]
    allr = [t for t in rows if s0 <= t[0] < s0 + SIG_N and t[4] > 0]
    if not sig:
        return None
    tv = sum(t[4] for t in sig)
    by_k, by_e = defaultdict(float), defaultdict(float)
    for s, d, m, px, v, o, k, e in sig:
        by_k[k] += v
        by_e[e] += v
    # OI build across the window, band only
    oi_lo = max([t[5] for t in band(rows) if t[0] >= s0 + SIG_N] or [0])
    oi_hi = max([t[5] for t in band(rows) if s0 <= t[0] < s0 + SIG_N] or [0])
    tot_all = sum(t[4] for t in allr) or 1.0
    return {
        "vw_moneyness": sum(t[2] * t[4] for t in sig) / tv,
        "vw_dte": sum(t[1] * t[4] for t in sig) / tv,
        "vw_price": sum(t[3] * t[4] for t in sig) / tv,
        "strike_conc": max(by_k.values()) / tv,
        "expiry_conc": max(by_e.values()) / tv,
        "n_contracts": float(len({(t[6], t[7]) for t in sig})),
        "oi_build": (oi_hi + 10) / (oi_lo + 10),
        "band_share": tv / tot_all,
        "log_volume": math.log10(tv + 1),
        "vol_per_contract": tv / max(len({(t[6], t[7]) for t in sig}), 1),
    }


def mwu_p(a, b):
    """Mann-Whitney U, normal approximation with tie correction."""
    n1, n2 = len(a), len(b)
    if n1 < 5 or n2 < 5:
        return float("nan")
    allv = sorted(a + b)
    rank = {}
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        r = (i + j) / 2 + 1
        rank[allv[i]] = r
        i = j + 1
    r1 = sum(rank[x] for x in a)
    u1 = r1 - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    if sd == 0:
        return float("nan")
    z = (u1 - mu) / sd
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def main():
    groups = defaultdict(list)
    for panel, window, lab in SOURCES:
        for sym, rows in load(panel, window).items():
            ok, sp, voi, s0 = did_fire(rows)
            if not ok:
                continue
            f = features(rows, s0)
            if f:
                f["spike3"] = min(sp, 999.0)
                f["voi"] = voi
                f["lead"] = float(s0)
                groups[lab].append((sym, f))

    P, F, E = groups["POSITIVE"], groups["FAKE"], groups["EARNINGS"]
    print(f"POSITIVE {len(P)}   FAKE {len(F)}   EARNINGS {len(E)}\n")
    keys = ["vw_moneyness", "vw_dte", "vw_price", "strike_conc", "expiry_conc",
            "n_contracts", "oi_build", "band_share", "log_volume",
            "vol_per_contract", "spike3", "voi", "lead"]
    print(f"  {'feature':<18}{'POS':>9}{'FAKE':>9}{'EARN':>9}"
          f"{'P vs F':>9}{'E vs F':>9}   verdict")
    print("  " + "-" * 82)
    hits = []
    for k in keys:
        pv = [d[k] for _, d in P if k in d]
        fv = [d[k] for _, d in F if k in d]
        evv = [d[k] for _, d in E if k in d]
        if len(pv) < 5 or len(fv) < 5:
            continue
        p_pf = mwu_p(pv, fv)
        p_ef = mwu_p(evv, fv) if len(evv) >= 5 else float("nan")
        mp, mf = st.median(pv), st.median(fv)
        me = st.median(evv) if evv else float("nan")
        # a feature is only useful if POSITIVE separates and EARNINGS does not
        # move the same way - otherwise it is just "something is coming"
        same_dir = (not math.isnan(p_ef) and p_ef < 0.10
                    and ((me > mf) == (mp > mf)))
        v = ""
        if p_pf < 0.05:
            v = "benign (earnings too)" if same_dir else "*** SEPARATES"
            if not same_dir:
                hits.append(k)
        elif p_pf < 0.15:
            v = "weak"
        print(f"  {k:<18}{mp:>9.3f}{mf:>9.3f}{me:>9.3f}"
              f"{p_pf:>9.3f}{p_ef:>9.3f}   {v}")
    print("\n  " + "-" * 82)
    print(f"  features tested {len(keys)}; P(>=1 false hit at p<0.05 by chance) "
          f"= {1-(0.95**len(keys)):.0%}")
    print(f"  survived (separate POS from FAKE, and NOT shared with earnings): "
          f"{len(hits)}  {hits if hits else '- none -'}")


if __name__ == "__main__":
    main()
