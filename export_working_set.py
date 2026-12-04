"""THE THREE WORKING-SET FILES (2026-11-17). User: "At the end I need 3 files very
clean: playground with TimesAndSales trades, with bid/ask, OI, spot 1 min."
Scope: CLEAN_SCHED_cases.csv - clean, STRICTLY scheduled, unsealed, COMPLETE
cases from playground_orders.csv ONLY. B1/T2 removed 2026-11-17 (user).

  WS_trades.csv      one row per ORDER = all IB prints sharing (instant, contract),
                     the playground's unit. Pre-anchor AND anchor-day rows, with
                     is_anchor marked. bid/ask/aggr = IB NBBO before the trade;
                     EMPTY = never quoted (contract expired first), never a value.
                     bought_sold  BOUGHT / SOLD / MID / UNKNOWN - from aggr (LONG / SHORT /
                                  INSIDE / no quote), aggr_rule.py
                     legs         SINGLE / SPREAD / UNKNOWN - from leg_type (OPRA condition
                                  code; IB's dropped uppercase I read as single-leg)
                     cday_ask_share  FALLBACK side evidence for unquoted orders: ask_volume /
                                  (ask_volume + bid_volume) of that CONTRACT-DAY, from the
                                  daily candle. NOT order-level - a day-level aggregate.
  WS_oi.csv          one row per (contract, date): open_interest, volume, close,
                     bid_volume, ask_volume, source. Sources merged with priority
                     DX_optcandle_perday_oct26.signed > oi_exact > oi15
                     (they agree on OI in 99.7% of shared cells). OI <= 0 is EMPTY.
  WS_spot_1min.csv   one row per (case, minute): open, high, low, close, volume.
                     IB_eqbar_1min_oct26.csv (OHLC).
Usage: export_working_set.py [playground_orders_path]   (path override = preview)
"""
# Paths: override with environment variables SPOOR_HOME, FERDINAND_HOME, SPOOR_SCRATCH, SECRETS_DIR.
import os as _os
SPOOR_HOME = _os.environ.get("SPOOR_HOME", _os.path.dirname(_os.path.abspath(__file__)))
FERDINAND_HOME = _os.environ.get("FERDINAND_HOME", _os.path.dirname(_os.path.dirname(SPOOR_HOME)))
SPOOR_SCRATCH = _os.environ.get("SPOOR_SCRATCH", _os.path.join(SPOOR_HOME, "scratch"))
SECRETS_DIR = _os.environ.get("SECRETS_DIR", _os.path.dirname(FERDINAND_HOME))
import csv, sys, pathlib
from collections import Counter
csv.field_size_limit(10**9)
H = pathlib.Path(SPOOR_HOME)
PG = sys.argv[1] if len(sys.argv) > 1 else str(H/"playground_orders.csv")
OUTDIR = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else H
CASES = {(r["sym"], r["anchor"]): r for r in csv.DictReader(open(H/"CLEAN_SCHED_cases.csv"))}
def iso(e): e=(e or "").strip(); return "%s-%s-%s"%(e[:4],e[4:6],e[6:8]) if len(e)==8 and "-" not in e else e[:10]
def fl(x):
    try: return float(x)
    except Exception: return None
# ---------- 1. trades ----------
KEEP = ["sym","anchor","gap","segment","draw","date","ts","is_anchor","sessions_before",
        "expiry","strike","side","lots","price","premium","n_prints","cond","leg_type","n_venues",
        "spot_at_trade","otm_at_trade","dte","bid","ask","lean","aggr","quote_src",
        "oi_prior","oi_next","doi","contract_day_vol"]
contracts = set(); tq = Counter(); tn = Counter()
for of, path in (("playground_orders.csv", PG),):
    for r in csv.DictReader(open(path, newline="")):
        c = (r["sym"], r["anchor"])
        if c in CASES and CASES[c]["orders_file"] == of:
            contracts.add((r["sym"], iso(r["expiry"]), fl(r["strike"]), r["side"]))
