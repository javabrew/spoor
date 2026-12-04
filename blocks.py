"""INDIVIDUAL BLOCKS, classified, split GAPPED UP vs GAPPED DOWN.

The user: "concentrate less on aggregate and averages and more on individual
spoors" / "Also split GAPPED up and GAPPED down".

Reading actual tracks showed the signature is NOT gradual accumulation. It is a
SINGLE ENORMOUS PRINT - clip size 50-1000x the chain norm - and three of the
five largest were on the BID with open interest FALLING, i.e. somebody getting
OUT before the event. A framework that only looks for builds cannot see that.

So: find individual BLOCKS and classify each one four ways.

  BLOCK      one contract-session, volume >= VMIN, and clip (volume/count)
             >= CMULT x the case's own median clip
  SIDE       ask-side (buyer lifted the offer) or bid-side (seller hit the bid)
  OPEN/CLOSE from the OI change on the FOLLOWING session - the feed books open
             interest with a one-session lag, so dOI = OI(d+1) - OI(d)

    ask + OI up    = BOUGHT TO OPEN     bullish on calls, bearish on puts
    bid + OI down  = SOLD TO CLOSE      dropping an existing position
    bid + OI up    = WRITTEN TO OPEN    bearish on calls, bullish on puts
    ask + OI down  = BOUGHT TO CLOSE    buying back a short

ZERO OPEN INTEREST IS TREATED AS MISSING. The AEO track flickers
20,106 -> 0 -> 20,107 -> 0; those zeros are absent readings, not closed
positions, and taking them literally invents enormous builds and drops.

Usage:  python3.12 study/spoor/blocks.py [vmin] [cmult]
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
VMIN = float(sys.argv[1]) if len(sys.argv) > 1 else 500
CMULT = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
NEAR = 10          # blocks within this many sessions before the print

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); meta = {}
zero = tot = 0
for r in csv.DictReader(open(H / "panel_sched.csv")):
    oi = f(r["open_interest"])
    tot += 1
    if oi <= 0:
        zero += 1
        oi = None                                   # MISSING, not zero
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=oi, v=f(r["volume"]), cnt=f(r["count"]),
        a=f(r["ask_volume"]), b=f(r["bid_volume"]), c=f(r["close"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]))
    meta[(r["sym"], r["anchor"])] = f(r["gap"])
print(f"  rows {tot:,}   open_interest <= 0 treated as MISSING: {zero:,} "
      f"({100*zero/tot:.1f}%)")

# the case's own median clip, from all its pre-event contract-sessions
medclip = {}
allsess = defaultdict(set)
for (sym, anch, con), days in CON.items():
    cl = [d["v"] / d["cnt"] for d in days.values()
          if d["half"] == "PRE" and d["cnt"] > 0 and d["v"] > 0]
    medclip.setdefault((sym, anch), []).extend(cl)
    for d, rr in days.items():
        if rr["half"] == "PRE": allsess[(sym, anch)].add(d)
medclip = {k: st.median(v) for k, v in medclip.items() if v}

BLK = defaultdict(list)
for (sym, anch, con), days in CON.items():
    case = (sym, anch)
    mc = medclip.get(case)
    if not mc: continue
    pre = sorted(d for d in days if days[d]["half"] == "PRE")
    order = sorted(allsess[case])
    for i, d in enumerate(pre):
        rr = days[d]
        if rr["v"] < VMIN or rr["cnt"] <= 0: continue
        clip = rr["v"] / rr["cnt"]
        if clip < CMULT * mc: continue
        j = order.index(d) if d in order else None
        if j is None or len(order) - 1 - j > NEAR: continue   # near the print
        # dOI on the FOLLOWING session (one-session booking lag)
        nxt = [x for x in sorted(days) if x > d]
        doi = None
        if nxt and days[nxt[0]]["oi"] is not None and rr["oi"] is not None:
            doi = days[nxt[0]]["oi"] - rr["oi"]
        if doi is None: continue
        tot_s = rr["a"] + rr["b"]
        if tot_s <= 0: continue
        ask = rr["a"] / tot_s
        if 0.35 < ask < 0.65: continue                        # not one-sided
        kind = ("BOUGHT TO OPEN" if (ask >= 0.65 and doi > 0) else
                "BOUGHT TO CLOSE" if (ask >= 0.65 and doi < 0) else
                "WRITTEN TO OPEN" if (ask <= 0.35 and doi > 0) else
                "SOLD TO CLOSE")
        BLK[case].append(dict(con=con, date=d, side=rr["side"], v=rr["v"],
            clip=clip, mult=clip / mc, ask=ask, doi=doi, kind=kind,
            sess_before=len(order) - 1 - j, K=rr["K"], spot=rr["spot"],
            dte=rr["dte"], close=rr["c"]))

UP = {c for c in meta if meta[c] > 0}; DN = {c for c in meta if meta[c] < 0}
print(f"  cases: {len(UP)} GAPPED UP, {len(DN)} GAPPED DOWN")
nb = sum(len(v) for v in BLK.values())
print(f"  BLOCKS (vol>={VMIN:.0f}, clip>={CMULT:.0f}x the case median, "
      f"one-sided, within {NEAR} sessions): {nb} in {len(BLK)} cases\n")

print("  RATE OF EACH BLOCK TYPE, by outcome - never pooled")
print("  %-16s%-18s%12s%12s%10s" % ("wing", "block type", "UP cases", "DOWN cases", "ratio"))
for wing in ("P", "C"):
    for kind in ("BOUGHT TO OPEN", "SOLD TO CLOSE", "WRITTEN TO OPEN", "BOUGHT TO CLOSE"):
        cu = len({c for c, v in BLK.items() if c in UP
                  and any(b["side"] == wing and b["kind"] == kind for b in v)})
        cd = len({c for c, v in BLK.items() if c in DN
                  and any(b["side"] == wing and b["kind"] == kind for b in v)})
        if cu + cd < 4: continue
        ru, rd = cu / len(UP), cd / len(DN)
        print("  %-16s%-18s%7d/%-4d%7d/%-4d%9s"
              % ("put" if wing == "P" else "call", kind, cu, len(UP), cd, len(DN),
                 ("%.2fx" % (rd / ru)) if ru > 0 else "-"))
print("\n  ratio = P(block | DOWN) / P(block | UP).  >1 means the block")
print("  appears more often before DOWN gaps, <1 more often before UP gaps.")

print("\n\n  ######## GAPPED DOWN, ON ITS OWN ########")
print("  179 cases. The bearish spoor, studied without reference to UP cases.\n")
for seg, cases, lbl in ((DN, DN, "GAPPED DOWN"), (UP, UP, "GAPPED UP")):
    if lbl == "GAPPED UP":
        print("\n\n  ######## GAPPED UP, ON ITS OWN ########")
        print("  369 cases. The bullish spoor, studied separately.\n")
    bl = [(c, b) for c, v in BLK.items() if c in cases for b in v]
    print("  %d blocks in %d of %d cases (%.0f%%)"
          % (len(bl), len({c for c, _ in bl}), len(cases),
             100 * len({c for c, _ in bl}) / len(cases)))
    print("\n  block types present, by share of this segment's blocks")
    cnt = defaultdict(int)
    for _c, b in bl:
        cnt[(b["side"], b["kind"])] += 1
    for (sd, kd), n in sorted(cnt.items(), key=lambda kv: -kv[1]):
        print("    %-5s %-18s %5d  %4.0f%%"
              % ("put" if sd == "P" else "call", kd, n, 100 * n / len(bl)))
    print("\n  THE TEN LARGEST INDIVIDUAL BLOCKS in this segment")
    print("  %-7s%-11s%-13s%7s%7s%8s%7s%6s%7s  %s"
          % ("sym", "date", "contract", "vol", "clip", "x med", "ask%", "dOI", "sess", "kind"))
    bl.sort(key=lambda t: -t[1]["v"])
    for c, b in bl[:10]:
        print("  %-7s%-11s%-13s%7.0f%7.0f%8.0f%7.2f%6.0f%7d  %s"
              % (c[0], b["date"], b["con"][-9:], b["v"], b["clip"], b["mult"],
                 b["ask"], b["doi"], b["sess_before"], b["kind"]))
    print("\n  gap of those ten: " +
          "  ".join("%+.0f%%" % meta[c] for c, _ in bl[:10]))

print("\n\n  ######## IS THE ALL-CALLS PATTERN REAL? ########")
print("  wing split of blocks by SIZE, each segment on its own\n")
print("  %-14s%8s%9s%9s%10s%9s%9s%9s"
      % ("block size", "DOWN n", "DOWN put", "DOWN call", "", "UP n", "UP put", "UP call"))
for lo, lbl in ((500, ">=500"), (2000, ">=2k"), (5000, ">=5k"),
                (10000, ">=10k"), (25000, ">=25k")):
    row = []
    for cases in (DN, UP):
        bl = [b for c, v in BLK.items() if c in cases for b in v if b["v"] >= lo]
        if not bl: row.append((0, 0, 0)); continue
        npq = sum(1 for b in bl if b["side"] == "P")
        row.append((len(bl), npq, len(bl) - npq))
    d, u = row
    print("  %-14s%8d%8.0f%%%9.0f%%%10s%9d%8.0f%%%9.0f%%"
          % (lbl, d[0], 100*d[1]/max(d[0],1), 100*d[2]/max(d[0],1), "",
             u[0], 100*u[1]/max(u[0],1), 100*u[2]/max(u[0],1)))

print("\n  and the CALL blocks before DOWN gaps - opened or closed?")
for lo, lbl in ((500, ">=500"), (5000, ">=5k"), (25000, ">=25k")):
    bl = [b for c, v in BLK.items() if c in DN for b in v
          if b["v"] >= lo and b["side"] == "C"]
    if not bl: continue
    k = defaultdict(int)
    for b in bl: k[b["kind"]] += 1
    print("    %-8s n=%-5d " % (lbl, len(bl)) +
          "  ".join("%s %.0f%%" % (kk.replace(" TO ", "/"), 100*vv/len(bl))
                    for kk, vv in sorted(k.items(), key=lambda t: -t[1])))
print("\n  same for PUT blocks before DOWN gaps")
for lo, lbl in ((500, ">=500"), (5000, ">=5k")):
    bl = [b for c, v in BLK.items() if c in DN for b in v
          if b["v"] >= lo and b["side"] == "P"]
    if not bl: continue
    k = defaultdict(int)
    for b in bl: k[b["kind"]] += 1
    print("    %-8s n=%-5d " % (lbl, len(bl)) +
          "  ".join("%s %.0f%%" % (kk.replace(" TO ", "/"), 100*vv/len(bl))
                    for kk, vv in sorted(k.items(), key=lambda t: -t[1])))

print("\n\n  ######## SEVERAL OR MANY BLOCKS vs A SINGLE ONE ########")
print("  the trace may be a SEQUENCE, not one print. Count blocks per case.\n")
for cases, lbl in ((DN, "GAPPED DOWN"), (UP, "GAPPED UP")):
    print("  %s  (%d cases)" % (lbl, len(cases)))
    print("    %-14s%8s%8s%11s%11s%12s"
          % ("blocks/case", "cases", "% seg", "call share", "written", "med clip x"))
    for lo, hi, l in ((0,0,'none'),(1,1,'1 block'),(2,3,'2-3'),(4,8,'4-8'),(9,999,'9+')):
        cs = [c for c in cases if lo <= len(BLK.get(c, [])) <= hi]
        if not cs: continue
        bl = [b for c in cs for b in BLK.get(c, [])]
        if not bl:
            print("    %-14s%8d%7.0f%%%11s%11s%12s"
                  % (l, len(cs), 100*len(cs)/len(cases), "-", "-", "-")); continue
        nc = sum(1 for b in bl if b["side"] == "C")
        nw = sum(1 for b in bl if "WRITTEN" in b["kind"])
        print("    %-14s%8d%7.0f%%%10.0f%%%10.0f%%%11.0fx"
              % (l, len(cs), 100*len(cs)/len(cases), 100*nc/len(bl),
                 100*nw/len(bl), st.median(b["mult"] for b in bl)))
    print()

print("  DOES BLOCK COUNT ITSELF SEPARATE UP FROM DOWN?")
print("  %-14s%10s%10s%12s" % ("blocks/case", "DOWN", "UP", "%DOWN"))
for lo, hi, l in ((0,0,'none'),(1,1,'1'),(2,3,'2-3'),(4,8,'4-8'),(9,20,'9-20'),(21,999,'21+')):
    d = sum(1 for c in DN if lo <= len(BLK.get(c, [])) <= hi)
    u = sum(1 for c in UP if lo <= len(BLK.get(c, [])) <= hi)
    if d + u < 5: continue
    print("  %-14s%10d%10d%11.0f%%" % (l, d, u, 100*d/(d+u)))
print("  pool: %.0f%% DOWN" % (100*len(DN)/(len(DN)+len(UP))))

print("\n  AND WITHIN A CASE - are the blocks ONE-SIDED or mixed?")
print("  %-18s%10s%10s%12s" % ("case's blocks", "DOWN", "UP", "%DOWN"))
for lbl2, test in (("all calls", lambda v: all(b["side"]=="C" for b in v)),
                   ("all puts", lambda v: all(b["side"]=="P" for b in v)),
                   ("mixed wings", lambda v: len({b["side"] for b in v})==2),
                   ("all WRITTEN", lambda v: all("WRITTEN" in b["kind"] for b in v)),
                   ("all BOUGHT/OPEN", lambda v: all(b["kind"]=="BOUGHT TO OPEN" for b in v))):
    d = sum(1 for c in DN if BLK.get(c) and len(BLK[c])>=2 and test(BLK[c]))
    u = sum(1 for c in UP if BLK.get(c) and len(BLK[c])>=2 and test(BLK[c]))
    if d + u < 5: continue
    print("  %-18s%10d%10d%11.0f%%" % (lbl2, d, u, 100*d/(d+u)))

print("\n\n  ######## GAPPED DOWN: LONG PUTS vs SHORT CALLS, SEPARATELY ########")
print("  the two bearish expressions, each studied on its own, by block size.")
print("  contrast is the SAME block type's rate in the UP segment.\n")
for kind, wing, lbl in (("BOUGHT TO OPEN", "P", "LONG PUTS  (puts bought to open)"),
                        ("WRITTEN TO OPEN", "C", "SHORT CALLS (calls written to open)")):
    print("  %s" % lbl)
    print("    %-12s%12s%12s%10s%11s%11s%10s"
          % ("size", "DOWN cases", "UP cases", "rate D", "rate U", "ratio", "med clipx"))
    for lo, l in ((500, ">=500"), (2000, ">=2k"), (5000, ">=5k"),
                  (10000, ">=10k"), (25000, ">=25k")):
        cd = {c for c, v in BLK.items() if c in DN
              and any(b["side"] == wing and b["kind"] == kind and b["v"] >= lo for b in v)}
        cu = {c for c, v in BLK.items() if c in UP
              and any(b["side"] == wing and b["kind"] == kind and b["v"] >= lo for b in v)}
        if len(cd) + len(cu) < 4: continue
        rd, ru = len(cd) / len(DN), len(cu) / len(UP)
        bl = [b for c, v in BLK.items() if c in DN
              for b in v if b["side"] == wing and b["kind"] == kind and b["v"] >= lo]
        print("    %-12s%12d%12d%9.1f%%%10.1f%%%11s%10s"
              % (l, len(cd), len(cu), 100 * rd, 100 * ru,
                 ("%.2fx" % (rd / ru)) if ru > 0 else "-",
                 ("%.0fx" % st.median(b["mult"] for b in bl)) if bl else "-"))
    print()

print("  DO THEY OVERLAP?  cases with a >=5k bearish block, DOWN segment")
lp = {c for c, v in BLK.items() if c in DN and any(
      b["side"] == "P" and b["kind"] == "BOUGHT TO OPEN" and b["v"] >= 5000 for b in v)}
sc = {c for c, v in BLK.items() if c in DN and any(
      b["side"] == "C" and b["kind"] == "WRITTEN TO OPEN" and b["v"] >= 5000 for b in v)}
lpu = {c for c, v in BLK.items() if c in UP and any(
      b["side"] == "P" and b["kind"] == "BOUGHT TO OPEN" and b["v"] >= 5000 for b in v)}
scu = {c for c, v in BLK.items() if c in UP and any(
      b["side"] == "C" and b["kind"] == "WRITTEN TO OPEN" and b["v"] >= 5000 for b in v)}
print("    long puts only   %3d DOWN   %3d UP" % (len(lp - sc), len(lpu - scu)))
print("    short calls only %3d DOWN   %3d UP" % (len(sc - lp), len(scu - lpu)))
print("    BOTH             %3d DOWN   %3d UP" % (len(lp & sc), len(lpu & scu)))
print("    EITHER           %3d/%d = %.0f%% of DOWN   %3d/%d = %.0f%% of UP"
      % (len(lp | sc), len(DN), 100*len(lp | sc)/len(DN),
         len(lpu | scu), len(UP), 100*len(lpu | scu)/len(UP)))

print("\n  TIMING and MONEYNESS of the two, DOWN segment, >=5k blocks")
print("    %-14s%10s%12s%14s%12s" % ("expression", "n blocks", "med sess", "med strike/spot", "med vol"))
for kind, wing, l in (("BOUGHT TO OPEN", "P", "long puts"),
                      ("WRITTEN TO OPEN", "C", "short calls")):
    bl = [b for c, v in BLK.items() if c in DN for b in v
          if b["side"] == wing and b["kind"] == kind and b["v"] >= 5000]
    if not bl: continue
    mn = [b["K"] / b["spot"] for b in bl if b["spot"]]
    print("    %-14s%10d%12.0f%14.2f%12.0f"
          % (l, len(bl), st.median(b["sess_before"] for b in bl),
             st.median(mn) if mn else 0, st.median(b["v"] for b in bl)))

print("\n\n  ######## IS THE SHORT-CALL EFFECT ACROSS THE BOARD? ########")
for lo, l in ((2000, ">=2k"), (5000, ">=5k"), (10000, ">=10k")):
    cd = {c for c, v in BLK.items() if c in DN and any(
          b["side"] == "C" and b["kind"] == "WRITTEN TO OPEN" and b["v"] >= lo for b in v)}
    cu = {c for c, v in BLK.items() if c in UP and any(
          b["side"] == "C" and b["kind"] == "WRITTEN TO OPEN" and b["v"] >= lo for b in v)}
    nd = defaultdict(int); nu = defaultdict(int)
    for s, _a in cd: nd[s] += 1
    for s, _a in cu: nu[s] += 1
    print("\n  %s short-call blocks: %d DOWN cases in %d names, %d UP cases in %d names"
          % (l, len(cd), len(nd), len(cu), len(nu)))
    top = sorted(nd.items(), key=lambda kv: -kv[1])[:6]
    print("    most frequent names on the DOWN side: " +
          "  ".join("%s=%d" % kv for kv in top))
    print("    DOWN cases from the single most frequent name: %d of %d (%.0f%%)"
          % (top[0][1], len(cd), 100 * top[0][1] / len(cd)) if top else "")
    # leave-one-name-out: the worst case for the ratio
    base_d, base_u = len(DN), len(UP)
    worst = None
    for s in set(nd) | set(nu):
        dd = {c for c in DN if c[0] != s}; uu = {c for c in UP if c[0] != s}
        cdx = len({c for c in cd if c[0] != s}); cux = len({c for c in cu if c[0] != s})
        if not uu or cux == 0: continue
        r = (cdx / len(dd)) / (cux / len(uu))
        if worst is None or r < worst[1]: worst = (s, r, cdx, cux)
    full = (len(cd) / base_d) / (len(cu) / base_u) if cu else None
    print("    ratio with ALL names: %.2fx" % full if full else "")
    if worst:
        print("    worst leave-one-name-out: drop %-6s -> %.2fx  (%d DOWN / %d UP cases left)"
              % (worst[0], worst[1], worst[2], worst[3]))
    # how many names show it at all, both sides
    print("    names with a DOWN case only: %d   UP only: %d   both: %d"
          % (len(set(nd) - set(nu)), len(set(nu) - set(nd)), len(set(nd) & set(nu))))
