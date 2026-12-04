"""Case-level roll-up of playground_orders_b1t2.csv + a COVERAGE AUDIT.

My own rule (feedback-doubt-your-own-numbers): sanity-check for impossible
values BEFORE reporting. So this prints, per column, how much is actually
populated - a table with 48 columns is worthless if 40 of them are empty.
"""
import csv, math, statistics as st
from collections import defaultdict
R=list(csv.DictReader(open("playground_orders_b1t2.csv")))
COLS=list(R[0].keys())
print("ORDERS: %d rows" % len(R))
print()
print("COLUMN COVERAGE (non-empty share of all order rows)")
print("-"*62)
for c in COLS:
    n=sum(1 for r in R if r[c] not in ("","None",None))
    print("  %-26s %7d  %5.1f%%" % (c,n,100.0*n/len(R)))

def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d

# sanity: impossible values
print()
print("SANITY CHECKS")
print("-"*62)
bad=defaultdict(int)
for r in R:
    if (f(r["lots"]) or 0)<=0: bad["lots <= 0"]+=1
    if (f(r["premium"]) or 0)<0: bad["negative premium"]+=1
    l=f(r["lean"])
    if l is not None and (l<-1.6 or l>1.6): bad["lean outside [-1.6,1.6]"]+=1
    m=f(r["multiple"])
    if m is not None and m<0: bad["negative multiple"]+=1
    s=f(r["order_share_of_cday"])
    if s is not None and s>1.02: bad["order > its own contract-day volume"]+=1
    cv=f(r["conversion"])
    if cv is not None and cv>1.5: bad["conversion > 1.5"]+=1
    sp=f(r["share_of_case_premium"])
    if sp is not None and sp>1.001: bad["share of case premium > 1"]+=1
    if r["date"]>r["anchor"] and r["is_anchor"]!="1": bad["post-anchor not flagged"]+=1
print("  "+("\n  ".join("%-42s %d" % (k,v) for k,v in sorted(bad.items())) if bad else "no impossible values found"))

# ---- case table ----
C=defaultdict(list)
for r in R: C[(r["sym"],r["anchor"])].append(r)
OUT=["sym","anchor","gap","segment","scheduled","event_type","ann_utc","ann_vs_anchor",
     "draw","sealed","quote_status","soft_flags",
     "sessions","first_date","last_pre_date","orders","orders_pre","prints",
     "premium_all","premium_pre","call_prem_pre","put_prem_pre","call_share_pre",
     "strikes","expiries","median_lots","p95_lots","max_lots","max_order_prem",
     "leg_multi_share","leg_noagg_share","leg_unknown_share",
     "orders_quoted","quoted_share","lean_long_share","mean_lean",
     "orders_with_doi","median_conversion","spot_first","spot_last_pre",
     "stock_dollar_vol","opt_to_stock_ratio","orphans_8pct","priceable_share"]
w=csv.DictWriter(open("playground_cases_b1t2.csv","w",newline=""),fieldnames=OUT); w.writeheader()
for (sym,anch),rows in sorted(C.items()):
    pre=[r for r in rows if r["is_anchor"]=="0"]
    if not pre: pre=rows
    pp=sum(f(r["premium"],0) for r in pre)
    cp=sum(f(r["premium"],0) for r in pre if r["side"]=="C")
    lots=sorted(f(r["lots"],0) for r in pre)
    leans=[f(r["lean"]) for r in pre if f(r["lean"]) is not None]
    conv=[f(r["conversion"]) for r in pre if f(r["conversion"]) is not None]
    sp0=[f(r["spot_at_trade"]) for r in pre if f(r["spot_at_trade"])]
    sdv=f(rows[0]["case_stock_dollar_vol"],0) or 0
    nleg=lambda k: sum(1 for r in pre if r["leg_class"]==k)/len(pre)
    w.writerow({"sym":sym,"anchor":anch,"gap":rows[0]["gap"],"segment":rows[0]["segment"],
      "scheduled":rows[0]["scheduled"],"event_type":rows[0]["event_type"],
      "ann_utc":rows[0]["ann_utc"],"ann_vs_anchor":rows[0]["ann_vs_anchor"],
      "draw":rows[0]["draw"],
      "sealed":rows[0]["sealed"],"quote_status":rows[0]["quote_status"],
      "soft_flags":rows[0]["soft_flags"],
      "sessions":len({r["date"] for r in pre}),"first_date":min(r["date"] for r in pre),
      "last_pre_date":max(r["date"] for r in pre),
      "orders":len(rows),"orders_pre":len(pre),"prints":sum(int(r["n_prints"]) for r in rows),
      "premium_all":round(sum(f(r["premium"],0) for r in rows),0),"premium_pre":round(pp,0),
      "call_prem_pre":round(cp,0),"put_prem_pre":round(pp-cp,0),
      "call_share_pre":round(cp/pp,4) if pp else None,
      "strikes":len({(r["side"],r["strike"]) for r in pre}),
      "expiries":len({r["expiry"] for r in pre}),
      "median_lots":st.median(lots) if lots else None,
      "p95_lots":lots[int(.95*(len(lots)-1))] if lots else None,
      "max_lots":max(lots) if lots else None,
      "max_order_prem":round(max(f(r["premium"],0) for r in pre),0),
      "leg_multi_share":round(nleg("MULTI"),4),"leg_noagg_share":round(nleg("no-aggr"),4),
      "leg_unknown_share":round(nleg("UNKNOWN"),4),
      "orders_quoted":len(leans),"quoted_share":round(len(leans)/len(pre),4),
      "lean_long_share":round(sum(1 for l in leans if l>0)/len(leans),4) if leans else None,
      "mean_lean":round(st.mean(leans),4) if leans else None,
      "orders_with_doi":sum(1 for r in pre if r["doi"] not in ("","None")),
      "median_conversion":round(st.median(conv),4) if conv else None,
      "spot_first":sp0[0] if sp0 else None,"spot_last_pre":sp0[-1] if sp0 else None,
      "stock_dollar_vol":round(sdv,0),
      "opt_to_stock_ratio":round(pp/sdv,5) if sdv else None,
      "orphans_8pct":sum(1 for r in pre if r["is_orphan_8pct"]=="1"),
      "priceable_share":round(sum(1 for r in pre if r["multiple"] not in ("","None"))/len(pre),4)})
print()
print("playground_cases_b1t2.csv: %d cases, %d columns" % (len(C),len(OUT)))
