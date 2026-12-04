"""THE SCHEDULED POOL. Drawn from the EARNINGS CALENDAR, not from price moves.

WHY THIS POOL EXISTS (2026-11-08). The unscheduled path needs 18.5x lift to
break even because the base rate of a +10% gap is 0.66% per name-session and
you do not know which day to look. On a known report date the base rate is
2.86% (UP10) or 7.35% (DOWN10), so required lift falls to 4.3x / 1.7x at an
8.2x payoff, and the search drops from ~159,000 case-decisions a year to ~2,500.

The decisive structural advantage: THE DATE IS KNOWN IN ADVANCE, so the
measurement span is defined identically in a test and in production. Every
unscheduled case was chosen knowing a gap had already happened there.

The one figure that argued against the earnings cell - a pooled AUC of 0.506 -
was computed on case-level AVERAGES and does not apply to per-name detection.
The earnings cell is UNTESTED by the per-case detector.

ANCHOR = the first session strictly after the 8-K item 2.02 filing date, which
is the reaction session. The measurement span is the 6 sessions before it, all
of which precede the announcement.

Usage: python3.12 draw_scheduled.py [n_flat_controls]
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import json, pathlib, random, sys
from datetime import date, timedelta
H = pathlib.Path(SPOOR_HOME)
NFLAT = int(sys.argv[1]) if len(sys.argv) > 1 else 50
cal  = json.loads((H/"data/earn_cal.json").read_text())
px   = json.loads((H/"broad_daily.json").read_text())
conv = json.loads((H/"data/strike_conv.json").read_text())
ETF=set('SPY QQQ IWM SMH SOXX SOXL XLK XBI ARKK TQQQ SQQQ SLV GLD GDX GDXJ USO TLT EEM FXI KWEB TAN URA IBIT SOXQ QTEC SPXL UPRO SVXY FBTC GBTC REMX COPX EWY ARTY PSI GGLL EMBJ CHPY XLE XLF XLV XLU XLP XLY XLI XLB XLC XLRE DIA MDY'.split())
def grid(s):
    c=conv.get(s)
    if c is None: return False
    v=c.get("step") if isinstance(c,dict) else c
    try: return float(v)>0
    except Exception: return False
TODAY=date.today(); WALL=34
# EXCLUSION: by (symbol, anchor) and by SPAN OVERLAP, not by company.
# Banning whole companies exhausted the universe - 369 symbols are already
# used across the sealed sets and only 6 of 169 scheduled candidates came from
# an untouched name. What must not be reused is the same TAPE, or the same data
# appearing on both sides of a test. A company's October earnings reaction is a
# genuinely different observation from its October unscheduled gap, provided
# the measurement spans do not overlap - so the test is anchor distance.
# The 15 REHEARSAL companies stay banned outright: the selector was tuned on them.
used_pairs=set(); used_anch={}
for f in ("PLAY148_sealed.json","TEST328_sealed.json","TEST52_sealed.json","HOLDOUT_sealed.json",
          "BATCH2_sealed.json","RESERVE44_sealed.json"):
    try:
        for c in json.load(open(H/f)):
            used_pairs.add((c["sym"],c["anchor"]))
            used_anch.setdefault(c["sym"],[]).append(c["anchor"])
    except Exception: pass
TUNED=set("SMG HAS HXL KEYS PNR FFIV ZWS LH TXT APG FDXF REGN GPN BTSG RMD".split())
MINGAP_SESSIONS=10
def collides(sym, anchor, ds):
    if sym in TUNED: return True
    if (sym,anchor) in used_pairs: return True
    if anchor not in ds: return True
    i=ds.index(anchor)
    for a2 in used_anch.get(sym,[]):
        if a2 in ds and abs(ds.index(a2)-i) < MINGAP_SESSIONS: return True
    return False

att=dict(filings=0, window=0, etfgrid=0, series=0, spot=0, wall=0, fresh=0)
rows=[]
for s,e in cal.items():
    q=px.get(s) or {}
    ds=sorted(x for x in q if q.get(x))
    for d,_ts in e.get("ev",[]):
        att["filings"]+=1
        try: fd=date.fromisoformat(d)
        except Exception: continue
        if not (date(2026,10,1)<=fd<=date(2026,10,30)): continue
        att["window"]+=1
        if s in ETF or not grid(s): continue
        att["etfgrid"]+=1
        nxt=[x for x in ds if date.fromisoformat(x)>fd]
        if not nxt: continue
        a=nxt[0]; i=ds.index(a)
        if i<21 or i+1>=len(ds): continue
        att["series"]+=1
        if q[ds[i]]<20: continue
        att["spot"]+=1
        s6=ds[max(i-6,0)]
        if WALL-(TODAY-date.fromisoformat(s6)).days < 2: continue
        att["wall"]+=1
        if collides(s,a,ds): continue
        att["fresh"]+=1
        g=100*(q[ds[i]]/q[ds[i-1]]-1)
        rows.append(dict(sym=s, anchor=a, gap=round(g,2), spot=q[ds[i]], filed=d,
                         spans=[ds[j] for j in range(max(i-6,0), i)], sched=True))
        break
print("  ATTRITION")
for k,lbl in (("filings","8-K item 2.02 rows"),("window","filed Oct 1-30"),
              ("etfgrid","optionable, not ETF"),("series","usable price series"),
              ("spot","spot >= $20"),("wall","inside IB tick wall"),("fresh","company not already used")):
    print("    %-26s %6d" % (lbl, att[k]))
def lab(g): return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"
from collections import Counter
c=Counter(lab(r["gap"]) for r in rows)
print("\n  POOL OF %d  (base rates are the TRUE earnings rates, not gap-selected)" % len(rows))
for l in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    print("    %-9s%5d%8.1f%%" % (l,c[l],100*c[l]/max(len(rows),1)))
rnd=random.Random(2026)
ev=[r for r in rows if lab(r["gap"]) in ("UP10","DOWN10")]
fl=[r for r in rows if lab(r["gap"])=="FLAT"]
rnd.shuffle(fl)
sel=ev+fl[:NFLAT]
json.dump(sel, open(H/"SCHED_sealed.json","w"), indent=1)
json.dump([{k:v for k,v in r.items() if k not in ("gap",)} for r in sel],
          open(H/"SCHED_blind.json","w"), indent=1)
print("\n  SELECTED %d cases for collection: %d UP10 + %d DOWN10 + %d FLAT controls"
      % (len(sel), c["UP10"], c["DOWN10"], len(fl[:NFLAT])))
print("    breakeven precision at an 8.2x payoff is 12.2%%")
print("      UP10   base %.2f%%  -> need %.1fx lift" % (100*c["UP10"]/len(rows), (1/8.2)/(c["UP10"]/len(rows))))
print("      DOWN10 base %.2f%%  -> need %.1fx lift" % (100*c["DOWN10"]/len(rows), (1/8.2)/(c["DOWN10"]/len(rows))))
print("\n  earliest session any of them needs: %s" % min(r["spans"][0] for r in sel))
print("  wrote SCHED_sealed.json / SCHED_blind.json - NOTHING COLLECTED YET")
