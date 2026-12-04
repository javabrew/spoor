"""Replay the CURRENT screen against every real event window. Why did it miss?

gap_audit.py answers this for the last nine sessions, where only 26 of 157 gaps
carry a filing. panel_mine.csv holds 693 windows that are events BY
CONSTRUCTION - each is a dated corporate event with 20 sessions of option tape
before it - so it is the right sample for "how many real events would the
screen have seen, and what stopped it".

The screen replayed here is scan2.py as it stands after 2026-10-27:
  PATH A  voi >= 0.5, needing gate ok (>= 8 active sessions, >= 1,000 band
          contracts) and >= 1,000 band open interest. A ratio's preconditions.
  PATH B  blatant: >= $25,000 in one contract-day at moneyness >= 1.12 inside
          the last 3 sessions, volume >= 2x PRIOR open interest - or any
          volume if that open interest was zero. No gate.

Earnings windows are INCLUDED. mb34 separates them (LR 1.81) as well as
non-earnings ones (1.87), so excluding them was never evidence-based.

WHAT THIS CANNOT SEE: the false-positive side. Every window here is an event,
so it measures RECALL and the reason for each miss - nothing about how often
the same rules fire on nothing. The FAKE windows carry that and are scored
separately.

A second caveat that matters for the payoff column: panel_mine's strike grid
spans 0.92-1.40 of the spot BEFORE the anchor, so a contract that only became
interesting after a large move may be absent. Payoffs are a floor.

Writes event_miss.csv.

Usage:  python3.12 study/spoor/event_miss.py
"""
import csv
import pathlib
from collections import defaultdict

H = pathlib.Path(__file__).parent
SIG_N, MIN_SESS, MIN_VOL = 3, 8, 1000
VOI_MIN, MIN_OI = 0.5, 1000
BLATANT_MIN, BLATANT_VOI, SIG_MNY = 25_000, 2, 1.12


def main():
    # window -> contract -> sessions_before -> (vol, oi, close, mny, spot)
    win = defaultdict(lambda: defaultdict(dict))
    items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                o = float(r["open_interest"] or 0)
                c = float(r["close"])
                m = float(r["moneyness"])
                sp = float(r["spot"])
                s = int(r["sessions_before"])
                d = float(r["dte"])
            except (TypeError, ValueError):
                continue
            if d < 7 or not (0 <= s <= 20):
                continue
            k = (r["group"], r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            win[k][r["contract"]][s] = (v, o, c, m, sp)

    rows = []
    for k, cons in win.items():
        if k[0] != "POS":
            continue
        bandv, maxoi = defaultdict(float), 0.0
        for con, by in cons.items():
            for s, (v, o, c, m, sp) in by.items():
                if s < 1 or v <= 0:
                    continue
                if 1.00 <= m < 1.30 and c > 0:
                    bandv[s] += v
                    maxoi = max(maxoi, o)
        tot = sum(bandv.values())
        act = len(bandv)
        sg = sum(v for s, v in bandv.items() if s <= SIG_N)
        voi = sg / maxoi if maxoi > 0 else 0.0
        gate = ("ok" if (act >= MIN_SESS and tot >= MIN_VOL)
                else (f"thin({act})" if act < MIN_SESS else f"quiet({tot:.0f})"))
        blat, blat_con = 0.0, ""
        for con, by in cons.items():
            ss = sorted(by)                       # ascending = closer to event
            for i, s in enumerate(ss):
                if s < 1 or s > SIG_N:
                    continue
                v, o, c, m, sp = by[s]
                if m < SIG_MNY or v <= 0 or c <= 0:
                    continue
                older = [x for x in ss if x > s]
                poi = by[older[0]][1] if older else 0.0
                if poi >= 1 and v / poi < BLATANT_VOI:
                    continue
                if v * c * 100 > blat:
                    blat, blat_con = v * c * 100, con
        voi_p = gate == "ok" and voi >= VOI_MIN and maxoi >= MIN_OI
        blat_p = blat >= BLATANT_MIN
        if voi_p and blat_p:
            why = "FIRED voi+blatant"
        elif voi_p:
            why = "FIRED voi"
        elif blat_p:
            why = "FIRED blatant"
        elif gate != "ok":
            why = f"gate {gate}"
        elif maxoi < MIN_OI:
            why = f"band OI {maxoi:.0f}"
        else:
            why = f"voi {voi:.2f}"
        # payoff: best in-band call, entry at session 1, exit at the anchor
        bx, bc = 0.0, ""
        for con, by in cons.items():
            a, z = by.get(1), by.get(0)
            if not a or not z or a[2] <= 0.02:
                continue
            if not (1.00 <= a[3] < 1.40):
                continue
            if z[2] / a[2] > bx:
                bx, bc = z[2] / a[2], con
        it = str(items.get(k, ""))
        rows.append(dict(sym=k[1], anchor=k[2],
                         kind=("earnings" if "2.02" in it else
                               "merger" if "merger" in it else "other"),
                         fires=voi_p or blat_p, why=why, gate=gate,
                         voi=round(voi, 2), band_vol=round(tot),
                         act_sess=act, band_oi=round(maxoi),
                         blatant=round(blat), best_x=round(bx, 2),
                         best_contract=bc))
    rows.sort(key=lambda z: -z["best_x"])
    with (H / "event_miss.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    hit = sum(1 for r in rows if r["fires"])
    print(f"  {len(rows)} real event windows, {hit} fired = {hit/len(rows):.0%} recall"
          f"   -> event_miss.csv")
    return rows


if __name__ == "__main__":
    main()
