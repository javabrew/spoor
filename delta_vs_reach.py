"""Show that DELTA and REACH are the same variable: same selection, complementary AUC.

The user: "Results same? Show". Neither field is stored - both need IV - so IV is
backed out of the TRADE PRICE by bisection, then both are computed from it.
r = 0 (23 DTE, immaterial).
"""
import csv
from math import log, sqrt, exp, erf

def N(x): return 0.5 * (1.0 + erf(x / sqrt(2.0)))
def bs_call(S, K, T, s):
    if s <= 0 or T <= 0: return max(S - K, 0.0)
    d1 = (log(S/K) + 0.5*s*s*T) / (s*sqrt(T)); d2 = d1 - s*sqrt(T)
    return S*N(d1) - K*N(d2)
def iv(S, K, T, px):
    lo, hi = 1e-4, 8.0
    if px <= max(S-K, 0.0) + 1e-9 or px >= S: return None
    for _ in range(80):
        m = 0.5*(lo+hi)
        if bs_call(S, K, T, m) < px: lo = m
        else: hi = m
    return 0.5*(lo+hi)
def delta(S, K, T, s):
    d1 = (log(S/K) + 0.5*s*s*T) / (s*sqrt(T)); return N(d1)
def f(x, d=None):
    try: return float(x)
    except (TypeError, ValueError): return d

BREACH = {"AXGN","KNSA"}
rows = []
for r in csv.DictReader(open("playground_orders.csv")):
    if r["scheduled"]!="yes" or r["sym"] in BREACH:            continue
    if str(r["is_anchor"]).lower() in ("true","1"):            continue
    if r["side"]!="C" or r["leg_type"]!="SINGLE":              continue
    S, K, T, px, g = (f(r["spot_at_trade"]), f(r["strike"]),
                      f(r["dte"]), f(r["price"]), f(r["gap"]))
    if None in (S,K,T,px,g) or S<=0 or K<=0 or T<=0 or px<=0:  continue
    T = T/365.0
    s = iv(S, K, T, px)
    if s is None or s<=0.01 or s>=7.9:                         continue
    dl = delta(S, K, T, s)
    rc = (K - S) / (S * s * sqrt(T))
    rows.append((rc, dl, g>=10, s))

print("  %d outright pre-anchor CALL orders with a solvable IV" % len(rows))
n = len(rows)

# 1. rank agreement
rr = sorted(range(n), key=lambda i: rows[i][0])
dd = sorted(range(n), key=lambda i: rows[i][1])
rank_r = [0]*n; rank_d = [0]*n
for p,i in enumerate(rr): rank_r[i] = p
for p,i in enumerate(dd): rank_d[i] = p
mr = sum(rank_r)/n; md = sum(rank_d)/n
cov = sum((rank_r[i]-mr)*(rank_d[i]-md) for i in range(n))
vr = sqrt(sum((rank_r[i]-mr)**2 for i in range(n))); vd = sqrt(sum((rank_d[i]-md)**2 for i in range(n)))
print("  SPEARMAN rank correlation, reach vs delta:  %+.6f" % (cov/(vr*vd)))

# 2. AUC each way
def auc(vals, lab):
    pos = [v for v,l in zip(vals,lab) if l]; neg = [v for v,l in zip(vals,lab) if not l]
    if not pos or not neg: return None
    allv = sorted(range(len(vals)), key=lambda i: vals[i])
    rk = [0.0]*len(vals); i=0
    while i < len(allv):
        j=i
        while j+1<len(allv) and vals[allv[j+1]]==vals[allv[i]]: j+=1
        avg=(i+j)/2.0+1
        for t in range(i,j+1): rk[allv[t]]=avg
        i=j+1
    sp = sum(rk[i] for i in range(len(vals)) if lab[i])
    return (sp - len(pos)*(len(pos)+1)/2) / (len(pos)*len(neg))
lab = [x[2] for x in rows]
a_r = auc([x[0] for x in rows], lab); a_d = auc([x[1] for x in rows], lab)
print("  AUC on reach  %.4f      AUC on delta  %.4f      sum %.4f" % (a_r, a_d, a_r+a_d))

# 3. do the two band forms select the SAME orders?
sel_r = {i for i in range(n) if -0.25 <= rows[i][0] <= 0.75}
sel_d = {i for i in range(n) if  0.25 <= rows[i][1] <= 0.65}
print()
print("  BAND EQUIVALENCE   reach [-0.25,+0.75] selects %d" % len(sel_r))
print("                     delta [ 0.25, 0.65] selects %d" % len(sel_d))
print("                     in both %d   reach-only %d   delta-only %d   Jaccard %.4f"
      % (len(sel_r&sel_d), len(sel_r-sel_d), len(sel_d-sel_r),
         len(sel_r&sel_d)/len(sel_r|sel_d)))
print()
print("  and the user's AMENDED band, delta [0.25,0.40] (standing, no fallback):")
sel_a = {i for i in range(n) if 0.25 <= rows[i][1] <= 0.40}
print("                     selects %d  (%.1f%% of the old delta band)"
      % (len(sel_a), 100*len(sel_a)/max(len(sel_d),1)))
