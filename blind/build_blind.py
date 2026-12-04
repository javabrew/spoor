"""BLIND REHEARSAL 2026-11-22: build_playground.py on the 58 raw-only cases. Output holds
outcomes - never read directly; blind_split.py strips them."""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
"""BUILD THE CANONICAL PLAYGROUND — one order-level table with everything we have.

The user, 2026-11-08: "Rebuild the full playground with everything we have (even
if not many cases), but full data".

WHY: every analysis today re-joined the same six sources by hand - clean tapes,
quotes, oi_exact, stock, gap pools, EXCLUDE - and that is where the bugs came
from: gaps loaded from TEST328 (which IS play|test), legs priced on different
dates, premium summed over duplicate prints, the ATM straddle re-picked per
session. One table, built once, with every join done correctly and every
exclusion attached.

OUTPUT
  playground_orders.csv   one row per ORDER (prints sharing instant + contract)
  playground_cases.csv    one row per CASE, aggregated from the orders

RULES BAKED IN, so no downstream script has to remember them:
  clean tapes only (7.9% of raw prints are IB paging duplicates)
  EXCLUDE.json hard exclusions dropped; soft flags carried as columns
  anchor-session rows KEPT but flagged `is_anchor` - never silently included
  dOI = OI(d+1) - OI(d); open_interest <= 0 is MISSING, never zero
  spot and moneyness AS AT THE TRADE, from the tape's own spot_at_trade
  gaps from broad_gaps + the SCHED pools - NEVER from TEST328
  `pool` and `sealed` columns so the seal can be respected by filtering
"""
import csv, json, math, pathlib, statistics as st
from collections import defaultdict
H=pathlib.Path(SPOOR_HOME)
# 2026-11-22: RAW tapes. The *_clean files dropped 82,344 REAL prints as "paging duplicates";
# the raw tape matches independent dxFeed daily volume on 100% of contract-days ([[tape-cleaning]]).
# Case set is held to the cases the clean files carried (58 later raw-only cases are NOT vetted).
TAPES=["ticks_set.csv","batch1_ticks.csv","p1_ticks.csv","p2_ticks.csv","p3_ticks.csv","p4_ticks.csv"]
CASESET=set()
for _t in ["ticks_set_clean.csv","batch1_ticks_clean.csv","p1_ticks_clean.csv",
           "p2_ticks_clean.csv","p3_ticks_clean.csv","p4_ticks_clean.csv"]:
    for _r in csv.DictReader(open(H/_t)): CASESET.add((_r["sym"],_r["anchor"]))
MULTI={"f","g","i","j","o","h","p"}; NOAGG={"a","c"}
# LEG TYPE AND AGGRESSOR AVAILABILITY ARE TWO DIFFERENT THINGS - 2026-11-13.
# leg_class conflated them, so a clause asking for an OUTRIGHT order kept only
# 5,578 of 193,029 orders (2.9%). Two separate defects:
#   1. blank cond was called UNKNOWN. It is uppercase 'I', SINGLE-LEG AUTO
#      ELECTRONIC, which IB does not pass through specialConditions. 46.2% of
#      orders here against dxFeed's 'I' at 45.8%, and dxFeed's independent
#      spread_leg boolean is False on 100% of its 'I' prints.
#   2. 'a' is DOCUMENTED single-leg (AIM/SAM auction). It was labelled
#      'no-aggr', which is true but is a statement about the AGGRESSOR, not
#      about leg count, and it excluded another 15.5%.
# Together: 64.6% single-leg here vs dxFeed's independently confirmed 63%.
# Per-name cross-tape checks on LUNR/FLO do NOT line up (IB blank 21.8% vs
# dxFeed I 42.5% on LUNR) because the two tapes cover different prints, so the
# aggregate match is the evidence. Flip BLANK_IS_SINGLE to recompute both ways.
BLANK_IS_SINGLE = True
SINGLE={"a","c","S","b","e","k","n","v","l","I"}   # documented single-leg
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
def iso(e): return "%s-%s-%s" % (e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]

