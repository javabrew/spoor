"""Where did we lose each event - the gate, phase 1, or phase 2?

resolve.py answers "did this fire resolve". That only scores names we FIRED on,
so missed events leave no trace and recall is unmeasurable. This scores every
name that was SCANNED, and attributes each event to the stage that lost it.

    CAUGHT   fired and survived phase 2
    PHASE2   fired, then a phase-2 verdict killed it  -> which verdict
    PHASE1   eligible, did not fire                   -> how close, in percentiles
    GATE     never eligible                           -> which floor it failed

The percentiles are the useful part of a PHASE1 miss. A name at the 84th
percentile of mb34 when the cut is the 86th is a threshold we can move. One at
the 10th means the feature is blind to that kind of event and no threshold helps.

Writes attribution.csv. Reads only logs that already exist - changes nothing.

Usage:  python3.12 attribute.py [--refresh]
"""
import csv, json, pathlib, statistics as st, sys, time, urllib.request
from collections import defaultdict
from datetime import date, timedelta

H=pathlib.Path(__file__).parent; D=H/"data"; SNAP=H/"snapshots"
HDR={"User-Agent": __import__("os").environ.get("SEC_USER_AGENT", "YOUR_NAME your.email@example.com")}  # SEC requires a contact
WINDOW=20; MIN_GAP=0.15
# Override for comparison: --min-gap 0.15. The event DEFINITION is a choice,
# not a measurement, so it should be cheap to vary and see what moves.
if "--min-gap" in sys.argv:
    MIN_GAP=float(sys.argv[sys.argv.index("--min-gap")+1])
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
MIN_SESS, MIN_VOL, MIN_OI = 8, 1000, 1000   # SURGE's old floors. RETIRED, kept
# only so older scan rows still parse. They gate nothing.
# THE CURRENT RULE, mirrored from scan2.py. Keep these in step with it - if
# they drift, every PHASE1 percentile in this file measures a screen nobody runs.
OTM_FLOOR, ACC_MIN, BLATANT_MIN = 0.40, 498, 10_000
RESCUE_OTM, RESCUE_VOL = 0.50, 200
# SCOPE, set 2026-10-26. A name trading under 2,000 contracts over 20 sessions
# cannot carry a position worth taking, so an event there is NOT a miss - it is
# out of scope, and counting it as a miss makes recall look worse than the
# strategy is. Measured on 452 historical events, by what 25% of the best
# contract-day's volume would actually buy at the median price:
#     under   500 contracts ->     $69      500-1,000 ->   $144
#     1,000-2,000           ->  $1,318    2,000-5,000 -> $3,469
#     5,000-20,000          -> $12,966        20,000+ -> $103,147
# 2,000 is the first band that clears a Fortnight-sized slot (~$2,500). It puts
# 34.3% of events formally out of scope, against 26.1% at the old 1,000.
# REPORTING ONLY. scan2.py still gates at 1,000 and remains frozen.
SCOPE_MIN = 2000
iso=lambda s: date(*map(int,s.split("-")))

def get(u,t=45):
    time.sleep(0.25)
    return urllib.request.urlopen(urllib.request.Request(u,headers=HDR),timeout=t).read()

v1=[r for r in csv.DictReader((H/"scan_log.csv").open())]
v3={}
p3=H/"scan_log_v2.csv"
if p3.exists():
    for r in csv.DictReader(p3.open()):
        v3[(r["date"],r["sym"])]=r
fires={}
if (SNAP/"fires.csv").exists():
    for r in csv.DictReader((SNAP/"fires.csv").open()):
        fires[(r["scan_date"],r["sym"])]=r

dates=sorted({r["date"] for r in v1})
# The refresh MUST cover the universe, not just what was scanned. Taking it
# from scan_log alone meant the names nobody looked at kept stale filings, so
# NOT_SCANNED was structurally 0 - the one stage it exists to measure could
# never report anything. Found 2026-10-26 on its first real run.
try:
    _uni=set(json.loads((H/"universe_optionable.json").read_text()))
