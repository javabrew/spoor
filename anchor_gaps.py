"""Gap at the anchor AND at anchor+1 for every playground case.

The user, 2026-11-10: "Just make sure you have gap say (anchor +1) for them."

WHY BOTH. The anchor session is the reaction to the news. The session after is
where a position gets taken off - a winner closed into the gap is someone acting
on a plan, a winner left standing is someone who was not watching. Neither can
be read from the order tape, which stops before the anchor, so the label has to
carry it.

HINDSIGHT ONLY. These are outcomes. By [[feedback-post-event-is-label-only]]
they build labels and may never become a feature.

Writes case_gaps.csv: sym, anchor, pre_close, anchor_close, next_close,
gap_anchor, gap_next, gap_cum.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, json, pathlib

H = pathlib.Path(SPOOR_HOME)

def main():
    daily = json.load(open(H / "broad_daily.json"))
    cases = list(csv.DictReader(open(H / "playground_cases.csv")))
    out, miss = [], {"no series": 0, "no anchor close": 0, "no prior": 0, "no next": 0}
    for r in cases:
        s, a = r["sym"], r["anchor"]
        ser = daily.get(s)
        if not ser: miss["no series"] += 1; continue
        ds = sorted(ser)
        if a not in ser: miss["no anchor close"] += 1; continue
        prior = [d for d in ds if d < a]
        nxt   = [d for d in ds if d > a]
        if not prior: miss["no prior"] += 1; continue
        p, c = float(ser[prior[-1]]), float(ser[a])
        n = float(ser[nxt[0]]) if nxt else None
        if n is None: miss["no next"] += 1
        row = dict(sym=s, anchor=a, pre_close=round(p, 4), anchor_close=round(c, 4),
                   next_date=nxt[0] if nxt else "", next_close=round(n, 4) if n else "",
                   gap_anchor=round(100 * (c / p - 1), 2),
                   gap_next=round(100 * (n / c - 1), 2) if n else "",
                   gap_cum=round(100 * (n / p - 1), 2) if n else "",
                   segment=r.get("segment", ""), scheduled=r.get("scheduled", ""))
        out.append(row)
    with open(H / "case_gaps.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    full = [r for r in out if r["gap_next"] != ""]
    print("  %d cases, %d with an anchor+1 close" % (len(out), len(full)))
    print("  skipped:", {k: v for k, v in miss.items() if v})
    print("  wrote case_gaps.csv")
    big = sorted(full, key=lambda r: -abs(r["gap_anchor"]))[:10]
    print("\n  largest anchor moves, and what the NEXT session did:")
    print("  %-6s %-11s %8s %9s %9s"%("sym","anchor","gap%","next%","cum%"))
    for r in big:
        print("  %-6s %-11s %+8.1f %+9.1f %+9.1f"%(
            r["sym"], r["anchor"], r["gap_anchor"], r["gap_next"], r["gap_cum"]))

if __name__ == "__main__":
    main()