# ---- GAP: computed from broad_daily.json, the daily close series ------------
# NOT taken by file precedence. broad_gaps_10pct.json holds TWO-DAY moves for
# every 2026-10-30 anchor: it was built while the 2026-10-29 session was missing
# from broad_daily, so the "gap" spans 10-28 -> 10-30. Verified on the 169
# conflicting cases - broad_gaps.json reproduces 169/169 against the 10-29
# close, broad_gaps_10pct reproduces 167/169 against the 10-28 close. Loading
# the files in sequence let the wrong value win (GPN read 16.0, true 13.2).
# One session, from the series, settles it with no precedence to get wrong.
DAILY=json.load(open(H/"broad_daily.json"))
def gap_from_series(sym,anchor):
    ser=DAILY.get(sym)
    if not ser or anchor not in ser: return None
    prev=[d for d in ser if d<anchor]
    if not prev: return None
    p0=ser[max(prev)]
    return round(100.0*(ser[anchor]/p0-1.0),2) if p0 else None
GAP={}
for p in ("broad_gaps.json","earn5m_draw.json","sched_draw.json","earn_gap_draw.json",
          "SCHED_PLAY80_sealed.json","SCHED_TEST156_sealed.json","PLAY148_sealed.json",
          "BATCH1_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json","ARM18_sealed.json"):
    try: d=json.load(open(H/p))
    except Exception: continue
    for c in (d if isinstance(d,list) else []):
        if isinstance(c,dict) and c.get("gap") is not None and c.get("anchor"):
            GAP.setdefault((c["sym"],c["anchor"]),f(c["gap"]))   # fallback only

# ---- DRAW is provenance, NOT a classification -------------------------------
# PLAY80 / TEST156 are DRAWS - which file a case was sampled into. They say
# nothing about the case. The classification axes are the BAND (from the gap)
# and SCHEDULED vs UNSCHEDULED. `draw` is kept for provenance and `sealed` for
# the seal rule; neither is ever reported as a count of case types.
DRAW={}
for p in ("SCHED_PLAY80_sealed.json","SCHED_TEST156_sealed.json","PLAY148_sealed.json",
          "BATCH1_sealed.json","HOLDOUT_sealed.json","BATCH2_sealed.json",
          "ARM18_sealed.json","earn5m_draw.json","broad_gaps.json"):
    try: d=json.load(open(H/p))
    except Exception: continue
    for c in (d if isinstance(d,list) else []):
        if isinstance(c,dict) and c.get("anchor"):
            DRAW.setdefault((c["sym"],c["anchor"]),p.replace("_sealed.json","").replace(".json",""))
T156={(c["sym"],c["anchor"]) for c in json.load(open(H/"SCHED_TEST156_sealed.json"))}

# ---- SCHEDULED and EVENT_TYPE: two different questions ----------------------
# The user, 2026-11-10: "when you say scheduled be more specific also. Maybe 2
# columns: 1) scheduled and 2) earnings (or other events)". Right - those are
# separate. SCHEDULED asks whether the date was publicly known in advance.
# EVENT_TYPE asks what the event was. Earnings is one scheduled event; an FDA
# date or an investor day is another, and we have no source for those.
#
# Source: data/earn_cal.json - SEC 8-K item 2.02 acceptance timestamps (UTC)
# for 2,788 names. The acceptance TIME matters, not the date: an 8-K accepted
# after the close belongs to the NEXT session's move.
#
# THREE-WAY, because absence is not evidence. A name missing from the calendar
# is UNKNOWN, not unscheduled - it may simply be outside the 2,788.
#   name in calendar, 8-K before the anchor open  -> scheduled=yes, earnings
#   name in calendar, nearest 8-K is NOT the mover -> scheduled=no  (this move
#                                                     was something else)
#   name absent from the calendar                 -> scheduled=unknown
try:
    _CAL=json.load(open(H/"data/earn_cal.json"))
