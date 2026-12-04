"""Resolve Spoor fires against what actually happened. Writes back into fires.csv.

For every (scan_date, sym) in snapshots/fires.csv, look forward WINDOW sessions
and ask whether a qualifying event occurred.

  deal    a merger/tender form was filed  (425, PREM14A, DEFM14A, SC 14D9,
          SC 13E3, PREM14C, DEFM14C, SC TO-T)
  event   an 8-K carrying item 1.01, 2.01 or 8.01 - material agreement,
          completed acquisition, or other (FDA, awards, litigation).
          2.02 is earnings and does NOT count.
  gap     a single-session up-move >= MIN_GAP with no matching filing
  none    the window elapsed and nothing happened
  pending the window has not elapsed yet

Columns `resolved` and `event_date` are filled; everything else is preserved.
EDGAR access reuses the User-Agent already established in ma_events_big.py.

Usage:  python3.12 resolve.py [--refresh]      --refresh re-pulls EDGAR
"""
import csv, html, json, pathlib, re, sys, time, urllib.request
from datetime import date, timedelta
H=pathlib.Path(__file__).parent; D=H/"data"; SNAP=H/"snapshots"
HDR={"User-Agent": __import__("os").environ.get("SEC_USER_AGENT", "YOUR_NAME your.email@example.com")}  # SEC requires a contact
WINDOW=20; MIN_GAP=0.15
# BACK TO 0.15 on 2026-10-29, after a brief excursion to 0.12 then 0.10.
#
# THE ARGUMENT, from the user: someone acting on real information is betting on
# a move they expect to be LARGE. A gap under 15% is more likely to be ordinary
# volatility, so admitting it dilutes the event set with moves no informed
# buyer would have positioned for.
#
# WHAT THE DATA SAYS, measured the same day on 420 panel events:
#   LEAD 10      15-20%  LR 1.57 [1.22, 2.00]
#                20-30%  LR 1.77 [1.34, 2.32]
#                30%+    LR 1.70 [1.11, 2.83]
# Flat. Bigger gaps leave no clearer footprint, which is mild evidence against
# the conviction-scales-with-size mechanism. And the 10-15% bucket held ZERO
# events, because events_any.json itself was built at a 15% floor - so NOTHING
# in our data speaks to behaviour below 15%, in either direction.
#
# THE DECIDING REASON IS CONSISTENCY. Every number we hold - the 1-in-57 base
# rate, LR 1.79, the panel's 37% recall - was measured on a 15% event set.
# Running the funnel at 10% while the panel sits at 15% makes forward and
# historical recall measure different things, and the gap looks like detector
# failure when it is definitional.
#
# THE COST, accepted: AXTI +10.5% on 2026-10-28 goes back out of sight. It had
# otm_share 0.003 - no out-of-the-money activity at all - so no floor would
# have caught it. We lose a miss we could not have fixed.
#
# Dilution, for reference: share of up-gaps carrying a MATERIAL 8-K, over 400
# names since 2025-01-01. 15%: 934 gaps, 9.1% | 12%: 1,559, 7.8% | 8%: 3,851,
# 6.5%. resolve.py carries the same constant DELIBERATELY - the two must agree
# or a fire resolves against a definition the funnel never scored.
# MIN_GAP 0.15 -> 0.12 on 2026-10-26. 15% was throwing away real moves: TBI
# gapped +5.1% on an 8-K and vanished from the funnel. Measured over 400 names
# since 2025-01-01, by the share of up-gaps carrying a material 8-K:
#     15% flat   934 gaps  9.1%        8% flat  3,851 gaps  6.5%
#     12% flat 1,559 gaps  7.8%   10%+2.5sigma  1,222 gaps  7.2%
# 8% flat QUADRUPLES the count - for a 100%-IV small cap 8% is ~1.3 sigma, an
# ordinary day - and dilutes news content. 12% widens 1.67x and still has the
# best news share of the loosened variants, without needing a per-name sigma
# test. (Absolute shares are deflated by filings.json coverage; the RANKING is
# what this chose on.)
#
# SAFE FOR EXISTING WORK: lowering the threshold is a SUPERSET operation.
# Everything that qualified at 15% still qualifies at 12%, so panel_mine.csv
# labels, the 1-in-110 base rate and mb34's LR stay valid - they are now
# measured on a subset. New positives between 12% and 15% have no panel data
# and would need fresh DXFeed collection; that rebuild is NOT done.
MERGER={"425","PREM14A","DEFM14A","SC 14D9","SC 13E3","PREM14C","DEFM14C","SC TO-T"}
MATERIAL={"1.01","2.01","8.01"}
iso=lambda s: date(*map(int,s.split("-")))

