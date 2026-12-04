"""Does HOURLY resolution separate one informed decision from a crowd?

The question (user, 2026-10-28): *"I am thinking if we monitor live say every
2 hour we may just observe the informed party acivity"*.

Daily bars cannot tell 1,031 contracts bought in one decision from 400 retail
tickets summing to 1,031. Hourly bars can. That is the only thing intraday
resolution buys at 5-10 sessions of lead - firing at 11:00 instead of 16:00 is
worth nothing when the position needs a week to build. So this is a PHASE 2
instrument and it is scored as one.

Tested on panel_intraday.csv, 51,580 hourly bars already on disk, so no live
accumulation is risked before the feature is known to work.

Features, all computed over bars at moneyness >= SIG_MNY and dte >= 7:

  MAXHR    biggest hour's share of its contract-day's volume. CONFOUNDED with
           sparsity: a contract trading in one hour scores 1.0 trivially. Guarded
           by MIN_DAY_VOL, and N_HOURS is reported alongside to expose it.
  BIGHR    dollars in the single biggest hour. Absolute, so NOT confounded.
  LATE     share of volume in the last 2.5 hours (18:00-20:00 UTC). Block flow
           is supposed to land late, retail at the open.
  PAIDUP   volume-weighted share of volume in bars that CLOSED ABOVE THEIR OPEN.
           Someone lifting offers through the hour, not resting a bid.
  HRCONC   Herfindahl of volume across HOUR-OF-DAY for the busiest contract.
           High = the same hour every day = a working order or a VWAP algo.
  N_HOURS  distinct active hours. The sparsity control, not a signal.

Scored the way everything else in Spoor is: POS restricted to a 10%+ gap,
liquidity-controlled to names appearing in BOTH groups, LR at a fire rate
matched on the controls, AUC, and a bootstrap clustered BY NAME because windows
on one name share an outcome.

WHAT THIS CANNOT SEE
  - SAMPLE SIZE. DXFeed keeps ~9 months of hourly option candles, so the panel
    is bounded to anchors from 2026-01 and the name-level liquidity control cuts
    it to ~40 events vs ~40 controls over ~40 NAMES. That can only detect an AUC
    of roughly 0.65 or better. A null here is NOT a kill - it is "invisible at
    this power". Re-collected 2026-10-28: sessions_before 0-17, so lead 10 IS
    now testable, which it was not before.
  - FILL LOCATION. (price-bid)/(ask-bid) needs TimeAndSale + Quote, which DXFeed
    serves live only. PAIDUP is the nearest thing a candle can carry.
  - OPEN INTEREST. OCC publishes overnight, so no intraday feature can refresh
    the standing position that makes a print blatant.
  - PHANTOM BARS. A candle returns for ANY symbol; only non-null volume proves a
    trade. Bars with volume <= 0 are dropped.

Usage:  python3.12 study/spoor/intraday_test.py [lead]
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict

import numpy as np

H = pathlib.Path(__file__).parent
D = H / "data"
SIG_MNY, MIN_GAP, MIN_DTE = 1.12, 0.10, 7
MIN_DAY_VOL = 50        # a contract-day must trade this much to score MAXHR
LATE_HOURS = {"18", "19", "20"}
N_BOOT = 2000


def load():
    """join the hourly bars onto panel_mine for moneyness and sessions_before"""
    meta = {}
    for r in csv.DictReader((H / "panel_mine.csv").open()):
        try:
            m = float(r["moneyness"])
            dte = float(r["dte"])
            s = int(r["sessions_before"])
        except (TypeError, ValueError):
            continue
        meta[(r["group"], r["sym"], r["anchor"], r["contract"], r["date"])] = (m, dte, s)

    # window -> contract -> session -> list of (hour, volume, open, close)
    win = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for r in csv.DictReader((H / "panel_intraday.csv").open()):
        try:
            v = float(r["volume"] or 0)
            o = float(r["open"])
            c = float(r["close"])
        except (TypeError, ValueError):
            continue
        if v <= 0:                                  # phantom-bar guard
            continue
        k5 = (r["group"], r["sym"], r["anchor"], r["contract"], r["date"])
        mt = meta.get(k5)
        if mt is None:
            continue
        m, dte, s = mt
        if m < SIG_MNY or dte < MIN_DTE:
            continue
        hour = r["ts"][11:13]
        win[(r["group"], r["sym"], r["anchor"])][r["contract"]][s].append(
            (hour, v, o, c))
    return win


def feats(cons, lead):
    """one feature vector per window, over bars at sessions_before >= lead"""
    best_share, big_usd, late_v, up_v, tot_v, hours = 0.0, 0.0, 0.0, 0.0, 0.0, set()
    per_con_vol, per_con_hours = defaultdict(float), defaultdict(lambda: defaultdict(float))
    for con, bys in cons.items():
        for s, bars in bys.items():
            if s < lead:
                continue
            day = sum(b[1] for b in bars)
            if day <= 0:
                continue
            tot_v += day
            per_con_vol[con] += day
            by_hour = defaultdict(float)
            for hour, v, o, c in bars:
                by_hour[hour] += v
                hours.add(hour)
                per_con_hours[con][hour] += v
                if hour in LATE_HOURS:
                    late_v += v
                if c > o:
                    up_v += v
                big_usd = max(big_usd, v * c * 100)
            if day >= MIN_DAY_VOL:
                best_share = max(best_share, max(by_hour.values()) / day)
    if tot_v <= 0:
        return None
    dom = max(per_con_vol, key=per_con_vol.get)
    dh = per_con_hours[dom]
    dt = sum(dh.values())
    hrconc = sum((v / dt) ** 2 for v in dh.values()) if dt > 0 else 0.0
    return dict(MAXHR=best_share, BIGHR=big_usd, LATE=late_v / tot_v,
                PAIDUP=up_v / tot_v, HRCONC=hrconc, N_HOURS=float(len(hours)),
                _tot=tot_v)


def score(P, F, fp, ff, names, key, rng, fpr=0.20):
    xp = np.array([d[key] for d in fp], float)
    xf = np.array([d[key] for d in ff], float)
    t = np.quantile(xf, 1 - fpr)
    rec, far = (xp >= t).mean(), (xf >= t).mean()
    lr = rec / far if far > 0 else float("nan")
    # AUC, with ties at 0.5
    auc = (np.mean((xp[:, None] > xf[None, :])) +
           0.5 * np.mean((xp[:, None] == xf[None, :])))
    byn = defaultdict(lambda: ([], []))
    for k, d in zip(P, fp):
        byn[k[1]][0].append(d[key])
    for k, d in zip(F, ff):
        byn[k[1]][1].append(d[key])
    bl, ba = [], []
    for _ in range(N_BOOT):
        pick = rng.choice(names, len(names), replace=True)
        a = np.array([x for s in pick for x in byn[s][0]], float)
        b = np.array([x for s in pick for x in byn[s][1]], float)
        if len(a) < 15 or len(b) < 15:
            continue
        tt = np.quantile(b, 1 - fpr)
        f_ = (b >= tt).mean()
        if f_ > 0:
            bl.append((a >= tt).mean() / f_)
        ba.append(np.mean(a[:, None] > b[None, :]) +
                  0.5 * np.mean(a[:, None] == b[None, :]))
    llo, lhi = np.percentile(bl, [2.5, 97.5]) if bl else (np.nan, np.nan)
    alo, ahi = np.percentile(ba, [2.5, 97.5]) if ba else (np.nan, np.nan)
    return dict(key=key, pos=np.median(xp), fak=np.median(xf), lr=lr,
                llo=llo, lhi=lhi, auc=auc, alo=alo, ahi=ahi, rec=rec, far=far)


def main():
    lead = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        if r.get("gap"):
            gap[(r["sym"], r["date"])] = float(r["gap"])

    win = load()
    P = [k for k in win if k[0] == "POS" and gap.get((k[1], k[2]), 0) >= MIN_GAP]
    F = [k for k in win if k[0] == "FAKE"]
    both = {k[1] for k in P} & {k[1] for k in F}
    P = [k for k in P if k[1] in both]
    F = [k for k in F if k[1] in both]
    fp = [(k, feats(win[k], lead)) for k in P]
    ff = [(k, feats(win[k], lead)) for k in F]
    P = [k for k, d in fp if d]
    F = [k for k, d in ff if d]
    fp = [d for _, d in fp if d]
    ff = [d for _, d in ff if d]
    names = sorted({k[1] for k in P + F})
    print(f"\n  LEAD {lead}  (bars at sessions_before >= {lead})")
    print(f"  {len(P)} events with a {MIN_GAP:.0%}+ gap, {len(F)} controls, "
          f"{len(names)} names, liquidity-controlled")
    if len(P) < 15 or len(F) < 15:
        print("  SAMPLE TOO SMALL to score. stopping.")
        return
    print(f"  median window volume: POS {np.median([d['_tot'] for d in fp]):.0f} "
          f"vs FAKE {np.median([d['_tot'] for d in ff]):.0f}\n")
    rng = np.random.default_rng(2810)
    print(f"  {'feature':<10}{'POS med':>10}{'FAKE med':>10}{'LR@20%':>8}"
          f"{'LR 95% CI':>18}{'AUC':>7}{'AUC 95% CI':>18}")
    print("  " + "-" * 81)
    for key in ("MAXHR", "BIGHR", "LATE", "PAIDUP", "HRCONC", "N_HOURS"):
        r = score(P, F, fp, ff, names, key, rng)
        live = "  <-" if r["llo"] > 1.0 and r["alo"] > 0.50 else ""
        print(f"  {key:<10}{r['pos']:>10.2f}{r['fak']:>10.2f}{r['lr']:>8.2f}"
              f"{f'[{r[chr(108)+chr(108)+chr(111)]:.2f}, {r[chr(108)+chr(104)+chr(105)]:.2f}]':>18}"
              f"{r['auc']:>7.3f}"
              f"{f'[{r[chr(97)+chr(108)+chr(111)]:.3f}, {r[chr(97)+chr(104)+chr(105)]:.3f}]':>18}{live}")
    print("\n  A feature earns a <- only if BOTH its LR interval clears 1.0 and "
          "its AUC interval clears 0.50.")


if __name__ == "__main__":
    main()