except Exception:
    _uni=set()
fil=json.loads((D/"filings.json").read_text())
# REFRESH EVERY NAME WE ALREADY HOLD, not just the scan universe (2026-10-29).
# --refresh used to cover scan symbols union the universe only, so any name in
# filings.json but outside the Spoor pool was frozen at whenever it was last
# pulled. NOW sat at 2026-09-01 while SEC served 2026-10-28, and INTC at
# 2026-08-28 - and those stale dates were used for a Fortnight earnings check,
# which is the sort of silent staleness that produces a confident wrong answer.
syms=sorted({r["sym"] for r in v1} | _uni | set(fil))
if "--refresh" in sys.argv:
    tick=json.loads(get("https://www.sec.gov/files/company_tickers.json"))
    CIK={x["ticker"]:str(x["cik_str"]).zfill(10) for x in tick.values()}
    _got=0; _fail=[]
    for i,s in enumerate(syms,1):
        if s not in CIK: continue
        try: sub=json.loads(get(f"https://data.sec.gov/submissions/CIK{CIK[s]}.json"))
        except Exception as e: _fail.append(f"{s}:{type(e).__name__}"); continue
        r=sub["filings"]["recent"]
        fil[s]=[[f,it,d] for f,it,d in zip(r["form"],r["items"],r["filingDate"])]
        _got+=1
        if i%50==0: print(f"  EDGAR {i}/{len(syms)}",flush=True)
    (D/"filings.json").write_text(json.dumps(fil))
    _nocik=[s for s in syms if s not in CIK]
    print(f"  EDGAR refreshed {_got} of {len(syms)}; "
          f"{len(_nocik)} not in company_tickers, {len(_fail)} fetch failures")
    if _fail: print(f"    failures: {_fail[:8]}")
    if _nocik: print(f"    no CIK:   {_nocik[:8]}")

eq=json.loads((D/"equity_daily.json").read_text())
def px(s):
    return {k:(v[0] if isinstance(v,list) else v) for k,v in eq.get(s,{}).items()
            if (v[0] if isinstance(v,list) else v)}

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


# Everything the definition THREW AWAY, with the reason. "Nothing over the
# radar - or under it." Tightening the event definition on 2026-10-26 took the
# day from 14 events to 2; that is either noise removed or real events defined
# out of existence, and the only way to tell is to keep the discards where they
# can be read. If something here starts looking like a pattern, the definition
# is wrong, not the world.
DISCARDED=[]