DEAL_QUIET=180          # days of NO merger filing required before one counts
def new_deal(rows, d):
    """Is the merger filing on date d an ANNOUNCEMENT, or chatter in a deal
    that has been public for months? Rule 425 is a COMMUNICATION form: NextEra
    filed two on 2026-10-26 for its Dominion bid - one posting a webpage, one
    linking a local newspaper op-ed - and the deal had been public since
    September. WTRG had 87 prior merger filings over 364 days, CCXI 43 over
    124. Scoring those as events the screen missed is meaningless: there was
    nothing left to detect, and mb34 reading ~0 is CORRECT. A filing counts
    only if nothing merger-related preceded it for DEAL_QUIET days. (2026-10-26)
    """
    try: a=iso(d)
    except Exception: return False
    lo=(a-timedelta(days=DEAL_QUIET)).isoformat()
    for f in rows:
        if len(f)<3 or not f[2]: continue
        if str(f[0]).strip() in MERGER and lo <= f[2] < d: return False
    return True


def get(u,t=45):
    time.sleep(0.25)
    return urllib.request.urlopen(urllib.request.Request(u,headers=HDR),timeout=t).read()

fires=list(csv.DictReader((SNAP/"fires.csv").open()))
syms=sorted({r["sym"] for r in fires})
fil=json.loads((D/"filings.json").read_text())
if "--refresh" in sys.argv:
    tick=json.loads(get("https://www.sec.gov/files/company_tickers.json"))
    CIK={v["ticker"]:str(v["cik_str"]).zfill(10) for v in tick.values()}
    for i,s in enumerate(syms,1):
        if s not in CIK: continue
        try: sub=json.loads(get(f"https://data.sec.gov/submissions/CIK{CIK[s]}.json"))
        except Exception: continue
        r=sub["filings"]["recent"]
        fil[s]=[[f,it,d] for f,it,d in zip(r["form"],r["items"],r["filingDate"])]
        if i%20==0: print(f"  refreshed {i}/{len(syms)}",flush=True)
    (D/"filings.json").write_text(json.dumps(fil))
    print(f"refreshed EDGAR for {len(syms)} names")

eq=json.loads((D/"equity_daily.json").read_text())
def px(s):
    d=eq.get(s,{})
    return {k:(v[0] if isinstance(v,list) else v) for k,v in d.items()
            if (v[0] if isinstance(v,list) else v)}

allsess=sorted({d for s in syms for d in px(s)})
today=max(allsess) if allsess else date.today().isoformat()

def resolve(sym,scan):
    s0=iso(scan); ser=px(sym)
    fwd=sorted(d for d in ser if d>scan)[:WINDOW]
    elapsed=len(fwd)>=WINDOW
    end=(iso(fwd[-1]) if fwd else s0+timedelta(days=WINDOW*7//5))
    rows=fil.get(sym,[])
    for f in rows:
        if len(f)<3 or not f[2]: continue
        d=iso(f[2])
        if not (s0<d<=end): continue
        if f[0] in MERGER and new_deal(rows, f[2]): return "deal",f[2]
    # GAP FIRST, then label it from the 8-K - the same order events_any.py used
    # to build the TRAINING set. Previously any 8-K with 1.01/2.01/8.01 resolved
    # as "event" with no price condition, so a fire could be scored a success
    # because the company filed a routine agreement and the stock did nothing.
    # Kept identical to attribute.py on purpose: the two must agree or the
    # funnel and the fire record grade against different targets. (2026-10-26)
    ks=sorted(ser)
    for i in range(1,len(ks)):
        if ks[i]<=scan or ks[i]>(fwd[-1] if fwd else ""): continue
        if ser[ks[i]]/ser[ks[i-1]]-1<MIN_GAP: continue
        gd=ks[i]
        for f in rows:
            if len(f)<3 or not f[2] or abs((iso(f[2])-iso(gd)).days)>1: continue
            its={x.strip() for x in (f[1] or "").split(",")}
            if its&MATERIAL and "2.02" not in its: return "event",gd
        return "gap",gd
    return ("none" if elapsed else "pending"), ""

n=0
for r in fires:
    if r.get("resolved"): continue
    v,d=resolve(r["sym"],r["scan_date"])
    r["resolved"]=v; r["event_date"]=d; n+=1
cols=list(fires[0])
with (SNAP/"fires.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(fires)
from collections import Counter
c=Counter(r["resolved"] for r in fires)
print(f"\nresolved {n} rows; {len(fires)} total in fires.csv")
for k,v in c.most_common(): print(f"   {k:<9} {v}")
hit=[r for r in fires if r["resolved"] in ("deal","event","gap")]
if hit:
    print(f"\n{'sym':<7}{'scan':<12}{'outcome':<8}{'event date':<12}")
    for r in sorted(hit,key=lambda x:x["resolved"]):
        print(f"{r['sym']:<7}{r['scan_date']:<12}{r['resolved']:<8}{r['event_date']:<12}")
