#!/usr/bin/env python3.12
"""Build the 5-minute CTRL arm by walking parts until it stops growing.

Why 5 minutes and not daily: the TRACE is defined as a single 5-minute bar, and
two of its five clauses - "most of it at the ASK" and "no offsetting sale in
another strike that bar" - cannot be evaluated on a daily bar at all. Measured
on panel_parts.csv they remove 6,769 and 2,263 of the 12,110 candidates that
pass OTM-plus-dollar, i.e. 75% together. The daily version is a different
object, not a weaker one. A daily control arm for it was the wrong test and was
stopped at 69 cases.

Each part draws 25 CTRL cases matched to that part's AMBUSH cases on share
price AND equity dollar volume, innocent by the ambush_draw rule (no big move
in the surrounding -28/+10 sessions, no 8-K +-3d, not within 4 days of
earnings), one anchor per company across all parts.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, subprocess, sys, time
from collections import defaultdict
from datetime import date

H = pathlib.Path(SPOOR_HOME)
PY = "/opt/homebrew/opt/python@3.12/bin/python3.12"
TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 300
LOG = H / "ctrl5m.log"


def counts():
    f = H / "panel_parts.csv"
    if not f.exists():
        return {}
    s = defaultdict(set)
    with f.open() as fh:
        for r in csv.DictReader(fh):
            s[r["grp"]].add((r["sym"], r["anchor"]))
    return {k: len(v) for k, v in sorted(s.items())}


def log(m):
    line = "%s  %s" % (date.today().isoformat(), m)
    print(line, flush=True)
    with LOG.open("a") as fh:
        fh.write(line + "\n")


if __name__ == "__main__":
    log("START %s" % (counts() or "empty"))
    for part in range(1, 40):
        have = counts().get("CTRL", 0)
        if have >= TARGET:
            log("reached %d CTRL cases - stopping" % have)
            break
        r = subprocess.run([PY, str(H / "parts.py"), str(part), "25"],
                           cwd=str(H), capture_output=True, text=True,
                           timeout=3 * 3600)
        now = counts().get("CTRL", 0)
        log("part %-2d exit %d   CTRL %d -> %d" % (part, r.returncode, have, now))
        if r.returncode != 0:
            log("   stderr: %s" % (r.stderr or "")[-300:].replace("\n", " | "))
        if now == have:
            log("part %d added no CTRL - stopping" % part)
            break
        time.sleep(3)
    log("DONE  %s" % counts())