def event_after(sym, scan):
    """first qualifying event strictly after scan, inside WINDOW sessions"""
    ser=px(sym); s0=iso(scan)
    fwd=sorted(d for d in ser if d>scan)[:WINDOW]
    if not fwd:
        return None, "", False
    end=fwd[-1]
    for f in fil.get(sym,[]):
        if len(f)<3 or not f[2] or not (scan < f[2] <= end): continue
        if f[0] not in MERGER: continue
        if new_deal(fil.get(sym,[]), f[2]):
            return "deal", f[2], len(fwd)>=WINDOW
        prior=[x[2] for x in fil.get(sym,[])
               if len(x)>=3 and x[2] and str(x[0]).strip() in MERGER and x[2]<f[2]]
        DISCARDED.append((sym, scan, f[2], "deal already public",
                          f"{(iso(f[2])-iso(min(prior))).days}d since first filing"
                          if prior else "?"))
        break
    # GAP FIRST, then ask the 8-K what it was - which is exactly how the
    # TRAINING set was built (events_any.py: "find every single-session up-gap
    # >= MIN_GAP, match it to an 8-K, the item codes say what it was").
    #
    # This used to return "event" for ANY 8-K carrying 1.01/2.01/8.01 with no
    # price condition at all, so the funnel graded the detector against a target
    # it was never fit on. Strive's 2026-10-26 8-K was a dilutive share offering
    # and the stock FELL 9.1%; we scored ourselves as having missed it. Of 14
    # events that day, 9 were filings with no meaningful move.
    #
    # Deals stay unconditional: a merger form is unambiguous and the move can
    # be spread over days or already partly priced.
    ks=sorted(ser)
    for i in range(1,len(ks)):
        if not (scan < ks[i] <= end): continue
        if ser[ks[i]]/ser[ks[i-1]]-1 < MIN_GAP: continue
        gd=ks[i]
        for f in fil.get(sym,[]):                 # label the gap, +/- 1 day
            if len(f)<3 or not f[2] or abs((iso(f[2])-iso(gd)).days)>1: continue
            its={x.strip() for x in (f[1] or "").split(",")}
            if its&MATERIAL and "2.02" not in its:
                return "event", gd, len(fwd)>=WINDOW
        return "gap", gd, len(fwd)>=WINDOW
    # No qualifying gap. Did a MATERIAL 8-K land anyway? That is the case the
    # old definition counted and this one drops - record the move it made, so
    # a 15% floor that is too high shows up as a column of +8%s rather than
    # as silence.
    for f in fil.get(sym,[]):
        if len(f)<3 or not f[2] or not (scan < f[2] <= end): continue
        its={x.strip() for x in (f[1] or "").split(",")}
        if not (its&MATERIAL) or "2.02" in its: continue
        mv=""
        if f[2] in ser:
            j=ks.index(f[2])
            if j>0: mv=f"{ser[f[2]]/ser[ks[j-1]]-1:+.1%}"
        DISCARDED.append((sym, scan, f[2], "8-K, no qualifying gap", mv or "no bar"))
        break
    return None, "", len(fwd)>=WINDOW

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0

# NOT_SCANNED is a fifth outcome, distinct from GATE. A name the scan never
# LOOKED at is not a detector failure, and scoring it as one is the difference
# between "the screen missed this" and "nobody ran the screen on it". On
# 2026-10-26 collect_live was killed at 48% of the universe; because it walks
# names in sorted order that is an alphabetical prefix, so every L-Z event that
# day would otherwise be charged to PHASE1 or GATE on names nobody looked at.
UNIVERSE=_uni
scanned_by_date={d:{r["sym"] for r in v1 if r["date"]==d} for d in sorted({r["date"] for r in v1})}

