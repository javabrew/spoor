"""Every recent gap, replayed through the fixed screen. Did we see it, and why not?

The KNSA post-mortem done at scale. For each up-gap in the replayable window,
the screen is re-run exactly as it stands AFTER the 2026-10-27 fixes - blatant
bypasses the gate, price cap is 3% of spot not a flat $2.00 - as of the session
BEFORE the gap. Then: what would the best in-band call have paid.

Entry is the signal-day CLOSE and exit the gap-day close. That is optimistic on
both ends: live you would buy the next session, and you would not know which
contract to pick. Read the X column as a ceiling, not an expectation.

Earnings are INCLUDED. They were excluded from phase 2 on the assumption that a
scheduled event cannot carry informed flow; measured on 2026-10-27, mb34
separates earnings windows (LR 1.81) as well as non-earnings ones (1.87), so
the exclusion was never evidence-based.

The window is bounded by live_panel.csv, which holds 29 sessions. A 20-session
baseline means scans can only be replayed from session 20 onward - about nine
dates. This is a snapshot, not a backtest.

Writes gap_audit.csv.

Usage:  python3.12 study/spoor/gap_audit.py [min_gap]
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
MIN_GAP = float(sys.argv[1]) if len(sys.argv) > 1 else 0.08
SIG_N, BASE_N, MIN_SESS, MIN_VOL = 3, 17, 8, 1000
SIG_MNY = 1.12   # price cap removed 2026-10-27
VOI_MIN, MIN_OI = 0.5, 1000
BLATANT_MIN, BLATANT_VOI = 25_000, 2
MATERIAL = {"1.01", "2.01", "8.01"}


def main():
    eq = json.loads((D / "equity_daily.json").read_text())
    fil = json.loads((D / "filings.json").read_text())
    uni = set(json.loads((H / "universe_optionable.json").read_text()))

    def ser(s):
        return {k: (v[0] if isinstance(v, list) else v)
                for k, v in (eq.get(s) or {}).items()
                if (v[0] if isinstance(v, list) else v) and len(k) == 10}

    # option tape, by name
    tape = defaultdict(lambda: defaultdict(dict))
    with (H / "live_panel.csv").open() as f:
        for r in csv.DictReader(f):
            try:
                v = float(r["volume"] or 0)
                o = float(r["open_interest"] or 0)
                c = float(r["close"])
                m = float(r["moneyness"])
                sp = float(r["spot"])
            except (TypeError, ValueError):
                continue
            tape[r["sym"]][r["contract"]][r["date"]] = (v, o, c, m, sp)
    sess = sorted({d for by in tape.values() for b in by.values() for d in b})
    replay = set(sess[20:])

    def label(sym, d):
        """what the filings say happened on the gap date"""
        lo = (date(*map(int, d.split("-"))) - timedelta(days=1)).isoformat()
        hi = (date(*map(int, d.split("-"))) + timedelta(days=1)).isoformat()
        kinds = set()
        for f_ in fil.get(sym, []):
            if len(f_) < 3 or not f_[2] or not (lo <= f_[2] <= hi):
                continue
            its = {x.strip() for x in str(f_[1] or "").split(",")}
            if "2.02" in its:
                kinds.add("earnings")
            if its & MATERIAL:
                kinds.add("8-K material")
            if str(f_[0]).strip() in ("425", "SC 14D9", "DEFM14A", "PREM14A"):
                kinds.add("merger")
        return "+".join(sorted(kinds)) or "no filing"

    def replay_scan(sym, scan_date):
        """scan2 as it stands after the 2026-10-27 fixes"""
        by = tape.get(sym) or {}
        if not by:
            return None
        i = sess.index(scan_date)
        win = sess[max(0, i - 19):i + 1]
        sig = set(win[-SIG_N:])
        bandv, maxoi = defaultdict(float), 0.0
        for con, b in by.items():
            for dd in win:
                if dd not in b:
                    continue
                v, o, c, m, sp = b[dd]
                if v <= 0 or sp <= 0:
                    continue
                if 1.00 <= m < 1.30 and c > 0:
                    bandv[dd] += v
                    maxoi = max(maxoi, o)
        tot = sum(bandv.values())
        act = len(bandv)
        sg = sum(v for dd, v in bandv.items() if dd in sig)
        voi = sg / maxoi if maxoi > 0 else 0.0
        gate = ("ok" if (act >= MIN_SESS and tot >= MIN_VOL)
                else (f"thin({act})" if act < MIN_SESS else f"quiet({tot:.0f})"))
        blat = 0.0
        for con, b in by.items():
            ds = sorted(b)
            for j, dd in enumerate(ds):
                if dd not in sig or j == 0:
                    continue
                v, o, c, m, sp = b[dd]
                poi = b[ds[j - 1]][1]
                if m < SIG_MNY or v <= 0:
                    continue
                # zero prior OI qualifies: v/0 is infinite, not disqualifying
                if poi < 1 or v / poi >= BLATANT_VOI:
                    blat = max(blat, v * c * 100)
        voi_path = gate == "ok" and voi >= VOI_MIN and maxoi >= MIN_OI
        blat_path = blat >= BLATANT_MIN
        if voi_path and blat_path:
            why = "voi+blatant"
        elif voi_path:
            why = "voi"
        elif blat_path:
            why = "blatant"
        elif gate != "ok":
            why = f"GATE {gate}"
        elif maxoi < MIN_OI:
            why = f"band OI {maxoi:.0f} < {MIN_OI}"
        else:
            why = f"voi {voi:.2f} < {VOI_MIN}"
        return dict(fires=voi_path or blat_path, why=why, gate=gate,
                    voi=voi, blat=blat, band=tot, act=act)

    def best_call(sym, scan_date, gap_date):
        """best in-band call, signal close -> gap close"""
        by = tape.get(sym) or {}
        bx, bc = 0.0, ""
        for con, b in by.items():
            a = b.get(scan_date)
            z = b.get(gap_date)
            if not a or not z or a[2] <= 0.02:
                continue
            if not (1.00 <= a[3] < 1.40):
                continue
            x = z[2] / a[2]
            if x > bx:
                bx, bc = x, con
        return bx, bc

    rows = []
    for sym in sorted(uni):
        s = ser(sym)
        ks = sorted(s)
        for i in range(1, len(ks)):
            d, prev = ks[i], ks[i - 1]
            if d not in replay or prev not in replay and prev not in sess:
                continue
            if prev not in sess:
                continue
            g = s[d] / s[prev] - 1
            if g < MIN_GAP:
                continue
            r = replay_scan(sym, prev)
            if r is None:
                continue
            x, con = best_call(sym, prev, d)
            rows.append(dict(sym=sym, gap_date=d, scan_date=prev,
                             spot_before=round(s[prev], 2),
                             spot_after=round(s[d], 2), gap=round(g, 4),
                             event=label(sym, d), fires=r["fires"],
                             why=r["why"], gate=r["gate"],
                             voi=round(r["voi"], 2), blatant=round(r["blat"]),
                             band_vol=round(r["band"]), act_sess=r["act"],
                             best_x=round(x, 2), best_contract=con))
    rows.sort(key=lambda z: -z["gap"])
    cols = list(rows[0].keys())
    with (H / "gap_audit.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"  {len(rows)} gaps >= {MIN_GAP:.0%}, "
          f"{sess[20]} .. {sess[-1]}   -> gap_audit.csv")
    return rows


if __name__ == "__main__":
    main()
