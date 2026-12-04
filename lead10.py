"""10%+ gappers with an event. Would the screen have fired TEN DAYS EARLY?

Every recall figure produced before this one was measured at ONE session of
lead - the scan replayed on the session immediately before the gap. That is
not a trade: you cannot build a position overnight and the option has already
moved. The user: *"We need to enter 5-10 days before, who cares 1 day?"*

So this replays scan2 as it stands after the 2026-10-27 fixes at LEAD 10 -
signal window = sessions 10, 11, 12 before the event, baseline = 13 through
20 - and for every window that does NOT fire, says which test stopped it.

Sample: panel_mine.csv POS windows whose event carried a gap of 10%+. These
are events BY CONSTRUCTION, each with a dated corporate event and 20 sessions
of option tape before it.

WHAT THIS CANNOT SEE: the false-positive side. Every window here is an event,
so it measures RECALL and the reason for each miss, nothing about how often
the same rules fire on nothing.

Writes lead10.csv.

Usage:  python3.12 study/spoor/lead10.py [lead] [min_gap]
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
D = H / "data"
LEAD = int(sys.argv[1]) if len(sys.argv) > 1 else 10
MIN_GAP = float(sys.argv[2]) if len(sys.argv) > 2 else 0.10
SIG_N, MIN_SESS, MIN_VOL = 3, 8, 1000
VOI_MIN, MIN_OI = 0.5, 1000
BLATANT_MIN, BLATANT_VOI, SIG_MNY = 25_000, 2, 1.12


def main():
    gap = {}
    for r in json.loads((D / "events_any.json").read_text()):
        g = r.get("gap")
        if g:
            gap[(r["sym"], r["date"])] = float(g)
    try:
        for s, v in json.loads((H / "events_tradeable.json").read_text()).items():
            gap.setdefault((s, v["date"]), float(v.get("gap") or 0.30))
    except Exception:
        pass

    win = defaultdict(lambda: defaultdict(dict))
    items = {}
    with (H / "panel_mine.csv").open() as f:
        for r in csv.DictReader(f):
            if r["group"] != "POS":
                continue
            try:
                v = float(r["volume"] or 0)
                o = float(r["open_interest"] or 0)
                c = float(r["close"])
                m = float(r["moneyness"])
                sp = float(r["spot"])
                s = int(r["sessions_before"])
                dt = float(r["dte"])
            except (TypeError, ValueError):
                continue
            if dt < 7 or not (0 <= s <= 20):
                continue
            k = (r["sym"], r["anchor"])
            items[k] = r.get("items", "")
            win[k][r["contract"]][s] = (v, o, c, m, sp)

    rows = []
    for k, cons in win.items():
        g = gap.get(k)
        if g is None or g < MIN_GAP:
            continue
        sig = set(range(LEAD, LEAD + SIG_N))
        bandv, maxoi = defaultdict(float), 0.0
        for con, by in cons.items():
            for s, (v, o, c, m, sp) in by.items():
                if s < LEAD or v <= 0:
                    continue
                if 1.00 <= m < 1.30 and c > 0:
                    bandv[s] += v
                    maxoi = max(maxoi, o)
        tot = sum(bandv.values())
        act = len(bandv)
        sg = sum(v for s, v in bandv.items() if s in sig)
        voi = sg / maxoi if maxoi > 0 else 0.0
        blat, bcon = 0.0, ""
        for con, by in cons.items():
            ss = sorted(by)
            for s in ss:
                if s not in sig:
                    continue
                v, o, c, m, sp = by[s]
                if m < SIG_MNY or v <= 0 or c <= 0:
                    continue
                older = [x for x in ss if x > s]
                poi = by[older[0]][1] if older else 0.0
                if poi >= 1 and v / poi < BLATANT_VOI:
                    continue
                if v * c * 100 > blat:
                    blat, bcon = v * c * 100, con
        gate_ok = act >= MIN_SESS and tot >= MIN_VOL
        voi_p = gate_ok and voi >= VOI_MIN and maxoi >= MIN_OI
        blat_p = blat >= BLATANT_MIN
        # WHY, in the order the screen applies them
        if voi_p and blat_p:
            why = "FIRED both"
        elif voi_p:
            why = "FIRED voi"
        elif blat_p:
            why = "FIRED blatant"
        elif act < MIN_SESS:
            why = f"no baseline: {act}/8 active sessions"
        elif tot < MIN_VOL:
            why = f"too quiet: {tot:.0f}/1000 band contracts"
        elif maxoi < MIN_OI:
            why = f"thin OI: {maxoi:.0f}/1000 band open interest"
        elif blat > 0:
            why = f"voi {voi:.2f} + biggest print only ${blat:,.0f}"
        else:
            why = f"voi {voi:.2f} and no qualifying print at all"
        sp0 = next((by[s][4] for by in cons.values()
                    for s in (LEAD,) if s in by), 0.0)
        rows.append(dict(sym=k[0], anchor=k[1], gap=round(g, 3),
                         kind=("earnings" if "2.02" in str(items.get(k, ""))
                               else "merger" if "merger" in str(items.get(k, ""))
                               else "other"),
                         fires=voi_p or blat_p, why=why,
                         spot_at_lead=round(sp0, 2),
                         act_sess=act, band_vol=round(tot),
                         band_oi=round(maxoi), voi=round(voi, 2),
                         blatant=round(blat), blat_contract=bcon))
    rows.sort(key=lambda z: -z["gap"])
    with (H / "lead10.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    hit = sum(1 for r in rows if r["fires"])
    print(f"  {len(rows)} events with a {MIN_GAP:.0%}+ gap, replayed at LEAD {LEAD}")
    print(f"  fired: {hit} = {hit/len(rows):.0%}   -> lead10.csv")
    return rows


if __name__ == "__main__":
    main()
