"""Did today's events pay, and could we have traded them?

attribute.py says WHERE each event was lost - gate, phase 1, phase 2, or never
scanned. It does not say whether the event was worth catching. Most are not:
on 2026-10-26, 14 events produced 3 up-moves, two of which had ZERO option
volume and so were not positions anyone could take.

This adds the two columns that decide whether a miss matters:

  MOVE        the underlying's move on the event date. A "miss" that fell 9%
              is not a miss. Strive's 8-K on 2026-10-26 was a dilutive share
              offering and the stock dropped - the screen was right to pass.
  TRADEABLE   contracts actually traded, and what the chain did. SGRY rose
              47.5% with zero options traded in twenty sessions. There was
              nothing to buy, so the volume floor cost nothing.

And the denominator, which is the part that is easy to leave out and decides
everything: how many names BELOW the volume floor had no event at all. The
floor only looks expensive if you forget what it is filtering out. Lowering it
to catch one EAF means also admitting every quiet sub-floor name that did
nothing.

Reads attribution.csv (written by attribute.py), equity_daily.json, live_panel.csv
and scan_log.csv. Writes daily_report.csv, appending one row per event.

Usage:  python3.12 study/spoor/daily_report.py [--date YYYY-MM-DD]
"""
import csv
import json
import pathlib
import sys
from collections import defaultdict

H = pathlib.Path(__file__).parent
D = H / "data"
OUT = H / "daily_report.csv"
WIN = 0.05            # an up-move worth calling a winner
MIN_VOL = 2000        # SCOPE floor - see attribute.py. Under this, a position
                      # worth taking does not exist, so an event is not a miss.
FIELDS = ["report_date", "sym", "scan_date", "event_date", "event_type",
          "stage", "detail", "move", "opt_vol_20d", "best_contract",
          "best_gain", "chain_vol_on_signal", "tradeable", "verdict"]


def clean(series):
    """Closes only. Drops zeros and the far-future phantom bars DXFeed returns."""
    out = {}
    for k, v in (series or {}).items():
        c = v[0] if isinstance(v, list) else v
        if c and c > 0 and k <= "2099-01-01" and len(k) == 10:
            out[k] = float(c)
    return out


