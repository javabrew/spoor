"""STAGE 1, REDESIGNED LABELS. Identify the spoor. Hindsight permitted.

Replaces identify.py, whose devices had four defects the user caught:
  - PAID used MONEYNESS, not money. `close` is collected, so compute real P&L.
  - EXITED excluded successful WRITERS by construction: a long must exit fast
    after a print or lose to the IV collapse, a writer who is right does
    nothing and lets it expire worthless.
  - ONE ACTOR used an ABSOLUTE clip size, so it measured liquidity not
    concentration.
  - An absolute 100-contract build floor, same defect.
And one the user raised separately: the exit must be judged against the
CHAIN's own unwind, not in absolute terms.

LABELS (all post-event facts allowed - this is identification, not a filter)
  MADE MONEY    real P&L from closes, SIDE-AWARE.
                  long   = (exit - entry) / entry
                  writer = (entry - exit) / entry
                entry  = close on the build's peak-OI session
                exit   = close on the session the position came off, or 0 if
                         the contract expired worthless inside the POST window
  CAME OFF      SIDE-AWARE exit.
                  long   : drop >= 0.50 ABOVE the chain's median drop
                  writer : the build did NOT come off and the option expired
                           out of the money - the writer simply kept it
  UNUSUAL CLIP  (volume/count) >= 2x the case's own median clip
  BIG FOR NAME  build >= 2x the case's median build
  ATTRIBUTABLE  volume / build <= 1.5 over the build sessions, i.e. nearly
                every trade opened a contract, leaving little room for other
                participants to account for the position
  NOT A SPREAD  no other contract, same case and expiry and wing, with a
                comparable build and the OPPOSITE ask-share sign

DESCRIPTORS, never filters: days_before, dte, moneyness, iv, clip, ask share.

Usage:  python3.12 study/spoor/identify2.py [panel.csv]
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
PANEL = H / (sys.argv[1] if len(sys.argv) > 1 else "panel_sched.csv")

def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d

CON = defaultdict(dict); meta = {}
for r in csv.DictReader(open(PANEL)):
    CON[(r["sym"], r["anchor"], r["contract"])][r["date"]] = dict(
        half=r["half"], oi=f(r["open_interest"]), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        c=f(r["close"]), K=f(r["strike"]), side=r["side"], spot=f(r["spot"]),
        exp=r["expiry"], dte=f(r["dte"]))
    meta[(r["sym"], r["anchor"])] = (r["grp"], f(r["gap"]))

RAW = defaultdict(list)
for k, days in CON.items():
    sym, anch, con = k
    pre = sorted(d for d in days if days[d]["half"] == "PRE")
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if len(pre) < 3 or not post: continue
    oi = [days[d]["oi"] for d in pre]
    start, peak = oi[0], max(oi); pi = oi.index(peak); build = peak - start
    if build <= 0 or peak <= 0: continue
    rise = [i for i in range(1, len(oi)) if oi[i] > oi[i - 1]]
    bs = pre[max((rise[0] - 1) if rise else 0, 0):pi + 1]
    vol = sum(days[d]["v"] for d in bs); cnt = sum(days[d]["cnt"] for d in bs)
    a = sum(days[d]["a"] for d in bs); b = sum(days[d]["b"] for d in bs)
    e0 = days[pre[pi]]
    p3 = [days[d]["oi"] for d in post[:3]]
    drop = (peak - min(p3)) / build
    # exit price: close on the post session where OI bottomed in the first 3
    jx = min(range(len(post[:3])), key=lambda j: days[post[j]]["oi"])
    exit_px = days[post[jx]]["c"]
    # did it expire inside the POST window, and in or out of the money?
    expd = [d for d in post if days[d]["dte"] <= 0]
    exp_itm = None
    if expd:
        dd = days[expd[0]]
        exp_itm = (dd["spot"] < dd["K"]) if dd["side"] == "P" else (dd["spot"] > dd["K"])
    RAW[(sym, anch)].append(dict(
        case=(sym, anch), con=con, side=e0["side"], K=e0["K"], exp=e0["exp"],
        build=build, start=start, peak=peak, vol=vol,
        clip=(vol / cnt) if cnt > 0 else None,
        ask=(a / (a + b)) if a + b > 0 else None,
        attrib=(vol / build) if build > 0 else None,
        drop=drop, entry_px=e0["c"], exit_px=exit_px,
        exp_itm=exp_itm, dte=e0["dte"], spot=e0["spot"],
        days_before=len(pre) - 1 - pi,
        mny=round(e0["K"] / e0["spot"], 3) if e0["spot"] else None))

POS = []
for case, legs in RAW.items():
    med_drop = st.median([l["drop"] for l in legs])
    clips = [l["clip"] for l in legs if l["clip"]]
    med_clip = st.median(clips) if clips else None
    med_build = st.median([l["build"] for l in legs])
    byexp = defaultdict(list)
    for l in legs: byexp[(l["exp"], l["side"])].append(l)
    for l in legs:
        bought = l["ask"] is not None and l["ask"] >= 0.60
        written = l["ask"] is not None and l["ask"] <= 0.40
        if not (bought or written): continue
        ep, xp = l["entry_px"], l["exit_px"]
        pnl = None
        if ep and ep > 0:
            if bought:
                pnl = ((0.0 if l["exp_itm"] is False else xp) - ep) / ep
            else:
                pnl = (ep - (0.0 if l["exp_itm"] is False else xp)) / ep
        rel_drop = l["drop"] - med_drop
        came_off = (rel_drop >= 0.50) if bought else \
                   (rel_drop < 0.50 and l["exp_itm"] is False)
        # spread screen: same case+expiry+wing, comparable build, opposite sign
        spread = False
        for o in byexp[(l["exp"], l["side"])]:
            if o["con"] == l["con"] or not o["ask"]: continue
            if 0.6 <= o["build"] / max(l["build"], 1) <= 1.67 and \
               ((bought and o["ask"] <= 0.40) or (written and o["ask"] >= 0.60)):
                spread = True; break
        grp, gap = meta[case]
        POS.append(dict(**l, down=gap < 0, gap=gap, bought=bought, written=written,
            pnl=pnl, rel_drop=rel_drop,
            MADEMONEY=(pnl is not None and pnl > 0),
            CAMEOFF=came_off,
            UNUSUALCLIP=(med_clip and l["clip"] and l["clip"] >= 2 * med_clip),
            BIGFORNAME=(l["build"] >= 2 * med_build),
            ATTRIB=(l["attrib"] is not None and l["attrib"] <= 1.5),
            NOTSPREAD=(not spread)))

allc = len(meta)
print(f"  {PANEL.name}: {allc} cases, {len(CON):,} contracts")
print(f"  signed positions with an OI build: {len(POS):,} in "
      f"{len({p['case'] for p in POS})} cases\n")
print("  %-42s%10s%8s%8s" % ("label", "positions", "cases", "% pos"))
for lbl, key in (("MADE MONEY   (real P&L, side-aware)", "MADEMONEY"),
                 ("CAME OFF     (side-aware, vs chain median)", "CAMEOFF"),
                 ("UNUSUAL CLIP (>=2x the case median clip)", "UNUSUALCLIP"),
                 ("BIG FOR NAME (>=2x the case median build)", "BIGFORNAME"),
                 ("ATTRIBUTABLE (volume/build <= 1.5)", "ATTRIB"),
                 ("NOT A SPREAD", "NOTSPREAD")):
    g = [p for p in POS if p[key]]
    print("  %-42s%10d%8d%7.0f%%" % (lbl, len(g), len({p['case'] for p in g}),
                                     100 * len(g) / max(len(POS), 1)))

print("\n  THE IDENTIFICATION LADDER")
def rung(lbl, keys):
    g = [p for p in POS if all(p[k] for k in keys)]
    cs = {p["case"] for p in g}
    nb = sum(1 for p in g if p["bought"]); nw = len(g) - nb
    print("  %-40s%7d pos%6d cases   %4d bought / %4d written"
          % (lbl, len(g), len(cs), nb, nw))
    return g
rung("MADE MONEY", ["MADEMONEY"])
rung("+ CAME OFF", ["MADEMONEY", "CAMEOFF"])
rung("+ ATTRIBUTABLE", ["MADEMONEY", "CAMEOFF", "ATTRIB"])
rung("+ UNUSUAL CLIP", ["MADEMONEY", "CAMEOFF", "ATTRIB", "UNUSUALCLIP"])
rung("+ BIG FOR NAME", ["MADEMONEY", "CAMEOFF", "ATTRIB", "UNUSUALCLIP", "BIGFORNAME"])
core = rung("+ NOT A SPREAD  <- THE IDENTIFIED SET",
            ["MADEMONEY", "CAMEOFF", "ATTRIB", "UNUSUALCLIP", "BIGFORNAME", "NOTSPREAD"])

if core:
    print(f"\n  IDENTIFIED: {len(core)} positions in {len({p['case'] for p in core})}"
          f" of {allc} cases ({100*len({p['case'] for p in core})/allc:.0f}%)")
    print("\n  %-16s%7s%8s%10s%11s" % ("cell", "n", "cases", "%DOWN", "mean gap"))
    base = sum(1 for c in meta if meta[c][1] < 0) / allc
    for wing in ("P", "C"):
        for lbl2, key2 in (("bought", "bought"), ("written", "written")):
            g = [p for p in core if p["side"] == wing and p[key2]]
            if not g: continue
            d = sum(1 for p in g if p["down"])
            print("  %-16s%7d%8d%9.0f%%%+10.1f%%"
                  % ("%s %s" % ("put" if wing == "P" else "call", lbl2),
                     len(g), len({p['case'] for p in g}), 100 * d / len(g),
                     st.mean(p["gap"] for p in g)))
    print("  %-16s%7s%8d%9.0f%%" % ("POOL BASE", "", allc, 100 * base))
    print("\n  DESCRIPTORS of the identified set (never used as filters)")
    for fld, lbl3 in (("build", "OI build (contracts)"), ("clip", "avg clip size"),
                      ("attrib", "volume / build"), ("ask", "ask share"),
                      ("dte", "days to expiry at entry"), ("mny", "strike / spot"),
                      ("days_before", "sessions before the print"),
                      ("pnl", "realised P&L (x entry premium)")):
        v = [p[fld] for p in core if p[fld] is not None]
        if v: print("    %-28s median %8.2f   10th %8.2f   90th %8.2f"
                    % (lbl3, st.median(v), sorted(v)[int(.1*len(v))],
                       sorted(v)[int(.9*len(v))]))

print("\n\n  ================ FINDING THE TRACE ================")
print("  Any cell containing MADE MONEY is circular for direction - a bought")
print("  put only pays if the stock fell. And for a WRITER, 'made money' is")
print("  satisfied by the ORDINARY outcome: an OTM option expiring worthless.")
print("  So the trace must be sought on BEHAVIOUR alone.\n")

BEH = ["CAMEOFF", "ATTRIB", "UNUSUALCLIP", "BIGFORNAME", "NOTSPREAD"]
beh = [p for p in POS if all(p[k] for k in BEH)]
print(f"  behaviour-only identified: {len(beh)} positions in "
      f"{len({p['case'] for p in beh})} cases")
nb = sum(1 for p in beh if p["bought"])
print(f"    {nb} bought / {len(beh)-nb} written")
base = sum(1 for c in meta if meta[c][1] < 0) / allc
print(f"    pool base rate {100*base:.0f}% DOWN\n")

print("  THE 2x2 ON BEHAVIOUR ALONE (one vote per case, largest build)")
print("  %-16s%7s%8s%10s%11s%12s" % ("cell", "pos", "cases", "%DOWN", "vs base", "mean gap"))
for wing in ("P", "C"):
    for lbl2, key2 in (("bought", "bought"), ("written", "written")):
        g = [p for p in beh if p["side"] == wing and p[key2]]
        if len(g) < 3: continue
        bycase = {}
        for p in g:
            c = p["case"]
            if c not in bycase or p["build"] > bycase[c]["build"]: bycase[c] = p
        rows = list(bycase.values())
        d = sum(1 for p in rows if p["down"])
        print("  %-16s%7d%8d%9.0f%%%+9.0f pt%+11.1f%%"
              % ("%s %s" % ("put" if wing == "P" else "call", lbl2), len(g),
                 len(rows), 100*d/len(rows), 100*(d/len(rows)-base),
                 st.mean(p["gap"] for p in rows)))

print("\n  WHAT SEPARATES the behaviour-identified from everything else?")
rest = [p for p in POS if not all(p[k] for k in BEH)]
print("  %-30s%14s%14s%9s" % ("descriptor", "identified", "all others", "ratio"))
for fld, lbl3 in (("build", "OI build"), ("clip", "avg clip size"),
                  ("attrib", "volume / build"), ("ask", "ask share"),
                  ("dte", "days to expiry"), ("mny", "strike / spot"),
                  ("days_before", "sessions before print"),
                  ("rel_drop", "drop vs chain median")):
    a = [p[fld] for p in beh if p[fld] is not None]
    b = [p[fld] for p in rest if p[fld] is not None]
    if not a or not b: continue
    ma, mb = st.median(a), st.median(b)
    print("  %-30s%14.2f%14.2f%9s" % (lbl3, ma, mb,
          ("%.2fx" % (ma/mb)) if mb else "-"))

print("\n  TIMING - when do the identified builds peak?")
for lo, hi, l in ((0,0,'the eve (0 sessions)'),(1,2,'1-2 sessions'),
                  (3,5,'3-5 sessions'),(6,10,'6-10 sessions'),(11,99,'11+ sessions')):
    g = [p for p in beh if lo <= p["days_before"] <= hi]
    if not g: continue
    bycase = {}
    for p in g:
        c = p["case"]
        if c not in bycase or p["build"] > bycase[c]["build"]: bycase[c] = p
    rows = list(bycase.values())
    d = sum(1 for p in rows if p["down"])
    nbq = sum(1 for p in rows if p["bought"])
    print("    %-22s%5d cases   %3.0f%% DOWN (base %2.0f%%)   %d bought / %d written"
          % (l, len(rows), 100*d/len(rows), 100*base, nbq, len(rows)-nbq))
