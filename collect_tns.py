"""FORWARD TICK COLLECTOR — dxFeed TimeAndSale.

The user, 2026-11-09: "SO, yes, you need bid/ask". This is the feed that gives
it without a second request.

WHY THIS AND NOT IB
Every IB large order needs a separate reqHistoricalTicks call for its quote,
and the contract has to qualify first. On the 128-case clean set that produced
3,025 resolved quotes against 3,394 NO_CONTRACT failures - and clause i is a
GATE, so an unquoted order abstains. dxFeed TimeAndSale carries, ON EACH TRADE
RECORD:
    bid_price / ask_price        the NBBO AT the trade instant
    aggressor_side               BUY or SELL, 100% populated (measured on 900)
    spread_leg                   TRUE on 31% of trades, 41% of >=25 lots
    exchange_sale_conditions     the OPRA condition codes
    size, exchange_code, buyer, seller
So the lean needs no second request and the aggressor is STATED, not inferred
from where the print sits in the spread. Both clause-i abstention branches -
"no quote" and "no aggressor exists" - disappear.

THE CONSTRAINT: this is a LIVE stream. It cannot reach back. It changes cases
from the day it starts running; the 128 already collected can only be filled
through IB. That is why fill_quotes_all.py still matters.

RATE LIMIT: the streamer dies with "Your subscription rate is too high" if
symbols go out too fast (it killed an earlier probe outright). Subscriptions
are batched and paced, and the batch size and delay are arguments.

APPEND ONLY. The file is cumulative and is never rewritten - a truncating
writer has already destroyed resolved quotes twice in this project.

Usage:
    python3.12 collect_tns.py WATCH.txt [max_symbols]
    WATCH.txt = one underlying per line, blank lines and # comments ignored
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import asyncio, csv, json, pathlib, sys
from datetime import date, timedelta, datetime, timezone
sys.path.insert(0,FERDINAND_HOME)
import ferdinand_journal as fdj
from tastytrade.dxfeed import TimeAndSale
from tastytrade.streamer import DXLinkStreamer
from anyio import Event as AnyioEvent

H=pathlib.Path(SPOOR_HOME)
DST=H/"DX_optprint_pertrade_fwd.csv"
COLS=["recv_utc","event_symbol","under","expiry","side","strike","trade_utc",
      "price","size","bid_price","ask_price","lean","aggressor_side","spread_leg",
      "exchange_code","exchange_sale_conditions","trade_through_exempt",
      "buyer","seller","ext_hours","valid_tick","seq"]
BATCH=int(sys.argv[3]) if len(sys.argv)>3 else 100
PACE =float(sys.argv[4]) if len(sys.argv)>4 else 1.0
BAND =0.20          # strikes within +-20% of the last close
ITM_BAND=0.05       # keep the mirror leg only within 5% of spot - that is
                    # where covered-call writing and delta hedging sit, so it
                    # is the control population. Beyond it an ITM call is a
                    # stock substitute and not worth a subscription slot.
NEXP =2             # the 2 expiries that straddle the event. The ceiling was
                    # MEASURED at 6,936 symbols (probe_ceiling.py), not 900, so
                    # the budget goes on NAMES rather than far expiries: 2
                    # expiries is 26 symbols a name and ~266 names at once.
MAXSYM=int(sys.argv[2]) if len(sys.argv)>2 else 3000

def expiries(n=NEXP):
    out,x=[],date.today()+timedelta(days=1)
    while len(out)<n:
        if x.weekday()==4: out.append(x)
        x+=timedelta(days=1)
    # MONTHLY-ONLY NAMES: 8 of 50 names once returned ZERO options for "the
    # next 4 Fridays" because they list monthlies only. Add the next two
    # 3rd-Fridays so those names are not silently absent.
    for mo in (0,1):
        y,m=date.today().year,date.today().month+mo
        y,m=(y+1,m-12) if m>12 else (y,m)
        d=date(y,m,1)
        d+=timedelta(days=(4-d.weekday())%7+14)
        if d>date.today() and d not in out: out.append(d)
    return sorted(out)

def strikes(px):
    # a usable grid without the chain: 1/2/5 steps by price level
    step=0.5 if px<25 else 1.0 if px<100 else 2.5 if px<250 else 5.0 if px<600 else 10.0
    lo,hi=px*(1-BAND),px*(1+BAND)
    k=round(lo/step)*step; out=[]
    while k<=hi:
        out.append(round(k,2) if step<1 else round(k)); k+=step
    return out

PINS = H/"tns_pinned.json"   # strike grid FROZEN per name at first sight

def build(watch):
    # OTM ON EACH SIDE, PLUS A 5% ITM MIRROR BAND.
    # Forward data cannot be refetched, so the question is only where the
    # subscription budget goes. The measured ceiling is 6,936 symbols. Full
    # both-sides coverage costs 52 symbols a name and fits 133; OTM plus a 5%
    # ITM band costs 26 and fits 266. Cases are the binding shortage - the
    # far-OTM test needs ~1,290 - so names win over strikes we have no
    # hypothesis about. The 5% band is kept because losing the control
    # population is how the $10k premium floor biased everything on 2026-11-10.
    DAILY=json.load(open(H/"broad_daily.json"))
    # PIN THE STRIKE GRID PER NAME AT FIRST SIGHT.
    # This function used to rebuild the band from the LATEST close every
    # morning, so as a stock moved its original strikes fell out of coverage -
    # and a moving stock is exactly what we are trying to catch.
    # MEASURED COST, 2026-11-12: PNR's 11-20 C52.5 traded 1,214 contracts on
    # its build session and this collector captured ZERO. Same for TXT C77.5,
    # VSAT C65 and CRDO C180. FOUR of the seven contracts we had to price from
    # daily closes instead of our own tape were UP10 WINNERS - so the corpus
    # was biased AGAINST the cases that worked. It is also what lost LUNR's
    # $11 call on 11-11 and 11-12 as the stock ran from 11.82 to 13.74.
    # oi_track.py already pins; this is the same fix on the tick side.
    try: P=json.loads(PINS.read_text())
    except Exception: P={}
    exps=expiries(); syms=[]; meta={}; skipped=[]; pinned=0
    for u in watch:
        ser=DAILY.get(u)
        if not ser: skipped.append(u); continue
        if u not in P:
            P[u]={"strikes":strikes(ser[max(ser)]),"spot":ser[max(ser)],
                  "pinned":str(date.today())}
            pinned+=1
        px=P[u]["spot"]
        for e in exps:
            for k in P[u]["strikes"]:
                m=(k/px-1.0) if px>0 else 0.0
                sides=set()
                if m>0:  sides.add("C")                       # OTM call
                if m<0:  sides.add("P")                       # OTM put
                if abs(m)<=ITM_BAND: sides |= {"C","P"}       # the mirror band
                for sd in sorted(sides):
                    s2=".%s%s%s%g" % (u,e.strftime("%y%m%d"),sd,k)
                    syms.append(s2); meta[s2]=(u,e.isoformat(),sd,k)
    if skipped: print("  no close on file, skipped: %s" % ",".join(skipped[:12]),flush=True)
    try:
        PINS.write_text(json.dumps(P,indent=1))
        if pinned: print("  PINNED the strike grid for %d new name(s); %d held from before"
                         % (pinned,len(P)-pinned),flush=True)
        drift=[u for u in watch if u in P and DAILY.get(u)
               and abs(float(DAILY[u][max(DAILY[u])])/P[u]["spot"]-1)>0.15]
        if drift:
            print("  NOTE: %s moved >15%% since pinning - grid intentionally NOT re-centred"
                  % ",".join(drift[:8]),flush=True)
    except Exception as e:
        print("  could not write %s: %s" % (PINS.name,str(e)[:50]),flush=True)
    return syms,meta,exps

def main():
    wf=sys.argv[1] if len(sys.argv)>1 else "WATCH.txt"
    watch=[l.split("#")[0].strip().upper() for l in open(H/wf)]
    watch=[w for w in watch if w]
    syms,meta,exps=build(watch)
    if len(syms)>MAXSYM:
        # drop whole NAMES from the tail, never part of a name's chain: a
        # partially covered name is a hole that cannot be filled afterwards,
        # and the watchlist is already ordered by option liquidity.
        keep=[]; per={}
        for u in watch:
            n=[x for x in syms if meta[x][0]==u]
            if len(keep)+len(n)>MAXSYM: break
            keep+=n; per[u]=len(n)
        print("  %d symbols exceeds the %d cap - keeping %d whole names of %d"
              % (len(syms),MAXSYM,len(per),len(watch)),flush=True)
        print("  dropped: %s" % ",".join(u for u in watch if u not in per and u in
              {meta[x][0] for x in syms}),flush=True)
        syms=keep
    # ---- EQUITY TimeAndSale, added 2026-11-14 -------------------------------
    # WHY. The dealer's stock hedge is the only observable that separates a real
    # informed option buy from the dealer's own hedging flow, and the hedge is
    # 10-20x below the PRICE noise floor ([[hedge-footprint-not-in-price]]:
    # 840-12,000 shares against millions of shares a day, 2-5bp of impact inside
    # 50bp of scatter). So we cannot infer the hedge from price. We CAN observe
    # it directly, because dxFeed reports an aggressor side on equities exactly
    # as it does on options.
    #   a real informed CALL buy -> dealer BUYS stock
    #   a dealer's own call buy  -> hedging a sold put -> he SELLS stock
    # And for the eventual DOWN arm: a real bearish view buys puts and SELLS
    # stock; a dealer hedging buys puts and BUYS stock. That stock leg is the
    # distinguishing feature and we were blind to it.
    #
    # WE DO NOT STORE THE PRINTS. Equity TnS runs ~60x the option print rate -
    # roughly a million rows a day across 20 names, which would both fill the
    # disk and crowd the option stream in the same listener. What the test needs
    # is NET SIGNED VOLUME PER MINUTE, so prints are aggregated on the fly into
    # one row per (symbol, minute): ~7,800 rows a day. Cheap in symbols too -
    # about 20 against a 6,000 budget.
    eq_syms = sorted(watch)
    for _u in eq_syms:
        meta[_u] = (_u, "", "", "")        # so `under` is populated for equities
    from collections import Counter as _C
    print("  %d underlyings, expiries %s" % (len(watch),[str(e) for e in exps]),flush=True)
    print("  + %d EQUITY symbols for signed per-minute flow" % len(eq_syms),flush=True)
    print("  sides: %s" % dict(_C(meta[x][2] for x in syms)),flush=True)
    print("  %d option symbols, batches of %d paced %.1fs" % (len(syms),BATCH,PACE),flush=True)
    new = not DST.exists()
    fh=open(DST,"a",newline="")          # APPEND - never rewrite
    w=csv.DictWriter(fh,fieldnames=COLS)
    if new: w.writeheader(); fh.flush()

    async def run():
        s=await fdj.get_session()
        n=0
        async with DXLinkStreamer(s) as st_:
            cs="TimeAndSale"
            st_._subscription_state[cs]=AnyioEvent()
            await st_._channel_request(cs,0.1)
            await st_._subscription_state[cs].wait()
            for i in range(0,len(syms),BATCH):
                await st_._websocket.send_json({"type":"FEED_SUBSCRIPTION",
                    "channel":st_._channels[cs],
                    "add":[{"symbol":x,"type":cs} for x in syms[i:i+BATCH]]})
                await asyncio.sleep(PACE)
            # equities last, so a failure here cannot cost the option stream
            await st_._websocket.send_json({"type":"FEED_SUBSCRIPTION",
                "channel":st_._channels[cs],
                "add":[{"symbol":x,"type":cs} for x in eq_syms]})
            await asyncio.sleep(PACE)
            print("  subscribed; listening",flush=True)
            # HEARTBEAT: a silent stream and a dead stream looked identical.
            import asyncio as _a
            async def _hb():
                last=-1
                while True:
                    await _a.sleep(120)
                    print("    heartbeat: %d trades%s" % (n, "" if n!=last else
                          "  <-- NO NEW TRADES IN 120s"),flush=True)
                    last=n
            _hbt=_a.create_task(_hb())
            # per-minute signed equity flow, flushed on the minute boundary
            EQ = DST.parent/"DX_eqflow_permin_fwd.csv"
            eqnew = not EQ.exists()
            eqfh = open(EQ,"a",newline="")
            EQCOLS=["sym","minute_utc","buy_vol","sell_vol","undef_vol",
                    "buy_n","sell_n","undef_n","last_px"]
            eqw = csv.DictWriter(eqfh,fieldnames=EQCOLS)
            if eqnew: eqw.writeheader(); eqfh.flush()
            eqagg={}
            def eqflush(before=None):
                done=[kk for kk in eqagg if before is None or kk[1]<before]
                for kk in done:
                    v=eqagg.pop(kk)
                    eqw.writerow({"sym":kk[0],"minute_utc":kk[1],
                        "buy_vol":v["bv"],"sell_vol":v["sv"],"undef_vol":v["uv"],
                        "buy_n":v["bn"],"sell_n":v["sn"],"undef_n":v["un"],
                        "last_px":v["px"]})
                if done: eqfh.flush()
                return len(done)

            # BUGFIX 2026-11-15: eqflush was called ONLY from `if n%20==0`, which
            # counts OPTION trades, and was ABSENT from the outer finally block
            # because it is local to run(). The stream has been dying minutes
            # after the open all week, so every session accumulated equity
            # minutes in memory and lost all of them on exit - which is why
            # DX_eqflow_permin_fwd.csv had a header and ZERO rows since it was
            # added on 2026-11-14. Per-minute signed equity flow CANNOT be
            # backfilled, so each lost session is lost permanently.
            # The flow matters because it is the only observable that separates
            # a real informed option buy from a dealer's own hedge, and - after
            # 2026-11-15's finding that bought puts are protection rather than
            # informed bets - it is where the DOWN arm has to live.
            try:
              async for e in st_.listen(TimeAndSale):
                  u,ex,sd,k=meta.get(e.event_symbol,("","","",""))
                  # EQUITY print: no expiry. Aggregate, never store the print.
                  if ex=="" and u and not str(e.event_symbol).startswith("."):
                      try:
                          mi=datetime.fromtimestamp(e.time/1000,timezone.utc).strftime("%Y-%m-%dT%H:%M")
                      except Exception:
                          continue
                      kk=(u,mi)
                      v=eqagg.get(kk)
                      if v is None:
                          v=eqagg[kk]={"bv":0.0,"sv":0.0,"uv":0.0,"bn":0,"sn":0,"un":0,"px":""}
                      try: sz=float(e.size or 0)
                      except Exception: sz=0.0
                      side=(e.aggressor_side or "").upper()
                      if side=="BUY":    v["bv"]+=sz; v["bn"]+=1
                      elif side=="SELL": v["sv"]+=sz; v["sn"]+=1
                      else:              v["uv"]+=sz; v["un"]+=1
                      try: v["px"]=float(e.price)
                      except Exception: pass
                      if len(eqagg)>400:      # flush everything older than the newest minute
                          eqflush(before=max(x[1] for x in eqagg))
                      continue
                  b=float(e.bid_price) if e.bid_price not in (None,"") else None
                  a=float(e.ask_price) if e.ask_price not in (None,"") else None
                  px=float(e.price) if e.price not in (None,"") else None
                  lean=""
                  if b is not None and a is not None and px is not None and a>b:
                      mid=(a+b)/2.0; half=(a-b)/2.0
                      if half>0: lean=round((px-mid)/half,4)
                  w.writerow({"recv_utc":datetime.now(timezone.utc).isoformat(),
                      "event_symbol":e.event_symbol,"under":u,"expiry":ex,"side":sd,"strike":k,
                      "trade_utc":(datetime.fromtimestamp(e.time/1000,timezone.utc).isoformat()
                                   if e.time else ""),
                      "price":px,"size":e.size,"bid_price":b,"ask_price":a,"lean":lean,
                      "aggressor_side":e.aggressor_side,"spread_leg":e.spread_leg,
                      "exchange_code":e.exchange_code,
                      "exchange_sale_conditions":e.exchange_sale_conditions,
                      "trade_through_exempt":(e.trade_through_exempt or "").replace("\x00",""),  # dxFeed sends \x00 for "no flag"; 2026-11-17
                      "buyer":e.buyer,"seller":e.seller,
                      "ext_hours":e.extended_trading_hours,"valid_tick":e.valid_tick,
                      "seq":e.sequence})
                  n+=1
                  # FLUSH EVERY 20, NOT 200 - fixed 2026-11-13. At the observed
                  # ~13 trades/min a 200-trade flush meant the file looked EMPTY
                  # for 15 minutes and a crash discarded up to 199 trades. The
                  # morning's 57 trades only reached disk via the finally block.
                  if n%20==0: fh.flush(); eqflush(before=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M"))
                  if n%200==0: print("    %d trades" % n,flush=True)
            finally:
                # flush EVERY pending minute, not just the completed ones
                _nf = eqflush(None)
                try: eqfh.flush(); eqfh.close()
                except Exception: pass
                print("  equity flow: %d minute-rows written to %s"
                      % (_nf, EQ.name), flush=True)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
    finally:
        fh.flush(); fh.close()
        print("  appended to %s" % DST,flush=True)

if __name__=="__main__":
    main()
