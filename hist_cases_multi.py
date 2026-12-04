"""Case list for the multi-year DAILY pull, 2023-2026.

Same construction as hist_cases.py: point-in-time-adjusted market cap, 8-K
item 2.02 acceptance time setting the anchor, filing-level 24h dedup, split
rejection. Extended to every year the daily candles reach.

Usage: python3.12 hist_cases_multi.py 2025 [2023 ...]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone

H = pathlib.Path(SPOOR_HOME)
LO, HI = 1e9, 100e9
WINDOW = 30            # DATA window: sessions of OI history to pull, so a
                       # contract carries enough history to STATE the
                       # dormancy clause. Run 1 used 10 and 54% of contracts
                       # were arithmetically incapable of firing.
FIRE_WINDOW = 10       # THE CLAUSE WINDOW, FROZEN. The build day must fall
                       # in the 10 sessions before the anchor. Widening the
                       # data window must NOT widen this - the scorer takes
                       # pre[-FIRE_WINDOW:] and nothing else.
POST = 2               # sessions after, for the "it stuck" clause
CLUSTER_H = 24
SPLIT_FLOOR = 0.60

def anchor_from(ev, acc):
    a = ev
    if acc:
        try:
            tt = datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(
                 timezone(timedelta(hours=-5)))
            a = tt.date() + timedelta(days=1) if tt.hour >= 16 else tt.date()
        except Exception: a = ev + timedelta(days=1)
    else: a = ev + timedelta(days=1)
    while a.weekday() >= 5: a += timedelta(days=1)
    return a

def split_like(g):
    if abs(g) >= SPLIT_FLOOR: return True
    for n in range(2, 41):
        for r in (1.0/n - 1.0, n - 1.0):
            if abs(g - r) < 0.02: return True
    return False

def main(years):
    mc = json.load(open(H/"mcap.json")); cal = json.load(open(H/"data/earn_cal.json"))
    eq = json.load(open(H/"broad_daily.json"))   # 3,447 names vs 1,187; same date span
    # THE universe gate: $1-100B AND vol20 >= 2000, already resolved by
    # build_universe.py. Without this the cap band alone admits names with
    # untradeable chains.
    band = set(json.load(open(H/"universe_band.json")))
    # The October-2026 playground is the IN-SAMPLE set the rule was built on.
    # Flag, never silently re-score.
    import csv as _csv
    try:
        INS = {(r["sym"], r["anchor"]) for r in
               _csv.DictReader(open(H/"playground_cases.csv"))}
    except Exception:
        INS = set()
    def close(s, d):
        v = eq.get(s, {}).get(d)
        return (float(v[0]) if isinstance(v, list) else float(v)) if v is not None else None
    out, rej = [], Counter()
    for sym, rec in cal.items():
        ser = eq.get(sym)
        if not ser: rej["no price history"] += 1; continue
        if sym not in band: rej["not in gated universe"] += 1; continue
        cap_now = mc.get(sym)
        if not cap_now: rej["no market cap"] += 1; continue
        sess = sorted(ser); last = close(sym, sess[-1])
        evs = sorted([e for e in rec.get("ev", []) if e and e[0]],
                     key=lambda e: (e[1] if len(e) > 1 and e[1] else e[0]))
        merged, i = [], 0
        while i < len(evs):
            j = i
            while j + 1 < len(evs):
                a = evs[j][1] if len(evs[j]) > 1 else ""
                b = evs[j+1][1] if len(evs[j+1]) > 1 else ""
                if not a or not b: break
                try:
                    da = datetime.fromisoformat(a.replace("Z", "+00:00"))
                    db = datetime.fromisoformat(b.replace("Z", "+00:00"))
                except Exception: break
                if (db - da).total_seconds() > CLUSTER_H*3600: break
                j += 1
            merged.append(evs[j]); i = j + 1
        for e in merged:
            if e[0][:4] not in years: continue
            try: ev = date.fromisoformat(e[0])
            except Exception: continue
            a = anchor_from(ev, e[1] if len(e) > 1 else "")
            ai = a.isoformat()
            if ai not in sess: rej["anchor not a session"] += 1; continue
            k = sess.index(ai)
            if k < WINDOW or k + POST >= len(sess): rej["window not available"] += 1; continue
            pre = sess[k-WINDOW:k]
            c0, c1 = close(sym, pre[-1]), close(sym, sess[k])
            if not c0 or not c1: rej["missing close"] += 1; continue
            cap = cap_now * c0 / last if last else None
            if not cap or not (LO <= cap <= HI): rej["outside $1-100B"] += 1; continue
            g = c1/c0 - 1
            if split_like(g): rej["looks like a split"] += 1; continue
            out.append({"sym": sym, "anchor": ai, "ev": e[0],
                        "insample": (sym, ai) in INS,
                        "fire_window": pre[-FIRE_WINDOW:],
                        "acc": e[1] if len(e) > 1 else "",
                        "pre": pre, "post": sess[k+1:k+1+POST],
                        "spot": c0, "gap": round(100*g, 2),
                        "cap": round(cap/1e9, 1)})
    seen, ded = set(), []
    for x in sorted(out, key=lambda x: (x["sym"], x["anchor"], x["acc"] or "9")):
        if (x["sym"], x["anchor"]) in seen: continue
        seen.add((x["sym"], x["anchor"])); ded.append(x)
    def seg(g):
        return ("UP10" if g >= 10 else "UP_SOME" if g >= 3 else "FLAT" if g > -3
                else "DN_SOME" if g > -10 else "DOWN10")
    c = Counter(seg(x["gap"]) for x in ded)
    nins = sum(1 for x in ded if x["insample"])
    print("  %d cases across %s   (%d are IN-SAMPLE playground cases, flagged)"
          % (len(ded), ",".join(sorted(years)), nins))
    print("  %d names, %d distinct anchor dates"
          % (len({x['sym'] for x in ded}), len({x['anchor'] for x in ded})))
    for b in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
        print("    %-9s %5d  %5.1f%%" % (b, c[b], 100*c[b]/len(ded)))
    print("  rejected: %s" % dict(rej.most_common(8)))
    dst = H/("hist_cases_%s.json" % "_".join(sorted(years)))
    dst.write_text(json.dumps(ded, indent=1))
    print("  wrote %s" % dst.name)

if __name__ == "__main__":
    main(set(sys.argv[1:]) or {"2025"})