out=[]; stage_n=defaultdict(int); cm=defaultdict(int); pending=0
for d in dates:
    day=[r for r in v1 if r["date"]==d]
    for sym in sorted(UNIVERSE - scanned_by_date.get(d,set())):
        ev,evd,elapsed=event_after(sym,d)
        if ev is None: continue
        stage_n["NOT_SCANNED"]+=1
        out.append(dict(sym=sym, scan_date=d, event_date=evd, event_type=ev,
                        stage="NOT_SCANNED", detail="not in that day's scan",
                        acc_pct="", otm_pct="", blatant_pct="",
                        acc="", otm_share="", blatant="", acc_branch="",
                        vol20="", gate=""))
    # percentile ranks within the day, for "how close was it"
    def pct(vals):
        s=sorted(vals); n=len(s)
        return lambda x: (sum(1 for y in s if y<x)/n) if n else 0.0
    # CURRENT features, not voi/mb34. Rewritten 2026-10-29: this file was still
    # scoring the screen that was REPLACED on 2026-10-28, so every PHASE1
    # percentile measured a feature nothing fires on. The percentiles are the
    # only genuinely useful part of a miss - "84th of a cut at the 86th" is a
    # threshold you can move, "10th" means the feature is blind - so measuring
    # the wrong feature made the whole output misleading.
    pacc=pct([num(r.get("acc",0)) for r in day])
    potm=pct([num(r.get("otm_share",0)) for r in day])
    pbl =pct([num(r.get("blatant",0)) for r in day])
    for r in day:
        sym=r["sym"]
        ev,evd,elapsed=event_after(sym,d)
        if not elapsed:
            pending+=1
            if ev is None: continue
        key=(d,sym)
        # AUTHORITATIVE: scan_log's own fires column, not snapshots/fires.csv.
        # fires.csv is an index that is rewritten per scan_date and did not
        # exist for the early dates, so reading it marked names that DID fire
        # as gate failures - BETR on 2026-10-26 was labelled GATE/open_interest
        # while scan_log says it fired.
        fired = str(r.get("fires","")).strip() == "True"
        # WHY IT DID NOT FIRE, under the CURRENT rule:
        #   (blatant >= BLAT or acc >= ACC or (otm >= 0.50 and vol >= 200))
        #   AND otm_share >= OTM_FLOOR
        # The old code asked which GATE floor it failed - sessions, volume,
        # open interest. Those were SURGE's preconditions and SURGE is
        # retired, so the gate gates nothing and that label was meaningless.
        _acc=num(r.get("acc",0)); _otm=num(r.get("otm_share",0))
        _bl=num(r.get("blatant",0)); _wv=num(r.get("window_vol",0))
        # SCAN ROWS OLDER THAN THE FEATURE SET CANNOT BE SCORED. otm_share, acc
        # and window_vol were added to scan_log on 2026-10-27. Rows from before
        # that have the columns EMPTY, which num() turns into 0.0 - so every
        # older event was being charged to "otm_share 0.00 < 0.40", a filter
        # that was not running when the scan happened. That is an artifact of
        # the schema change, not a detector miss, and it is excluded the same
        # way NOT_SCANNED is.
        _scorable = str(r.get("otm_share","")).strip() != ""
        if not _scorable:
            miss="PRE-FEATURE scan row - cannot be scored"
        elif _otm < OTM_FLOOR:
            miss=f"otm_share {_otm:.2f} < {OTM_FLOOR}"
        elif _acc >= ACC_MIN or _bl >= BLATANT_MIN or (_otm>=RESCUE_OTM and _wv>=RESCUE_VOL):
            miss=""                      # should have fired; disagreement is a bug
        else:
            best=max((_acc/ACC_MIN, f"acc {_acc:.0f}/{ACC_MIN}"),
                     (_bl/BLATANT_MIN, f"blatant ${_bl:,.0f}/${BLATANT_MIN:,}"),
                     (_otm/RESCUE_OTM, f"otm {_otm:.2f}/{RESCUE_OTM}"))
            miss=f"closest: {best[1]} ({best[0]:.0%} of the bar)"
        # SCOPE is tested on TOTAL option volume, which is what the floor was
        # calibrated on. r["vol20"] is BAND volume only (1.00-1.30 moneyness,
        # <= $2.00) and is far stricter - using it excluded KNSA (7,751 total,
        # 276 in band) whose busiest in-band contract could take $126,471.
        # Falls back to band volume for scan dates logged before 2026-10-27.
        _tv = num(r.get("tot_vol20", 0)) or num(r["vol20"])
        in_scope = _tv >= SCOPE_MIN
        if not in_scope:
            stage, detail = "OUT_OF_SCOPE", f"vol {_tv:.0f} < {SCOPE_MIN}"
        elif fired:
            # fires.csv may not carry this key - it is rewritten per scan_date
            # and did not exist for the early dates. `fired` now comes from
            # scan_log, so the verdict lookup must tolerate a missing row.
            p2=fires.get(key,{}).get("phase2","")
            if p2 in ("", "POSSIBLE", "ambiguous_public_catalyst"):
                stage, detail = "CAUGHT", p2 or "no verdict"
            else:
                stage, detail = "PHASE2", p2
        elif not _scorable:
            stage, detail = "UNSCORABLE", miss
        elif miss.startswith("otm_share"):
            stage, detail = "OTM_FLOOR", miss
        else:
            stage, detail = "PHASE1", miss or "RULE DISAGREEMENT - investigate"
        # recall and precision are computed on the IN-SCOPE population only.
        # Including names we would never trade understates the screen.
        if in_scope and _scorable:
            cm[(fired, ev is not None)] += 1
        if ev is None: continue
        stage_n[stage]+=1
        out.append(dict(sym=sym, scan_date=d, event_date=evd, event_type=ev,
                        stage=stage, detail=detail,
                        acc_pct=round(pacc(_acc),3), otm_pct=round(potm(_otm),3),
                        blatant_pct=round(pbl(_bl),3),
                        acc=r.get("acc",""), otm_share=r.get("otm_share",""),
                        blatant=r.get("blatant",""), acc_branch=r.get("acc_branch",""),
                        vol20=r["vol20"], gate=r.get("gate","")))
