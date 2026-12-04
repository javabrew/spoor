"""PRINT INDIVIDUAL TRACES. Day by day. No aggregates, no averages.

The user: "concentrate less on aggregate and averages and more on individual
spoors". So this prints the actual footprint of single positions - the OI path,
the clip sizes, the ask/bid split per session - and the outcome, so the tracks
can be read directly.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
PANEL = H / "panel_sched.csv"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); meta = {}
for r in csv.DictReader(open(PANEL)):
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = r
    meta[(r["sym"], r["anchor"])] = f(r["gap"])

cand = []
for k, days in CON.items():
    pre = sorted(d for d in days if days[d]["half"] == "PRE")
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 3 or not post: continue
    oi = [f(days[d]["open_interest"]) for d in pre]
    start, peak = oi[0], max(oi); pi = oi.index(peak); build = peak - start
    if build < 300: continue
    rise = [i for i in range(1, len(oi)) if oi[i] > oi[i - 1]]
    bs = pre[max((rise[0] - 1) if rise else 0, 0):pi + 1]
    vol = sum(f(days[d]["volume"]) for d in bs)
    cnt = sum(f(days[d]["count"]) for d in bs)
    if vol <= 0 or cnt <= 0: continue
    attrib = vol / build
    clip = vol / cnt
    a = sum(f(days[d]["ask_volume"]) for d in bs)
    b = sum(f(days[d]["bid_volume"]) for d in bs)
    if a + b <= 0: continue
    p3 = [f(days[d]["open_interest"]) for d in post[:3]]
    drop = (peak - min(p3)) / build
    # score a trace: attributable, big clips, one-sided, and it came off
    if attrib > 1.6 or clip < 15 or drop < 0.5: continue
    cand.append((build * clip, k, dict(build=build, clip=clip, attrib=attrib,
                 ask=a / (a + b), drop=drop, bs=bs, pre=pre, post=post)))
cand.sort(reverse=True)
print(f"  {len(cand)} positions pass: build>=300, volume/build<=1.6, clip>=15, drop>=0.5")
print(f"  showing the {min(N,len(cand))} largest by build x clip\n")

for rank, (_s, k, m) in enumerate(cand[:N], 1):
    sym, anch, con = k
    days = CON[k]
    gap = meta[(sym, anch)]
    r0 = days[m["pre"][0]]
    print("=" * 78)
    print(f"  #{rank}  {sym}  {con}   strike {r0['strike']}  expiry {r0['expiry']}  "
          f"{r0['side']}")
    print(f"      earnings reaction {anch}   gap {gap:+.1f}%   "
          f"spot before {f(r0['spot']):.2f}")
    print(f"      build {m['build']:.0f} contracts   avg clip {m['clip']:.0f}   "
          f"volume/build {m['attrib']:.2f}   ask share {m['ask']:.2f}   "
          f"drop {m['drop']:.2f}")
    print()
    print("      %-12s%8s%8s%8s%7s%7s%8s%8s%9s%8s"
          % ("date", "OI", "dOI", "vol", "cnt", "clip", "askvol", "bidvol", "ask%", "close"))
    show = [d for d in m["pre"] if d >= m["bs"][0]][-12:] + m["post"][:5]
    prev = None
    for d in show:
        r = days[d]
        oi = f(r["open_interest"]); v = f(r["volume"]); c = f(r["count"])
        a = f(r["ask_volume"]); b = f(r["bid_volume"])
        d_oi = "" if prev is None else "%+.0f" % (oi - prev)
        prev = oi
        mark = "  <-- EARNINGS" if r["half"] == "POST" and d == m["post"][0] else ""
        print("      %-12s%8.0f%8s%8.0f%7.0f%7s%8.0f%8.0f%9s%8.2f%s"
              % (d, oi, d_oi, v, c, ("%.0f" % (v / c)) if c else "-", a, b,
                 ("%.2f" % (a / (a + b))) if a + b else "-", f(r["close"]), mark))
    print()
