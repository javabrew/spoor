"""Track named candidates day by day. Did the position GROW or get taken off?

Set up 2026-10-28: *"volume into brand-new lines should be fine. Keep
monitoring them tomorrow"*.

A fire tells you something happened once. What matters next is what the
position does: open interest still building means somebody is still adding;
open interest falling means they are leaving, whatever the price does. That is
the one thing a single day's scan cannot show, and it is the only part of this
project with a FORWARD record rather than a backtest.

Each entry stores the state on the day it was added. Every later run prints the
change since, read from live_panel.csv, which collect_live refreshes each
morning. Nothing here filters or scores - it is a ledger.

WHAT TO READ
  dOI since add   the position's direction. Rising = still accumulating.
                  Falling = being closed, which on 2026-10-26 was KNSA's tell
                  (1,057 contracts traded and open interest fell 256) the day
                  before it gapped.
  px / spot       whether it is working yet. A position can be right and still
                  show a loss for weeks.
  branch          "new" = the contract started from zero open interest, so its
                  volume is almost necessarily new positioning. "ratio" = it
                  traded against a standing line.

Usage
  python3.12 study/spoor/watch.py                 show the ledger
  python3.12 study/spoor/watch.py add SYM CONTRACT [note]
  python3.12 study/spoor/watch.py drop SYM
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv
import json
import pathlib
import sys
from collections import defaultdict

H = pathlib.Path(SPOOR_HOME)
WL = H / "watchlist.json"


def tape():
    """contract -> {date: (vol, oi, close, mny, spot)}"""
    by = defaultdict(dict)
    for r in csv.DictReader((H / "live_panel.csv").open()):
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"]); sp = float(r["spot"])
        except (TypeError, ValueError):
            continue
        by[r["contract"]][r["date"]] = (v, o, c, m, sp)
    return by


def load():
    try:
        return json.loads(WL.read_text())
    except Exception:
        return []


def save(w):
    WL.write_text(json.dumps(w, indent=2))


def main():
    w = load()
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    by = tape()

    if arg == "add":
        sym, con = sys.argv[2].upper(), sys.argv[3]
        note = " ".join(sys.argv[4:])
        d = by.get(con) or {}
        if not d:
            print(f"  {con} not in live_panel.csv - check the symbol")
            return
        last = max(d)
        v, o, c, m, sp = d[last]
        w = [x for x in w if x["sym"] != sym or x["contract"] != con]
        w.append(dict(sym=sym, contract=con, added=last, oi=o, px=c,
                      spot=sp, mny=round(m, 3), note=note))
        save(w)
        print(f"  added {sym} {con}  as of {last}: OI {o:,.0f}  px {c:.2f}  "
              f"spot {sp:.2f}")
        return
    if arg == "drop":
        sym = sys.argv[2].upper()
        save([x for x in w if x["sym"] != sym])
        print(f"  dropped {sym}")
        return

    if not w:
        print("\n  watchlist is empty.  watch.py add SYM CONTRACT [note]\n")
        return
    print(f"\n  WATCHLIST  ({len(w)} entries)")
    hdr = (f"  {'sym':<6}{'contract':<22}{'added':<12}{'OI then':>9}{'OI now':>9}"
           f"{'dOI':>8}{'px then':>9}{'px now':>8}{'spot now':>10}{'%':>7}")
    print(hdr)
    print("  " + "-" * (len(hdr) + 2))
    for x in sorted(w, key=lambda z: z["sym"]):
        d = by.get(x["contract"]) or {}
        if not d:
            print(f"  {x['sym']:<6}{x['contract']:<22}{x['added']:<12}"
                  f"   no tape - contract not in today's pull")
            continue
        last = max(d)
        v, o, c, m, sp = d[last]
        doi = o - x["oi"]
        pct = (c / x["px"] - 1) * 100 if x["px"] else 0.0
        mark = "  <-" if doi < 0 else ""
        print(f"  {x['sym']:<6}{x['contract']:<22}{x['added']:<12}"
              f"{x['oi']:>9,.0f}{o:>9,.0f}{doi:>+8,.0f}"
              f"{x['px']:>9.2f}{c:>8.2f}{sp:>10.2f}{pct:>+7.0f}{mark}")
        if x.get("note"):
            print(f"        {x['note']}")
    print(f"\n  tape through {max(max(d) for d in by.values() if d)}."
          f"  <- marks open interest BELOW where it was: being closed.\n")


if __name__ == "__main__":
    main()