OI = {}
for fn, ucol in (("DX_optcandle_perday_oct26.signed.csv","under"),("oi_exact.csv","sym"),("oi15.csv","sym")):
    for r in csv.DictReader(open(H/fn)):
        k = (r.get(ucol) or r.get("under") or r.get("sym"), iso(r["expiry"]), fl(r["strike"]), r["side"])
        if k not in contracts: continue
        kd = k + (iso(r["date"]),)
        if kd in OI: continue
        o = fl(r.get("open_interest"))
        OI[kd] = {"sym":k[0],"expiry":k[1],"strike":k[2],"side":k[3],"date":kd[4],
                  "open_interest": o if (o is not None and o > 0) else "",
                  "volume": r.get("volume",""), "close": r.get("close",""),
                  "bid_volume": r.get("bid_volume",""), "ask_volume": r.get("ask_volume",""), "source": fn}
def ask_share(kd):
    v = OI.get(kd)
    if not v: return ""
    a, b = fl(v["ask_volume"]), fl(v["bid_volume"])
    return round(a/(a+b), 4) if (a is not None and b is not None and a+b > 0) else ""
BS = {"LONG":"BOUGHT", "SHORT":"SOLD", "INSIDE":"MID", "OUTSIDE":"MID"}
LG = {"SINGLE":"SINGLE", "MULTI":"SPREAD"}
with open(OUTDIR/"WS_trades.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["orders_file"]+KEEP+["bought_sold","legs","cday_ask_share"]); w.writeheader()
    for of, path in (("playground_orders.csv", PG),):
        for r in csv.DictReader(open(path, newline="")):
            c = (r["sym"], r["anchor"])
            if c not in CASES or CASES[c]["orders_file"] != of: continue
            row = {k: ("" if r.get(k) in (None, "None") else r.get(k, "")) for k in KEEP}
            row["expiry"] = iso(row["expiry"]); row["orders_file"] = of
            row["bought_sold"] = BS.get(row["aggr"], "UNKNOWN") if row["bid"] != "" else "UNKNOWN"
            row["legs"] = LG.get(row["leg_type"], "UNKNOWN")
            row["cday_ask_share"] = ask_share((r["sym"], iso(r["expiry"]), fl(r["strike"]), r["side"], iso(r["date"])))
            w.writerow(row); tn[of] += 1; tq[of] += row["bid"] != ""
print("WS_trades.csv: %d orders, %d cases | with bid/ask: %s" % (sum(tn.values()), len(CASES),
      {k: "%d of %d (%.1f%%)" % (tq[k], tn[k], 100*tq[k]/max(tn[k],1)) for k in tn}))
import collections as _c
_T=list(csv.DictReader(open(OUTDIR/"WS_trades.csv")))
print("   bought_sold", dict(_c.Counter(r["bought_sold"] for r in _T)), "| legs", dict(_c.Counter(r["legs"] for r in _T)),
      "| cday_ask_share filled %.1f%%" % (100*sum(1 for r in _T if r["cday_ask_share"]!="")/len(_T)))
# ---------- 2. OI (built above) ----------
with open(OUTDIR/"WS_oi.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["sym","expiry","strike","side","date","open_interest","volume","close","bid_volume","ask_volume","source"])
    w.writeheader(); w.writerows(sorted(OI.values(), key=lambda x: (x["sym"],x["expiry"],x["strike"],x["side"],x["date"])))
hit = {(v["sym"],v["expiry"],v["strike"],v["side"]) for v in OI.values()}
print("WS_oi.csv: %d contract-days, %d of %d traded contracts covered (%.1f%%), OI populated %.1f%% | by source %s"
      % (len(OI), len(hit), len(contracts), 100*len(hit)/max(len(contracts),1),
         100*sum(1 for v in OI.values() if v["open_interest"] != "")/max(len(OI),1), dict(Counter(v["source"] for v in OI.values()))))
# ---------- 3. spot 1-min ----------
n = 0; covered = set()
with open(OUTDIR/"WS_spot_1min.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["sym","anchor","minute_utc","open","high","low","close","volume","source"])
    for r in csv.DictReader(open(H/"IB_eqbar_1min_oct26.csv")):
        c = (r["sym"], r["anchor"])
        if c in CASES and CASES[c]["orders_file"] == "playground_orders.csv":
            w.writerow([r["sym"],r["anchor"],r["minute_utc"],r["open"],r["high"],r["low"],r["close"],r["volume"],"IB_eqbar_1min_oct26.csv"]); n += 1; covered.add(c)
print("WS_spot_1min.csv: %d bars, %d of %d cases have bars" % (n, len(covered), len(CASES)))