except Exception:
    _CAL={}
import datetime as _dt
_OPEN=_dt.time(13,30); _CLOSE=_dt.time(20,0)   # EDT session in UTC
def _ts(z):
    try: return _dt.datetime.fromisoformat(z.replace("Z","+00:00"))
    except Exception: return None
SCHED={}; ETYPE={}; ANNUTC={}; ANNREL={}
for _sym,_v in _CAL.items():
    pass
def classify(sym,anchor):
    ev=(_CAL.get(sym) or {}).get("ev")
    if not ev: return ("unknown","unknown","","no_calendar_entry")
    a=_dt.date.fromisoformat(anchor); best=None
    for _d,_z in ev:
        t=_ts(_z)
        if t is None: continue
        if abs((t.date()-a).days)<=6:
            if best is None or abs((t.date()-a).days)<abs((best.date()-a).days): best=t
    if best is None:
        # ABSENCE IS ONLY EVIDENCE IF THE CALENDAR COULD HAVE SEEN IT.
        # data/earn_cal.json is a snapshot and earn_cal.py SKIPS names already
        # cached, so for 58 of 128 clean cases the stored history ended in
        # July/August 2026 - before the anchor. Calling those "not earnings"
        # had NKE, DAL, RTX and KMB down as unscheduled moves. If the name's
        # history does not reach the anchor we cannot say; only a calendar that
        # extends PAST the window and still shows nothing is evidence.
        last=max((d for d,_ in ev), default="")
        if last < anchor:
            return ("unknown","unknown","","calendar_ends_%s" % last)
        return ("no","other_or_unknown","","no_8K_in_window")
    if best.date()<a or (best.date()==a and best.time()<_OPEN):
        return ("yes","earnings",best.isoformat(),"before_anchor_open")
    if best.date()==a and best.time()<=_CLOSE:
        return ("yes","earnings",best.isoformat(),"intraday_on_anchor")
    # the release came after the anchor session - so the anchor move was NOT it
    return ("no","other_or_unknown",best.isoformat(),"8K_after_anchor")

# ---- exclusions ----
EX=json.load(open(H/"EXCLUDE.json"))
HARD={(v["sym"],v["anchor"]) for v in EX.values()
      if any(r["reason"] in ("TRUNCATED","NO_TICKS") for r in v["reasons"])}
SOFT=defaultdict(list)
for v in EX.values():
    for r in v["reasons"]:
        if r["reason"] not in ("TRUNCATED","NO_TICKS"):
            SOFT[(v["sym"],v["anchor"])].append(r["reason"])

