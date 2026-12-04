"""Label the forward TimeAndSale tape with ANCHORS and OUTCOMES.

THE HOLE THIS CLOSES. collect_tns.py accumulates prints every day and
tns_clean.py turns them into orders - but neither knows what the stock
subsequently DID. tns_orders.csv has no anchor, no gap, no segment and no
sessions_before, so the forward corpus would have grown indefinitely while
remaining unscorable. Found 2026-11-13 by diffing its 29 columns against
playground_orders.csv's 57.

WHAT IT DOES. For every underlying in the tape it takes the next 8-K item 2.02
acceptance from the SEC calendar, derives the anchor the same way
hist_cases_multi.py does (>=16:00 ET -> next session), and once that anchor has
a close on file computes the gap and the segment. Orders get sessions_before,
so the pre-anchor window is defined exactly as the frozen specs assume.

A case with an anchor still AHEAD is written with segment=PENDING and no gap.
**That is the NORMAL and EXPECTED state for most of the tape** - the user,
2026-11-13: "outcomes will come later for that, that's why it is called
forward." This script is meant to run DAILY and fill outcomes in as anchors
pass, not to produce a complete table on any one run.

ANCHORS COME FROM TWO PLACES, and using only one was a bug. earn_cal.json
holds FILED 8-K item 2.02 dates, so a name whose next earnings has not been
filed yet has no entry - which is EVERY name on the watchlist, because they are
collected PRE-earnings by definition. The first version labelled 27 of 28 names
NO_EVENT for this reason. Projected anchors live in WATCH_forward.txt, written
by roll_watch.py; the filed date supersedes the projection once it exists.

Thresholds match the frozen specs: DETECTION at +/-5%, with the +/-10%
TRADEABLE subset flagged separately ([[five-percent-threshold]]).

Usage: python3.12 tns_cases.py
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
ET = timezone(timedelta(hours=-5))

def anchor_from(ev, acc, sess):
    a = ev
    if acc:
        try:
            t = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            a = t.date() + timedelta(days=1) if t.hour >= 16 else t.date()
        except Exception:
            a = ev + timedelta(days=1)
    else:
        a = ev + timedelta(days=1)
    while a.weekday() >= 5: a += timedelta(days=1)
    s = a.isoformat()
    nxt = [d for d in sess if d >= s]
    return nxt[0] if nxt else s

def seg(g):
    """DETECTION bands at +/-5%, the frozen specs' primary."""
    return ("UP5" if g >= 5 else "FLAT" if g > -5 else "DOWN5")

def main():
    cal = json.loads((H/"data"/"earn_cal.json").read_text())
    bd = json.loads((H/"broad_daily.json").read_text())
    def cl(s, d):
        v = bd.get(s, {}).get(d)
        return (float(v[0]) if isinstance(v, list) else float(v)) if v is not None else None
    # projected anchors, from the watchlist roll_watch.py writes
    proj = {}
    # DOCKET names - added 2026-11-16. roll_watch.py marks the watchlist line
    # when a name was subscribed for a PDUFA decision rather than earnings, and
    # THAT MARKER IS THE AUTHORITY here: it records why the slot was spent, so
    # the anchor is not re-derived from a second source that could disagree.
    #
    # WITHOUT THIS the segments pool silently. A biotech awaiting a PDUFA has
    # usually also filed a recent earnings 8-K, and the `cand` branch below
    # takes the first FILED event at or after the tape's start - so the PDUFA
    # case would be labelled with the EARNINGS anchor, its pre-decision flow
    # read as pre-earnings flow, and the two segments mixed in one file.
    # [[spoor-segments]], [[never-mix-scheduled-unscheduled]].
    docket = set()
    try:
        import re
        for ln in (H/"WATCH_forward.txt").read_text().splitlines():
            m = re.match(r"\s*(\S+)\s+#\s+(\d{4}-\d{2}-\d{2})", ln)
            if m:
                proj[m.group(1)] = m.group(2)
                if "DOCKET" in ln: docket.add(m.group(1))
    except Exception: pass
    unders = sorted({r["under"] for r in csv.DictReader((H/"tns_orders.csv").open())})
    out = []
    for u in unders:
        sess = sorted(d for d in bd.get(u, {}) if cl(u, d))
        if not sess: out.append({"under": u, "segment": "NO_PRICES"}); continue
        evs = sorted([e for e in cal.get(u, {}).get("ev", []) if e and e[0]],
                     key=lambda e: e[0])
        # the FIRST event at or after the tape's earliest print for this name
        first = min(r["date"] for r in csv.DictReader((H/"tns_orders.csv").open())
                    if r["under"] == u)
        cand = [e for e in evs if e[0] >= first]
        if u in docket and u in proj:
            # the PDUFA decision is the event this name was collected for; any
            # filed 8-K in the window is a different event and must not claim it
            a = proj[u]
            row = {"under": u, "ev_date": "", "acc": "", "anchor": a,
                   "src": "PDUFA", "event_type": "DOCKET"}
        elif cand:
            e = cand[0]
            try: ev = date.fromisoformat(e[0])
            except Exception: out.append({"under": u, "segment": "BAD_DATE"}); continue
            a = anchor_from(ev, e[1] if len(e) > 1 else "", sess)
            row = {"under": u, "ev_date": e[0], "acc": (e[1] if len(e) > 1 else ""),
                   "anchor": a, "src": "FILED", "event_type": "EARNINGS"}
        elif u in proj:
            # no 8-K filed yet - use the PROJECTED anchor. Normal pre-earnings state.
            a = proj[u]
            row = {"under": u, "ev_date": "", "acc": "", "anchor": a,
                   "src": "PROJECTED", "event_type": "EARNINGS"}
        else:
            out.append({"under": u, "segment": "NO_EVENT", "src": ""}); continue
        if a not in sess:
            row.update({"segment": "PENDING", "gap": "", "tradeable": ""})
        else:
            i = sess.index(a)
            p0 = cl(u, sess[i-1]) if i else None
            p1 = cl(u, a)
            if not p0 or not p1:
                row.update({"segment": "NO_CLOSE", "gap": "", "tradeable": ""})
            else:
                g = 100*(p1/p0 - 1)
                row.update({"segment": seg(g), "gap": round(g, 2),
                            "spot_prev": round(p0, 2),
                            # the TRADEABLE subset, flagged NOT pooled
                            "tradeable": ("UP10" if g >= 10 else
                                          "DOWN10" if g <= -10 else "")})
        out.append(row)
    cols = ["under","event_type","ev_date","acc","anchor","src","segment","gap",
            "spot_prev","tradeable"]
    with (H/"tns_cases.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore"); w.writeheader()
        for r in sorted(out, key=lambda x: x["under"]): w.writerow(r)
    from collections import Counter
    c = Counter(r.get("segment") for r in out)
    print("  tns_cases.csv  -  %d underlyings in the tape" % len(out))
    for k, v in c.most_common(): print("    %-10s %3d" % (k, v))
    res = [r for r in out if r.get("segment") in ("UP5","FLAT","DOWN5")]
    if res:
        print("  RESOLVED: %d" % len(res))
        for r in sorted(res, key=lambda x: -abs(float(x.get("gap") or 0)))[:10]:
            print("    %-6s anchor %s  gap %+6.2f%%  %-6s %s"
                  % (r["under"], r["anchor"], float(r["gap"]), r["segment"],
                     r.get("tradeable") or ""))
    pend = [r for r in out if r.get("segment") == "PENDING"]
    if pend:
        print("  PENDING (anchor still ahead): %s"
              % ", ".join("%s %s" % (r["under"], r["anchor"]) for r in pend[:12]))

main()