def main():
    arg = None
    if "--date" in sys.argv:
        i = sys.argv.index("--date")
        arg = sys.argv[i + 1] if len(sys.argv) > i + 1 else None

    att = list(csv.DictReader((H / "attribution.csv").open()))
    if not att:
        print("  attribution.csv is empty - run attribute.py first")
        return
    eq = json.loads((D / "equity_daily.json").read_text())

    # option tape, for tradeability
    tape = defaultdict(lambda: defaultdict(dict))     # sym -> contract -> date -> (close, vol)
    volsum = defaultdict(float)
    p = H / "live_panel.csv"
    if p.exists():
        for r in csv.DictReader(p.open()):
            try:
                v = float(r["volume"] or 0)
                c = float(r["close"])
            except (TypeError, ValueError):
                continue
            tape[r["sym"]][r["contract"]][r["date"]] = (c, v)
            volsum[r["sym"]] += v

    report_date = arg or max((a["event_date"] for a in att if a["event_date"]),
                             default="")
    todays = [a for a in att if a["event_date"] == report_date]
    if not todays:
        print(f"  no events dated {report_date}")
        return

    rows, winners = [], []
    for a in sorted(todays, key=lambda z: z["sym"]):
        sym, ed = a["sym"], a["event_date"]
        ser = clean(eq.get(sym))
        ks = sorted(ser)
        move = None
        if ed in ser:
            i = ks.index(ed)
            if i > 0:
                move = ser[ed] / ser[ks[i - 1]] - 1

        # what the chain did between the scan and the event
        best_con, best_gain, sigvol = "", None, 0.0
        for con, s in tape.get(sym, {}).items():
            before = s.get(a["scan_date"])
            after = s.get(ed)
            if not before or not after or before[1] <= 0 or before[0] <= 0:
                continue
            sigvol += before[1]
            g = after[0] / before[0] - 1
            if best_gain is None or g > best_gain:
                best_gain, best_con = g, con

        ov = volsum.get(sym, 0.0)
        tradeable = "yes" if sigvol > 0 else "NO - nothing traded"
        if move is None:
            verdict = "no price data"
        elif move >= WIN and sigvol > 0:
            verdict = "WINNER, tradeable"
            winners.append((sym, move, best_gain, sigvol, a["stage"]))
        elif move >= WIN:
            verdict = "winner, UNTRADEABLE"
        elif move <= -WIN:
            # NOT "not a miss". A fall is only harmless because the strategy is
            # call-only: collect_live.py builds ".SYM<exp>C<strike>" and nothing
            # else, so live_panel.csv is 100% calls and the put side is
            # invisible both to the screen and to this report. A -13% move is a
            # miss for a put buyer. panel_mine_puts.csv (1,395 windows, 378
            # positive) exists and has never been tested.
            verdict = "DOWN - put side, NOT COVERED"
        else:
            verdict = "flat"
        rows.append(dict(report_date=report_date, sym=sym,
                         scan_date=a["scan_date"], event_date=ed,
                         event_type=a["event_type"], stage=a["stage"],
                         detail=a["detail"],
                         move=(f"{move:+.3f}" if move is not None else ""),
                         opt_vol_20d=round(ov),
                         best_contract=best_con,
                         best_gain=(f"{best_gain:+.3f}" if best_gain is not None else ""),
                         chain_vol_on_signal=round(sigvol),
                         tradeable=tradeable, verdict=verdict))

    print(f"\n  EVENTS DATED {report_date}: {len(rows)}\n")
    print(f"  {'sym':<6}{'stage':<13}{'type':<7}{'move':>8}{'opt vol':>9}"
          f"{'best contract':>22}{'gain':>8}  verdict")
    print("  " + "-" * 94)
    for r in rows:
        print(f"  {r['sym']:<6}{r['stage']:<13}{r['event_type']:<7}"
              f"{r['move'] or '-':>8}{r['opt_vol_20d']:>9}"
              f"{r['best_contract'] or '-':>22}{r['best_gain'] or '-':>8}"
              f"  {r['verdict']}")

    print(f"\n  TRADEABLE WINNERS, call side: {len(winners)}")
    for sym, mv, g, sv, stage in winners:
        print(f"    {sym}  stock {mv:+.1%}  best option {g:+.0%}  "
              f"{sv:.0f} contracts traded on the signal day  (lost at {stage})")
    if not winners:
        print("    none - nothing was both profitable and buyable")

    # The down-side ledger. These are NOT non-events; they are events the
    # strategy cannot currently express, because the scan only ever looks at
    # calls. Kept visible so the cost of that choice accumulates in writing
    # instead of being silently labelled "not a miss".
    downs = [r for r in rows if r["move"] and float(r["move"]) <= -WIN]
    print(f"\n  DOWN-MOVES - would need PUTS, which we do not collect: {len(downs)}")
    for r in downs:
        print(f"    {r['sym']}  stock {float(r['move']):+.1%}  "
              f"(lost at {r['stage']})")
    if not downs:
        print("    none")

    # THE DENOMINATOR. Lowering the floor admits every quiet sub-floor name too.
    scan_dates = {a["scan_date"] for a in todays}
    sub, sub_ev = 0, 0
    ev_syms = {a["sym"] for a in todays}
    for r in csv.DictReader((H / "scan_log.csv").open()):
        if r["date"] not in scan_dates:
            continue
        try:
            v = float(r["vol20"] or 0)
        except (TypeError, ValueError):
            continue
        if v < MIN_VOL:
            sub += 1
            if r["sym"] in ev_syms:
                sub_ev += 1
    if sub:
        print(f"\n  THE DENOMINATOR, scan date(s) {sorted(scan_dates)}")
        print(f"    {sub} names sat BELOW the {MIN_VOL}-contract floor.")
        print(f"    {sub_ev} of them had an event = {sub_ev/sub:.1%}.")
        print(f"    Lowering the floor admits all {sub} to catch those {sub_ev}.")

    new = not OUT.exists()
    with OUT.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)
    print(f"\n  appended {len(rows)} rows to daily_report.csv")


if __name__ == "__main__":
    main()
