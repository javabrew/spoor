#!/usr/bin/env python3.12
"""Keep the innocent control arm growing. Resumable, safe to re-run.

Why this exists: at the two-stage p85 gate the filter fired on 19% of DOWN
events and 0 of 258 innocent windows. If that zero is real, precision is 59%
and the trade works; at the rule-of-three upper bound (3/258 = 1.16%) precision
is 11.9% and break-even is 12.1%. 258 controls cannot distinguish those.

Unlike every earlier bottleneck this one is cheap. Events happen 0.9 times per
100 windows, so more events means waiting years. Innocent windows are free -
innocent_draw.py found 361,354 candidates across 810 names - so the limit is
only collection time, about 40 seconds per window.

What each milestone buys, at a 19% recall on DOWN and a 0.9% base rate:
     258 controls  ->  FP rate bounded below 1.16%  ->  precision 12-59%
   1,000 controls  ->  bounded below 0.30%          ->  precision 37-59%
   2,500 controls  ->  bounded below 0.12%          ->  precision 51-59%
A single observed false positive at 2,500 pins the rate near 0.04%, which
settles the question either way.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, subprocess, sys
from collections import defaultdict
from datetime import date

H = pathlib.Path(SPOOR_HOME)
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
LOG = H / "innocent_monthly.log"


def have():
    f = H / "panel_innocent.csv"
    if not f.exists():
        return 0
    s = set()
    with f.open() as fh:
        for r in csv.DictReader(fh):
            s.add((r["sym"], r["anchor"]))
    return len(s)


def log(m):
    line = "%s  %s" % (date.today().isoformat(), m)
    print(line, flush=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


if __name__ == "__main__":
    before = have()
    log("START  innocent arm has %d windows" % before)
    r = subprocess.run([PY, str(H / "collect_signed.py"),
                        "innocent_draw.json", "panel_innocent.csv"],
                       cwd=str(H), capture_output=True, text=True,
                       timeout=20 * 3600)
    after = have()
    log("DONE   exit %d   %d -> %d windows (+%d)"
        % (r.returncode, before, after, after - before))
    if r.returncode != 0:
        log("  stderr tail: %s" % (r.stderr or "")[-400:].replace("\n", " | "))