# ---- OI / volume / close per contract-day ----
OI=defaultdict(dict); VOL=defaultdict(dict); CLOSE=defaultdict(dict)
for g in ("oi_exact.csv","oi15.csv"):
    try: rdr=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rdr:
        k=(r["sym"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        o=f(r.get("open_interest"),-1)
        if o is not None and o>0: OI[k][d]=o        # <=0 is MISSING, never zero
        v=f(r.get("volume"),-1)
        if v is not None and v>=0: VOL[k][d]=v
        c=f(r.get("close"),-1)
        if c is not None and c>0: CLOSE[k][d]=c

# ---- ANCHOR-DAY CLOSE (+ OI, VOLUME) FALLBACK, added 2026-11-17 ------------------------------
# oi_exact.csv / oi15.csv do not reach the late-October anchors, so `anchor_close`
# (and with it `multiple` and the case's priceable_share) was EMPTY for them and
# clean_set.py's ">= half priceable" rule dropped 25 unsealed cases that had
# nothing wrong with them - 11 of the 12 cases the frozen detector fires on.
# The option's daily close is in the October dxFeed candle file. FALLBACK ONLY:
# a close already supplied above is never overwritten.
try:
    for r in csv.DictReader(open(H/"DX_optcandle_perday_oct26.csv")):
        k=(r["under"],iso(r["expiry"]),f(r["strike"]),r["side"]); d=iso(r["date"])
        c=f(r.get("close"),-1)
        if c is not None and c>0: CLOSE[k].setdefault(d,c)
        # OI and VOLUME too (2026-11-17, same night): oi_prior/oi_next/doi were
        # 66% populated on the working set. On the 29,122 cells both sources
        # cover, OI is IDENTICAL on 99.7% and the rest differ by 1-13 contracts,
        # so a series that switches source can carry a dOI error of that size.
        o=f(r.get("open_interest"),-1)
        if o is not None and o>0: OI[k].setdefault(d,o)     # <=0 is MISSING
        v=f(r.get("volume"),-1)
        if v is not None and v>=0: VOL[k].setdefault(d,v)
except FileNotFoundError: pass

# ---- quotes / leans ----
# Strike keyed as a FLOAT on both sides. It used to be keyed as the raw CSV
# text ("105.0") and looked up as "%g" ("105"), which matched 40 of 92,232 rows.
LEAN={}; AGGR={}; BID={}; ASK={}; QSRC={}
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        k=(r["sym"],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        if r.get("lean") not in (None,""):
            LEAN[k]=f(r["lean"]); AGGR[k]=r.get("aggr","")
            BID[k]=f(r.get("bid")); ASK[k]=f(r.get("ask"))
        QSRC[k]=r.get("quote_src","") or "NO_QUOTE"
except FileNotFoundError: pass

# ---- stock: dollar volume and the spot path ----
# ticks_stock.csv is included because the 15-case rehearsal tape's cases have
# their stock prints there and nowhere else - without it those cases carried a
# zero stock dollar volume, which is the denominator of opt_to_stock_ratio.
STK=defaultdict(float); SPOT=defaultdict(dict)
for g in ("batch1_stock.csv","p1_stock.csv","p2_stock.csv","p3_stock.csv",
          "p4_stock.csv","ticks_stock.csv"):
    try: rows=list(csv.DictReader(open(H/g)))
    except FileNotFoundError: continue
    for r in rows:
        if "sym" not in r: continue
        c=(r["sym"],r["anchor"])
        STK[c]+=(f(r["size"],0) or 0)*(f(r["price"],0) or 0)
        SPOT[c][iso(r["date"])]=f(r["price"],0) or 0

# ---- QUOTE STATUS, three ways. The earlier two-way cut was wrong: it removed
# 31 of 36 UP10 cases that had simply never been attempted, because the fill
# queue was drawn from one draw file. "not reached yet" is not "unquotable".
QSTAT={}
_att=defaultdict(int); _res=defaultdict(int)
try:
    for r in csv.DictReader(open(H/"IB_nbbo_perorder_oct26.csv")):
        k=(r["sym"],r["anchor"]); _att[k]+=1
        if r.get("lean") not in (None,""): _res[k]+=1
except FileNotFoundError: pass
for k in _att: QSTAT[k]="RESOLVED" if _res[k] else "UNQUOTABLE"

# ---- ORDERS ----
O=defaultdict(lambda: {"size":0.,"prem":0.,"px":0.,"n":0,"cond":set(),"exch":set(),
                       "otm":None,"spot":None,"dte":None})
INST=defaultdict(set); nprint=0
for t in TAPES:
    try: rows=list(csv.DictReader(open(H/t)))
    except FileNotFoundError: continue
    for r in rows:
        c=(r["sym"],r["anchor"])
        if c in HARD or c in CASESET: continue          # BLIND: raw-only cases
        nprint+=1
        k=(c[0],c[1],iso(r["date"]),r["ts"],iso(r["expiry"]),f(r["strike"]),r["side"])
        d=O[k]; d["size"]+=f(r["size"],0) or 0; d["prem"]+=f(r["prem"],0) or 0
        d["px"]=f(r["price"],0) or 0; d["n"]+=1
        d["cond"].add(r.get("cond","")); d["exch"].add(r.get("exch",""))
        o_=f(r.get("otm_at_trade"))
        if o_ is not None: d["otm"]=o_
        sp=f(r.get("spot_at_trade"))
        if sp: d["spot"]=sp
        dd=f(r.get("dte_at_anchor"))
        if dd is not None: d["dte"]=dd
        INST[(c[0],c[1],r["ts"])].add((iso(r["expiry"]),f(r["strike"]),r["side"]))
print("  %d prints -> %d orders -> %d cases"
      % (nprint,len(O),len({(k[0],k[1]) for k in O})), flush=True)

# ---- case-level context ----
CPREM=defaultdict(float); CORD=defaultdict(int); CSTR=defaultdict(set)
SPREM=defaultdict(float); CDVOL=defaultdict(float)
for k,v in O.items():
    c=(k[0],k[1])
    CPREM[c]+=v["prem"]; CORD[c]+=1; CSTR[c].add((k[6],k[5]))
    SPREM[(c[0],c[1],k[2])]+=v["prem"]
    CDVOL[(c[0],c[1],k[2],k[4],k[5],k[6])]+=v["size"]
def seg(g):
    if g is None: return ""
    return "UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10"

COLS=["sym","anchor","gap","segment","scheduled","event_type","ann_utc","ann_vs_anchor",
      "draw","sealed","quote_status","soft_flags",
      "date","ts","is_anchor","sessions_before","expiry","strike","side",
      "lots","premium","price","n_prints","spot_at_trade","otm_at_trade","dte",
      "cond","leg_class","leg_type","n_venues","n_contracts_at_instant","is_sweep",
      "bid","ask","lean","aggr",
      "quote_src","oi_prior","oi_next","doi","contract_day_vol","order_share_of_cday","conversion",
      "anchor_close","multiple","pnl_per_5k","conversion_ok","lean_suspect",
      "case_premium","case_orders","case_strikes","session_premium",
      "share_of_case_premium","share_of_session_premium","case_stock_dollar_vol",
      "orphan_pct","is_orphan_8pct"]
ACT=defaultdict(set)
for k in O: ACT[(k[0],k[1],k[2],k[6])].add(k[5])
SESS=defaultdict(set)
for k in O:
    if k[2]<k[1]: SESS[(k[0],k[1])].add(k[2])
_CLS={}
for _k in {(k[0],k[1]) for k in O}:
    _CLS[_k]=classify(_k[0],_k[1])
w=csv.DictWriter(open(H/"blind"/"blind_orders_FULL.csv","w",newline=""),fieldnames=COLS)
w.writeheader(); nrow=0
for k,v in sorted(O.items()):
    sym,anch,date,ts,exp,strike,side=k
    c=(sym,anch)
    g=gap_from_series(sym,anch)
    if g is None: g=GAP.get(c)
    ck=(sym,exp,strike,side)
    ser=OI.get(ck,{}); prior=ser.get(date)
    nxt=sorted(x for x in ser if x>date)
    oin=ser[nxt[0]] if nxt else None
    doi=(oin-prior) if (prior is not None and oin is not None) else None
    cdv=VOL.get(ck,{}).get(date)
    cl=CLOSE.get(ck,{}); on=[x for x in cl if x>=anch]
    ac=cl[min(on)] if on else None
    mult=(ac/v["px"]) if (ac and v["px"]) else None
    cd={x for x in v["cond"] if x}
    leg=("MULTI" if cd & MULTI else "no-aggr" if cd & NOAGG else "single" if cd else "UNKNOWN")
    # leg_type: leg COUNT only, independent of whether an aggressor exists
    legt=("MULTI" if cd & MULTI else
          "SINGLE" if (cd & SINGLE or (BLANK_IS_SINGLE and not cd)) else
          "UNKNOWN")
    nv=len([x for x in v["exch"] if x])
    ncon=len(INST[(sym,anch,ts)])
    oth=[x for x in ACT[(sym,anch,date,side)] if abs(x-strike)>1e-9]
    orph=(min(abs(x-strike) for x in oth)/v["spot"]*100.0) if (oth and v["spot"]) else (999.0 if v["spot"] else None)
    qk=(sym,date,ts,exp,strike,side)   # all four normalised at load time
    ln=LEAN.get(qk)
    sb=len([d for d in SESS[c] if d>=date]) if date<anch else 0
    w.writerow({"sym":sym,"anchor":anch,"gap":g,"segment":seg(g),
      "scheduled":_CLS[c][0],"event_type":_CLS[c][1],
      "ann_utc":_CLS[c][2],"ann_vs_anchor":_CLS[c][3],
      "draw":DRAW.get(c,"unassigned"),
      "sealed":int(c in T156),"quote_status":QSTAT.get(c,"NOT_ATTEMPTED"),
      "soft_flags":"|".join(SOFT.get(c,[])),
      "date":date,"ts":ts,"is_anchor":int(date>=anch),"sessions_before":sb,
      "expiry":exp,"strike":strike,"side":side,"lots":v["size"],"premium":round(v["prem"],2),
      "price":v["px"],"n_prints":v["n"],"spot_at_trade":v["spot"],"otm_at_trade":v["otm"],
      "dte":v["dte"],"cond":",".join(sorted(cd)),"leg_class":leg,"leg_type":legt,"n_venues":nv,
      "n_contracts_at_instant":ncon,"is_sweep":int(ncon==1 and nv>=4 and leg!="MULTI"),
      "bid":BID.get(qk),"ask":ASK.get(qk),"lean":ln,"aggr":AGGR.get(qk,""),"quote_src":QSRC.get(qk,""),
      "oi_prior":prior,"oi_next":oin,"doi":doi,"contract_day_vol":cdv,
      "order_share_of_cday":(v["size"]/cdv) if cdv else None,
      # CONVERSION IS ONLY MEANINGFUL ON A LIQUID CONTRACT-DAY. 900 rows showed
      # dOI in the thousands against a contract-day volume of 1 lot (RTX 172.5P:
      # dOI 4,503 on 1 lot = "conversion 4503x"). That is a volume/OI source
      # mismatch, not a real build, and 94% of them have cdvol <= 5. Below a
      # 10-lot floor the ratio is left NULL and the row is marked not-ok.
      "conversion":(doi/cdv) if (doi is not None and cdv and cdv>=10) else None,
      "conversion_ok":int(doi is not None and bool(cdv) and (cdv or 0)>=10),
      # A print outside its own quoted spread means the quote was stale at that
      # instant. 6 rows. Kept, flagged, never silently treated as a clean lean.
      "lean_suspect":int(ln is not None and abs(ln)>1.6),
      "anchor_close":ac,"multiple":mult,
      "pnl_per_5k":(5000*(mult-1)) if mult is not None else None,
      "case_premium":round(CPREM[c],2),"case_orders":CORD[c],"case_strikes":len(CSTR[c]),
      "session_premium":round(SPREM[(sym,anch,date)],2),
      "share_of_case_premium":(v["prem"]/CPREM[c]) if CPREM[c] else None,
      "share_of_session_premium":(v["prem"]/SPREM[(sym,anch,date)]) if SPREM[(sym,anch,date)] else None,
      "case_stock_dollar_vol":round(STK.get(c,0.0),0),
      "orphan_pct":round(orph,2) if orph is not None else None,
      "is_orphan_8pct":int(orph>=8.0) if orph is not None else None})
    nrow+=1
print("  blind_orders_FULL.csv: %d rows, %d columns" % (nrow,len(COLS)), flush=True)
