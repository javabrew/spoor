"""Draw EARNINGS events that DID move - 25 down and 25 up, one per company.

The user: "we need to select 50 that DO move after earnings", at 10%
- lowered from 12% to buy supply once the latest crash week was excluded,
in preference to relaxing the $50 price floor, which protects option depth.

SELECTION IS ON THE OUTCOME, DELIBERATELY. That forgoes the false-positive arm
- ramp fired, nothing happened cannot be seen in a mover-only sample - in
exchange for full power on the cases where a signal should exist. The control
arm is recoverable later from this same calendar at no extra cost, because the
non-movers are already in it.

WHAT THIS STILL FIXES relative to parts 1 and 2, which drew from broad_gaps:
  1. P(event) ~ 1. Prior work found P(event) is the binding term; a scheduled
     report removes it and leaves only direction, which is what we need.
  2. No sympathy contamination. Part 2 DOWN was 22 cases on 10 sessions - eight
     of them 2026-10-30 - so most of it was one market event, not 22 cases.
     Here every anchor is that company's own release.
  3. No ETFs. LABU was 4 of 47 part-2 cases; a 3x leveraged fund has no issuer
     and no insider. It files no 8-K 2.02 so it cannot enter this draw.
  4. One case per company. FICO appeared 5 times and DELL 4 in part 1, so 25
     "cases" were 19 names.

ANCHOR = THE REACTION SESSION, decided by SEC acceptance time in ET, not by the
filing date. >= 16:00 means after the close, so the reaction is the NEXT session
and the filing date's own session is still pre-release. Dating this off the
filing date alone put an outcome one session early once already.

The realised move IS recorded but is NOT used for selection. That is the point.

Writes earn_sample.csv. Usage: python3.12 study/spoor/earn_pick.py [per_side] [seed] [move_pct]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib, random, sys
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

H = pathlib.Path(SPOOR_HOME)
ET = ZoneInfo("America/New_York")
PER = int(sys.argv[1]) if len(sys.argv) > 1 else 25     # per direction
# MODE "ctrl" draws the NON-MOVERS instead - the false-positive arm. A company
# qualifies as a control only if NONE of its releases in the window moved, so
# the company's LARGEST move is the one tested against the band.
MODE = sys.argv[4] if len(sys.argv) > 4 else "mover"
CTRL_MAX = 5.0
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261031
# 5-minute option candles retain ~3 months, so a 10-session pre-span needs the
# anchor at 2026-08-15 or later. The upper bound is the last session we hold.
LO, HI = "2026-08-15", "2026-10-30"
# EXCLUDE THE LATEST CRASH. The user: "Latest crash is not indicative (YET).
# Try on other weeks." 2026-10-28..30 was a market-wide down leg - eight of
# part 2's 22 DOWN cases landed on 10-30 alone - so an earnings "reaction" in
# that week is mostly beta. It is also the session broad_daily.json had a hole
# in, so excluding it removes two problems at once.
EXCL_FROM = "2026-10-27"
PRE = 10          # sessions of pre-release span (two weeks)
PX_MIN = 5.0
MOVE = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0   # must MOVE, pct
# PRICE FLOOR, cut from $50 to $15 on 2026-10-31 when it could not be
# justified. The $50 came from one line in parts.py - "retention was 74% above
# $60 against 29% below $10" - whose measuring script is no longer in the repo,
# so the number was interpolated from a comment. It is also largely redundant:
# RAMP already demands $250k of OTM premium in EACH of the two weeks, which is
# the condition that actually matters, and a cheap name with deep options meets
# it while an expensive name with thin options does not. Worse, $50+ selects
# big, heavily covered names - exactly where scheduled events were found to
# self-camouflage. $15 only avoids penny strike grids, where $0.50 increments
# make a premium-based trace threshold meaningless.
PX_OPT = 15.0


def main():
    cal = json.loads((H / "data" / "earn_cal.json").read_text())
    px = json.loads((H / "broad_daily.json").read_text())
    # the session grid: every date any name traded on
    sess = sorted({d for v in px.values() for d in v})
    idx = {d: i for i, d in enumerate(sess)}

    rows = []
    for sym, v in cal.items():
        if not isinstance(v, dict) or not v.get("ev") or sym not in px:
            continue
        p = px[sym]
        for fdate, acc in v["ev"]:
            if not (LO <= fdate <= HI) or not acc:
                continue
            a = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(ET)
            # THE ACCEPTANCE INSTANT IS THE AUTHORITY, NOT THE FILING DATE.
            # 31 of 1,107 in-window releases (2.8%) carry a filing date one day
            # after acceptance. GOLD was accepted 2026-09-02 17:55 ET and dated
            # 09-03, so reading the filing date as an after-close release put
            # the anchor on 09-04 and swept the real reaction session INTO the
            # pre-span. Deriving both ends from `a` cannot make that mistake.
            ad = a.date().isoformat()
            when = ("AC" if (a.hour, a.minute) >= (16, 0)
                    else "BO" if (a.hour, a.minute) < (9, 30) else "ID")
            # the reaction session is the first one that trades after `a`
            if when == "AC":
                cand = [d for d in sess if d > ad]
            else:
                cand = [d for d in sess if d >= ad]
            if not cand:
                continue
            anchor = cand[0]
            i = idx[anchor]
            # PRE_END is always the session immediately before the anchor. For
            # an after-close release that is the release date itself; for a
            # before-open one it is the prior session. Stating it this way
            # removes the branch that produced the GOLD error.
            if i < PRE or anchor > HI or anchor not in p:
                continue
            if anchor >= EXCL_FROM:
                continue
            pre_end = sess[i - 1]
            if pre_end not in p or p[pre_end] < PX_MIN:
                continue
            if sess[i - PRE] < "2026-08-01":
                continue
            mv = p[anchor] / p[pre_end] - 1.0
            rows.append(dict(sym=sym, cik=v["cik"], report=fdate,
                             accept_et=a.strftime("%Y-%m-%d %H:%M"), when=when,
                             anchor=anchor, pre_end=pre_end,
                             span_from=sess[i - PRE],
                             prev_close=round(p[pre_end], 2),
                             anchor_close=round(p[anchor], 2),
                             move_pct=round(mv * 100, 2)))

    # ONE event per company. GOOG and GOOGL share a CIK and would otherwise
    # enter as two cases of the same release, which part 2 did twice. Where a
    # company has two qualifying releases in the window, take the bigger move.
    byc = defaultdict(list)
    for r in rows:
        byc[r["cik"]].append(r)
    movers = []
    for c in sorted(byc):
        q = [r for r in byc[c]
             if abs(r["move_pct"]) >= MOVE and r["prev_close"] >= PX_OPT]
        if q:
            movers.append(max(q, key=lambda r: abs(r["move_pct"])))

    if MODE == "ctrl":
        used = set()
        f = H / "earn_sample.csv"
        if f.exists():
            with f.open() as fh:
                used = {r["cik"] for r in csv.DictReader(fh)}
        pool = []
        for c in sorted(byc):
            q = [r for r in byc[c] if r["prev_close"] >= PX_OPT]
            if not q or str(c) in used:
                continue
            big = max(q, key=lambda r: abs(r["move_pct"]))
            if abs(big["move_pct"]) < CTRL_MAX:
                pool.append(big)
        rnd = random.Random(SEED + 1)
        samp = rnd.sample(pool, min(2 * PER, len(pool)))
        for r in samp:
            r["grp"] = "CTRL"
        samp.sort(key=lambda r: (r["anchor"], r["sym"]))
        out = H / "earn_ctrl.csv"
        with out.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(samp[0].keys()))
            w.writeheader(); w.writerows(samp)
        print(f"  CONTROL pool {len(pool)} companies whose LARGEST in-window "
              f"release moved < {CTRL_MAX:.0f}%")
        print(f"  drew {len(samp)} (seed {SEED+1}): "
              f"{len({r['anchor'] for r in samp})} distinct sessions, "
              f"{len({r['sym'] for r in samp})} distinct names, "
              f"median |move| "
              f"{sorted(abs(r['move_pct']) for r in samp)[len(samp)//2]:.2f}%")
        print(f"  wrote {out.name}")
        return

    dn = [r for r in movers if r["move_pct"] <= -MOVE]
    up = [r for r in movers if r["move_pct"] >= MOVE]
    print(f"  eligible earnings events {len(rows)} across {len(byc)} companies "
          f"({LO}..{HI} excluding {EXCL_FROM}+, {PRE}-session pre-span)")
    print(f"  moved >={MOVE:.0f}% and >=${PX_OPT:.0f}: {len(movers)} companies "
          f"- {len(dn)} down, {len(up)} up")
    # the base rate among ALL eligible reporters, which a mover-only sample
    # cannot show later. Recorded here while the full pool is still in hand.
    allc = [max(byc[c], key=lambda r: abs(r["move_pct"])) for c in sorted(byc)]
    b10 = sum(1 for r in allc if abs(r["move_pct"]) >= 10)
    b5 = sum(1 for r in allc if abs(r["move_pct"]) >= 5)
    print(f"  BASE RATE over all {len(allc)} reporting companies: "
          f">=10% {b10} ({100*b10/max(len(allc),1):.1f}%)   "
          f">=5% {b5} ({100*b5/max(len(allc),1):.1f}%)")

    rnd = random.Random(SEED)
    samp = (rnd.sample(dn, min(PER, len(dn)))
            + rnd.sample(up, min(PER, len(up))))
    for r in samp:
        r["grp"] = "DOWN" if r["move_pct"] < 0 else "UP"
    samp.sort(key=lambda r: (r["grp"], r["anchor"], r["sym"]))
    out = H / "earn_sample.csv"
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(samp[0].keys()))
        w.writeheader(); w.writerows(samp)
    print(f"\n  drew {len(samp)} (seed {SEED}): "
          f"{sum(1 for r in samp if r['grp']=='DOWN')} down, "
          f"{sum(1 for r in samp if r['grp']=='UP')} up, "
          f"{len({r['anchor'] for r in samp})} distinct sessions, "
          f"{len({r['sym'] for r in samp})} distinct names")
    print(f"  release timing AC/BO/ID: "
          f"{sum(1 for r in samp if r['when']=='AC')}/"
          f"{sum(1 for r in samp if r['when']=='BO')}/"
          f"{sum(1 for r in samp if r['when']=='ID')}")
    print(f"  wrote {out.name}")


if __name__ == "__main__":
    main()