cols=["sym","scan_date","event_date","event_type","stage","detail",
      "acc_pct","otm_pct","blatant_pct","acc","otm_share","blatant",
      "acc_branch","vol20","gate"]
with (H/"attribution.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(out)

print(f"\nscanned rows {len(v1):,} over {len(dates)} date(s); "
      f"{pending:,} still inside the {WINDOW}-session window\n")
print(f"EVENTS FOUND: {len(out)}")
inscope=sum(stage_n[k] for k in ("CAUGHT","PHASE2","PHASE1","OTM_FLOOR"))
for k in ("CAUGHT","PHASE2","PHASE1","OTM_FLOOR","UNSCORABLE"):
    print(f"   {k:<14} {stage_n[k]}")
print(f"   {'-- in scope':<14} {inscope}")
for k in ("OUT_OF_SCOPE","NOT_SCANNED"):
    print(f"   {k:<14} {stage_n[k]}   (not counted as misses)")
cov={}
for key,r in fires.items():
    c=r.get("coverage","")
    if c: cov[key[0]]=c
if any(c.startswith("PARTIAL") for c in cov.values()):
    print("\n   PARTIAL scan days - their NOT_SCANNED counts are collection "
          "gaps, not detector misses:")
    for d,c in sorted(cov.items()):
        if c.startswith("PARTIAL"): print(f"     {d}  {c}")
print(f"\nCONFUSION MATRIX (resolved rows only)")
print(f"{'':<14}{'event':>9}{'no event':>10}")
print(f"{'fired':<14}{cm[(True,True)]:>9}{cm[(True,False)]:>10}")
print(f"{'did not fire':<14}{cm[(False,True)]:>9}{cm[(False,False)]:>10}")
tp,fp,fn=cm[(True,True)],cm[(True,False)],cm[(False,True)]
if tp+fn: print(f"\n   recall    {tp/(tp+fn):.1%}")
if tp+fp: print(f"   precision {tp/(tp+fp):.1%}")
print(f"\nwrote attribution.csv ({len(out)} rows)")

# THE DISCARD LEDGER. Nothing over the radar - or under it.
if DISCARDED:
    seen=set(); uniq=[]
    for d in DISCARDED:
        if d[:3] in seen: continue
        seen.add(d[:3]); uniq.append(d)
    from collections import Counter as _C
    print(f"\nDISCARDED by the event definition: {len(uniq)}")
    for why,c in _C(d[3] for d in uniq).most_common():
        print(f"   {why:<26} {c}")
    big=[d for d in uniq if d[3].startswith("8-K") and d[4].startswith("+")
         and float(d[4].rstrip("%"))>=5.0]
    if big:
        print(f"\n   8-K discards that STILL moved 5%+ - if this list grows,"
              f" MIN_GAP ({MIN_GAP:.0%}) is too high:")
        for s,sc,ed,_,mv in sorted(big,key=lambda z:-float(z[4].rstrip('%'))):
            print(f"     {s:<6} {ed}  {mv}")
    with (H/"discarded.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["sym","scan_date","event_date","why","detail"])
        w.writerows(uniq)
    print(f"\n   wrote discarded.csv ({len(uniq)} rows)")
