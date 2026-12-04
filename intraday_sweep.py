"""FORWARD CAPTURE of 1h option data. Run QUARTERLY.

1h option bars persist about 9 months (verified 2026-10-31) and then are gone
permanently. So the capture does NOT need to be daily or prospective - which
matters, because a prospective candidate list would have to be chosen BEFORE
anyone knows an event is coming, and choosing it with the ladder would bias the
sample against the very feature being tested.

A quarterly sweep instead extends the draw with events that have HAPPENED since
last time and collects them. By then the labels are known, the selection is
unbiased, and 3 months against 9 months of retention leaves a 6-month margin
for a missed run.

What it does:
  1. rebuilds intraday_draw.json with a rolling cutoff (today - LOOKBACK days)
  2. calls the collector, which is incremental and skips what is already stored

Nothing is pruned - panel_intra.csv only grows, so the sample compounds. After
a year the ambush sample roughly doubles and the detectable directional AUC
falls from ~0.61 toward ~0.58, which is where the daily hints sat.

Usage:  python3.12 study/spoor/intraday_sweep.py [lookback_days]
"""
import json, pathlib, subprocess, sys
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
LOOKBACK = int(sys.argv[1]) if len(sys.argv) > 1 else 240   # ~8 months
cut = (date.today() - timedelta(days=LOOKBACK)).isoformat()
print(f"  sweep {date.today()}  rolling cutoff {cut} ({LOOKBACK}d)")

r = subprocess.run([sys.executable, str(H / "intraday_draw.py"), cut],
                   capture_output=True, text=True)
print(r.stdout.rstrip() or r.stderr[-500:])
if r.returncode != 0:
    sys.exit(r.returncode)

n_before = 0
p = H / "panel_intra.csv"
if p.exists():
    n_before = sum(1 for _ in p.open()) - 1
r = subprocess.run([sys.executable, "-u", str(H / "collect_intraday_signed.py")],
                   capture_output=True, text=True)
print("\n".join(l for l in r.stdout.splitlines()
                if "ETA" not in l and l.strip())[-1500:])
n_after = sum(1 for _ in p.open()) - 1 if p.exists() else 0
print(f"\n  panel_intra.csv {n_before:,} -> {n_after:,} rows "
      f"(+{n_after-n_before:,})")
