"""EVERY gapped-down name, one at a time. Spoors are not averages.

For each case: the most striking pre-event block, its delta, how extreme the
execution was, and - the fact no average has shown - WHETHER THE POSITION WAS
STILL OPEN WHEN THE ANNOUNCEMENT LANDED. A block opened and closed beforehand
was never a bet on the event.

HELD = the contract's open interest at the last pre-event session is still at
least 70% of its peak. CLOSED EARLY = it fell away before the print.
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, math, pathlib, statistics as st, sys
from collections import defaultdict
H = pathlib.Path(SPOOR_HOME)
R = 0.04
def f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d
def N(x): return 0.5*(1.0+math.erf(x/math.sqrt(2.0)))
def delta(side, S, K, iv, dte):
    if not (S>0 and K>0 and iv>0 and dte>0): return None
    T = dte/365.0
    try: d1 = (math.log(S/K)+(R+0.5*iv*iv)*T)/(iv*math.sqrt(T))
    except (ValueError, ZeroDivisionError): return None
    return N(d1) if side=="C" else N(d1)-1.0

CON = defaultdict(dict); gap = {}
for r in csv.DictReader(open(H/"panel_sched.csv")):
    if r["grp"] != "EARN_GAP_DOWN": continue
    oi = f(r["open_interest"])
    CON[(r["sym"],r["anchor"],r["contract"])][r["date"]] = dict(
        half=r["half"], oi=(oi if oi>0 else None), v=f(r["volume"]),
        cnt=f(r["count"]), a=f(r["ask_volume"]), b=f(r["bid_volume"]),
        K=f(r["strike"]), side=r["side"], spot=f(r["spot"]), dte=f(r["dte"]),
        iv=f(r["imp_volatility"]), c=f(r["close"]))
    gap[(r["sym"],r["anchor"])] = f(r["gap"])

clips = defaultdict(list); sess = defaultdict(set)
for k, days in CON.items():
    for d, rr in days.items():
        if rr["half"]!="PRE": continue
        sess[(k[0],k[1])].add(d)
        if rr["cnt"]>0 and rr["v"]>0: clips[(k[0],k[1])].append(rr["v"]/rr["cnt"])
medclip = {k: st.median(v) for k,v in clips.items() if v}

BLK = defaultdict(list)
for (sym,anch,con), days in CON.items():
    case=(sym,anch); mc=medclip.get(case)
    if not mc: continue
    order=sorted(sess[case])
    pre=[d for d in sorted(days) if days[d]["half"]=="PRE"]
    ois=[days[d]["oi"] for d in pre if days[d]["oi"] is not None]
    peak=max(ois) if ois else None
    last=ois[-1] if ois else None
    held = (peak and last and last >= 0.70*peak)
    for d in pre:
        rr=days[d]
        if rr["v"]<500 or rr["cnt"]<=0: continue
        cl=rr["v"]/rr["cnt"]
        if cl<5*mc: continue
        if d not in order or len(order)-1-order.index(d)>10: continue
        nx=[x for x in sorted(days) if x>d]
        if not nx or days[nx[0]]["oi"] is None or rr["oi"] is None: continue
        doi=days[nx[0]]["oi"]-rr["oi"]
        tt=rr["a"]+rr["b"]
        if tt<=0: continue
        ak=rr["a"]/tt
        if 0.35<ak<0.65: continue
        bq=ak>=0.65
        kind=("LONG " if bq and doi>0 else "SHORT " if (not bq and doi>0)
              else "SOLDCL " if (not bq and doi<0) else "BUYCL ")+("P" if rr["side"]=="P" else "C")
        BLK[case].append(dict(con=con, date=d, v=rr["v"], mult=cl/mc, kind=kind,
            delta=delta(rr["side"],rr["spot"],rr["K"],rr["iv"],rr["dte"]),
            iv=rr["iv"], dte=rr["dte"], K=rr["K"], spot=rr["spot"],
            prem=rr["v"]*rr["c"]*100, sb=len(order)-1-order.index(d),
            held=bool(held), score=rr["v"]*(cl/mc)))

cases=sorted(gap)
print(f"  EVERY GAPPED-DOWN CASE, one line each.  {len(cases)} cases\n")
print("  %-6s%-11s%6s  %-8s%-11s%7s%7s%7s%7s%6s%5s%7s"
      % ("sym","anchor","gap","signature","contract","vol","clipx","delta","IV","dte","sess","held"))
rows=[]
for c in cases:
    b = max(BLK[c], key=lambda x: x["score"]) if BLK.get(c) else None
    rows.append((c,b))
# trace-like first: held, extreme clip, right-side
def rank(t):
    c,b=t
    if not b: return (9,0)
    right = b["kind"] in ("LONG P","SHORT C")
    return (0 if (b["held"] and right) else 1 if b["held"] else 2, -b["mult"])
rows.sort(key=rank)
for c,b in rows:
    if not b:
        print("  %-6s%-11s%+6.0f  %-8s%s" % (c[0],c[1],gap[c],"-","(no block)"))
        continue
    print("  %-6s%-11s%+6.0f  %-8s%-11s%7.0f%7.0f%7s%7.2f%6.0f%5d%7s"
          % (c[0],c[1],gap[c],b["kind"],b["con"][-10:],b["v"],b["mult"],
             ("%+.2f"%b["delta"]) if b["delta"] is not None else "-",
             b["iv"],b["dte"],b["sb"],"HELD" if b["held"] else "closed"))

print("\n\n  ======== THE DELTA SPLIT WITHIN LONG PUTS ========")
lp = [(c, b) for c, b in rows if b and b["kind"] == "LONG P" and b["delta"] is not None]
print(f"  {len(lp)} cases whose dominant block is a put purchase\n")
print("  %-22s%7s%9s%10s%10s%10s%9s"
      % ("delta band", "cases", "med gap", "med vol", "med dte", "med prem$", "held"))
for lo, hi, l in ((-1.00,-0.35,"serious  -1.00..-0.35"),
                  (-0.35,-0.15,"middling -0.35..-0.15"),
                  (-0.15,0.00,"lottery  -0.15..0.00")):
    g = [(c,b) for c,b in lp if lo <= b["delta"] < hi]
    if not g: continue
    print("  %-22s%7d%9.1f%10.0f%10.0f%10.0f%8.0f%%"
          % (l, len(g), st.median(gap[c] for c,_ in g),
             st.median(b["v"] for _,b in g), st.median(b["dte"] for _,b in g),
             st.median(b["prem"] for _,b in g),
             100*sum(1 for _,b in g if b["held"])/len(g)))

print("\n  SAME SPLIT FOR SHORT CALLS (the other bearish expression)")
sc = [(c, b) for c, b in rows if b and b["kind"] == "SHORT C" and b["delta"] is not None]
print("  %-22s%7s%9s%10s%10s%10s%9s"
      % ("delta band", "cases", "med gap", "med vol", "med dte", "med prem$", "held"))
for lo, hi, l in ((0.35,1.00,"serious   0.35..1.00"),
                  (0.15,0.35,"middling  0.15..0.35"),
                  (0.00,0.15,"lottery   0.00..0.15")):
    g = [(c,b) for c,b in sc if lo <= b["delta"] < hi]
    if not g: continue
    print("  %-22s%7d%9.1f%10.0f%10.0f%10.0f%8.0f%%"
          % (l, len(g), st.median(gap[c] for c,_ in g),
             st.median(b["v"] for _,b in g), st.median(b["dte"] for _,b in g),
             st.median(b["prem"] for _,b in g),
             100*sum(1 for _,b in g if b["held"])/len(g)))

print("\n  ======== THE SERIOUS-DELTA CASES, NAMED ========")
print("  put purchases at |delta| >= 0.35, held into the print")
print("  %-6s%-11s%7s%8s%8s%8s%7s%7s%12s"
      % ("sym","anchor","gap","delta","vol","clipx","dte","sess","premium $"))
ser = sorted([(c,b) for c,b in lp if b["delta"] <= -0.35 and b["held"]],
             key=lambda t: gap[t[0]])
for c,b in ser:
    print("  %-6s%-11s%+7.0f%8.2f%8.0f%8.0f%7.0f%7d%12.0f"
          % (c[0],c[1],gap[c],b["delta"],b["v"],b["mult"],b["dte"],b["sb"],b["prem"]))
print("\n  call sales at delta >= 0.35, held into the print")
for c,b in sorted([(c,b) for c,b in sc if b["delta"] >= 0.35 and b["held"]],
                  key=lambda t: gap[t[0]]):
    print("  %-6s%-11s%+7.0f%8.2f%8.0f%8.0f%7.0f%7d%12.0f"
          % (c[0],c[1],gap[c],b["delta"],b["v"],b["mult"],b["dte"],b["sb"],b["prem"]))

print("\n\n  ======== WHAT DID EACH BLOCK ACTUALLY MAKE? ========")
print("  delta before the event is the wrong lens - a near-zero-delta put is")
print("  not worthless, it is maximum leverage. So measure realised return from")
print("  the closes: entry on the block session, exit on the first post-event")
print("  session, and the best close in the 25-day post window.\n")

def pnl(case, con, bdate):
    days = CON[(case[0], case[1], con)]
    ep = days[bdate]["c"]
    if not ep or ep <= 0: return None, None
    post = sorted(d for d in days if days[d]["half"] == "POST")
    if not post: return None, None
    x1 = days[post[0]]["c"]
    best = max(days[d]["c"] for d in post)
    return ((x1/ep - 1) if x1 else -1.0), ((best/ep - 1) if best else -1.0)

for lbl, kind, bands in (
        ("PUT PURCHASES", "LONG P",
         ((-1.00,-0.35,"|delta| >= 0.35"),(-0.35,-0.15,"0.15 - 0.35"),
          (-0.15,-0.04,"0.04 - 0.15"),(-0.04,0.00,"< 0.04 far wing"))),
        ("CALL SALES (return to the WRITER)", "SHORT C",
         ((0.35,1.00,"delta >= 0.35"),(0.15,0.35,"0.15 - 0.35"),
          (0.04,0.15,"0.04 - 0.15"),(0.00,0.04,"< 0.04 far wing")))):
    print("  %s" % lbl)
    print("    %-18s%7s%11s%11s%12s%12s"
          % ("delta band", "cases", "med ret", "med best", "med prem $", "med gap"))
    g0 = [(c,b) for c,b in rows if b and b["kind"] == kind and b["delta"] is not None]
    for lo, hi, l in bands:
        g = [(c,b) for c,b in g0 if lo <= b["delta"] < hi]
        rets = []
        for c,b in g:
            r1, rb = pnl(c, b["con"], b["date"])
            if r1 is None: continue
            # a writer's return is the inverse, floored at -100% of premium terms
            rets.append((-r1 if kind.startswith("SHORT") else r1,
                         -rb if kind.startswith("SHORT") else rb))
        if len(g) < 2 or not rets: continue
        print("    %-18s%7d%10.0f%%%10.0f%%%12.0f%11.1f%%"
              % (l, len(g), 100*st.median(r[0] for r in rets),
                 100*st.median(r[1] for r in rets),
                 st.median(b["prem"] for _,b in g),
                 st.median(gap[c] for c,_ in g)))
    print()

print("  THE FAR-WING PUT BUYS, NAMED - what they actually returned")
print("  %-6s%-11s%7s%8s%8s%10s%10s%11s"
      % ("sym","anchor","gap","delta","vol","entry $","ret d+1","ret best"))
fw = [(c,b) for c,b in rows if b and b["kind"]=="LONG P"
      and b["delta"] is not None and b["delta"] > -0.15]
for c,b in sorted(fw, key=lambda t: gap[t[0]]):
    r1, rb = pnl(c, b["con"], b["date"])
    if r1 is None: continue
    print("  %-6s%-11s%+7.0f%8.2f%8.0f%10.2f%9.0f%%%10.0f%%"
          % (c[0],c[1],gap[c],b["delta"],b["v"],
             CON[(c[0],c[1],b["con"])][b["date"]]["c"], 100*r1, 100*rb))
