"""Build the 2024 case list for the FROZEN_daily_accum historical test.

A case is one (stock, earnings event). Selection must use only what was knowable
BEFORE each anchor, with one unavoidable exception noted below.

MARKET CAP IS POINT-IN-TIME-ADJUSTED. `mcap.json` holds CURRENT (2026) caps.
Selecting a 2024 universe on a 2026 cap selects on 2024-2026 performance - a
name that is $20B now may have been $3B then, and admitting it means admitting
a name because it went up. Approximated as

    cap(2024) = cap(now) * close(anchor-1) / close(latest)

which is exact up to share-count drift and is far better than not adjusting.
Band: $5-200B on the ADJUSTED figure.

ANCHOR. SEC 8-K item 2.02 acceptance time, converted to ET. Only an acceptance
at or after 16:00 ET gaps the next session; anything earlier - including
pre-market - is already public at that day's open and gaps the SAME session
([[earnings-calendar-sec]]). Weekends roll forward.

GAP. close(anchor) / close(anchor-1) - 1, from `equity_daily.json`.
SPLITS: that file carries RAW split jumps for some names
([[daily-option-candles-reach-back]]), so any |gap| beyond 60%, or within 2% of
1/n for n in 2..40, is rejected as a probable split rather than labelled.

ACTIVE CHAIN is NOT pre-filtered. We cannot know a 2024 chain's liquidity from
here, and guessing it from 2026 liquidity is the same look-ahead as the cap.
It is applied AFTER collection as a data-sufficiency test, identically for
every outcome bucket: >= 4 of the 6 pre-anchor sessions must carry at least one
contract-day with volume > 0 inside the strike window.

Usage:  python3.12 study/spoor/hist_cases.py [YEAR]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2024
LO, HI = 5e9, 200e9
WINDOW = 6                      # pre-anchor sessions the rule reads
SPLIT_FLOOR = 0.60              # |gap| beyond this is treated as a split
CLUSTER_H   = 24                # item 2.02 filings this close are ONE release

def anchor_from(ev_date, acc):
    a = ev_date
    if acc:
        try:
            tt = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(
                 timezone(timedelta(hours=-5)))
            a = tt.date() + timedelta(days=1) if tt.hour >= 16 else tt.date()
        except Exception:
            a = ev_date + timedelta(days=1)
    else:
        a = ev_date + timedelta(days=1)
    while a.weekday() >= 5:
        a += timedelta(days=1)
    return a

def looks_like_split(g):
    if abs(g) >= SPLIT_FLOOR: return True
    for n in range(2, 41):
        for r in (1.0/n - 1.0, n - 1.0):
            if abs(g - r) < 0.02: return True
    return False

def main():
    mc  = json.load(open(H / "mcap.json"))
    eq  = json.load(open(H / "data" / "equity_daily.json"))
    cal = json.load(open(H / "data" / "earn_cal.json"))

    def close(sym, d):
        ser = eq.get(sym)
        if not ser: return None
        v = ser.get(d)
        if v is None: return None
        return float(v[0]) if isinstance(v, list) else float(v)

    out, rej = [], {}
    def no(k): rej[k] = rej.get(k, 0) + 1

    for sym, rec in cal.items():
        cap_now = mc.get(sym)
        if not cap_now: no("no market cap"); continue
        ser = eq.get(sym)
        if not ser: no("no price history"); continue
        sessions = sorted(ser)
        last_close = close(sym, sessions[-1])
        # CLUSTER 2.02 FILINGS THAT DESCRIBE ONE RELEASE - the user,
        # 2026-11-11: "One fire per name on its anchor date +1", then
        # "Different dates are fine". A company often files item 2.02 twice for
        # a single release, and if the two straddle the 16:00 ET boundary they
        # produce TWO anchors one session apart for ONE event. FTNT is the case
        # that shows the damage: 2024-08-06T20:07Z (15:07 ET, before the close)
        # anchored to 08-06 with a +0.74% gap and read as FLAT, while
        # 2024-08-07T01:57Z - 20:57 ET the SAME evening, 5.8 hours later -
        # anchored to 08-07 with the real +25.29% reaction. One release sat in
        # the denominator as a non-event and in the numerator as a hit.
        #
        # Filings within CLUSTER_H of each other are one release; the LAST
        # acceptance sets the anchor, because the final 2.02 is the complete
        # disclosure. Verified label-blind on all four affected pairs: FTNT
        # 5.8h, CF 0.7h and SPSC 15.8h all merge and all three resolve to the
        # after-close anchor the company actually reported on.
        #
        # CLUSTERED AT THE FILING LEVEL, NOT THE ANCHOR LEVEL. CUBE's pair is
        # 87.4 hours apart and lands one session apart only by calendar
        # accident - those are two separate releases and must stay two cases.
        # "Different dates are fine."
        evs = sorted([e for e in rec.get("ev", []) if e and e[0]],
                     key=lambda e: (e[1] if len(e) > 1 and e[1] else e[0]))
        merged, i = [], 0
        while i < len(evs):
            j = i
            while j + 1 < len(evs):
                a = evs[j][1] if len(evs[j]) > 1 else ""
                b = evs[j + 1][1] if len(evs[j + 1]) > 1 else ""
                if not a or not b: break
                try:
                    da = datetime.fromisoformat(a.replace("Z", "+00:00"))
                    db = datetime.fromisoformat(b.replace("Z", "+00:00"))
                except Exception: break
                if (db - da).total_seconds() > CLUSTER_H * 3600: break
                j += 1
            merged.append(evs[j])        # LAST filing in the cluster
            i = j + 1
        for ev in merged:
            if not ev[0].startswith(str(YEAR)): continue
            try: evd = date.fromisoformat(ev[0])
            except Exception: no("bad date"); continue
            anch = anchor_from(evd, ev[1] if len(ev) > 1 else "")
            ai = [i for i, d in enumerate(sessions) if d == anch.isoformat()]
            if not ai: no("anchor not a trading session on file"); continue
            i = ai[0]
            if i < WINDOW: no("not enough pre-anchor history"); continue
            pre = sessions[i - WINDOW:i]
            c_prev, c_anch = close(sym, pre[-1]), close(sym, sessions[i])
            if not c_prev or not c_anch: no("missing close"); continue
            cap = cap_now * c_prev / last_close if last_close else None
            if not cap or not (LO <= cap <= HI): no("outside $5-200B adjusted"); continue
            gap = c_anch / c_prev - 1.0
            if looks_like_split(gap): no("gap looks like a split"); continue
            out.append({"sym": sym, "anchor": anch.isoformat(), "ev": ev[0],
                        "acc": ev[1] if len(ev) > 1 else "",
                        "pre": pre, "post": sessions[i + 1] if i + 1 < len(sessions) else None,
                        "spot_prev": c_prev, "gap_pct": round(100 * gap, 2),
                        "cap_adj": round(cap / 1e9, 1)})

    # DEDUP ON (sym, anchor) - the user, 2026-11-11: "Are you sure yo dedup?
    # One fire max per name and anchor-date please". It was NOT deduped: 1,340
    # rows held 1,331 distinct keys. A company can file item 2.02 more than once
    # around one release - CF filed three times into 2024-02-15 (21:52, 22:23,
    # then 11:14 next morning), CAG twice into 2024-04-04. Those are an original
    # plus amendments or a supplemental, not three events, and leaving them in
    # lets ONE case contribute up to three rows to both the denominator and,
    # if it fires, the numerator.
    # The EARLIEST acceptance is kept: the first release is the catalyst, later
    # filings restate it. Keeping the latest would date the anchor off an
    # amendment filed after the market had already reacted.
    out.sort(key=lambda x: (x["sym"], x["anchor"], x["acc"] or "9"))
    ded, seen_key = [], set()
    for x in out:
        k = (x["sym"], x["anchor"])
        if k in seen_key: continue
        seen_key.add(k); ded.append(x)
    if len(ded) != len(out):
        print("  deduped %d rows -> %d cases on (sym, anchor)" % (len(out), len(ded)))
    out = ded

    from collections import Counter
    def seg(g):
        return ("UP10" if g >= 10 else "UP_SOME" if g >= 3 else "FLAT" if g > -3
                else "DN_SOME" if g > -10 else "DOWN10")
    c = Counter(seg(x["gap_pct"]) for x in out)
    print("  %d cases in %d, %d distinct names" % (len(out), YEAR, len({x["sym"] for x in out})))
    print("  outcome mix (population reference in brackets):")
    for b, r in (("UP10", 11.3), ("UP_SOME", 19.3), ("FLAT", 38.3),
                 ("DN_SOME", 20.2), ("DOWN10", 11.0)):
        print("    %-9s %4d  %5.1f%%   [%.1f%%]" % (b, c[b], 100 * c[b] / len(out), r))
    print("  rejected:")
    for k, v in sorted(rej.items(), key=lambda x: -x[1]):
        print("    %-42s %d" % (k, v))
    print("  adjusted cap: median $%.1fB, range $%.1f-%.0fB"
          % (sorted(x["cap_adj"] for x in out)[len(out)//2],
             min(x["cap_adj"] for x in out), max(x["cap_adj"] for x in out)))
    dst = H / ("hist_cases_%d.json" % YEAR)
    dst.write_text(json.dumps(out, indent=1))
    per = Counter(x["sym"] for x in out)
    many = {s: n for s, n in per.items() if n > 5}
    if many:
        print("  %d names file item 2.02 more than 5x a year (monthly sales or"
              " preliminary results, NOT all quarterly reports): %s"
              % (len(many), ", ".join("%s x%d" % kv for kv in
                 sorted(many.items(), key=lambda x: -x[1])[:8])))
        print("    these are still SCHEDULED events so they stay in, but they"
              " over-weight those names - see ANCHOR-DATE note in the spec")
    print("  wrote %s" % dst.name)

if __name__ == "__main__":
    main()
