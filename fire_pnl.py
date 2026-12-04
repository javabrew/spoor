"""What would the 17 fires have PAID, at the real-world base rate?

Not a payoff model - the realised close of the exact contract bought, at the
anchor session. Entry is the actual fill price the tape printed, so the entry
spread is already paid. Exit at the anchor CLOSE is optimistic: a real exit
crosses the spread again, so a haircut is applied and shown separately.

Rule being priced: buy the call the detector names, hold through the event,
sell at the close of the anchor session.
"""
import csv, statistics as st
from collections import defaultdict
FIRES=[("ENPH","2026-10-28","2026-10-22","32.5"),("FFIV","2026-10-28","2026-10-23","450.0"),
       ("ASST","2026-10-21","2026-10-19","30.0"),("GPN","2026-10-30","2026-10-29","90.0"),
       ("HAS","2026-10-20","2026-10-15","105.0"),("Z","2026-10-15","2026-10-07","27.5"),
       ("CRDO","2026-10-27","2026-10-22","165.0"),("LH","2026-10-28","2026-10-26","340.0"),
       ("NKE","2026-10-15","2026-10-13","36.0"),("CBRE","2026-10-15","2026-10-13","130.0"),
       ("RSG","2026-10-22","2026-10-19","230.0"),("HAL","2026-10-20","2026-10-19","37.0"),
       ("FDX","2026-10-29","2026-10-27","302.5"),("COHU","2026-10-29","2026-10-27","50.0"),
       ("RMBS","2026-10-27","2026-10-19","105.0"),("DHR","2026-10-22","2026-10-20","225.0"),
       ("NXT","2026-10-29","2026-10-27","85.0"),
       ("PSN","2026-10-28","2026-10-23","50.0"),
       ("MTCH","2026-10-21","2026-10-19","42.5")]
# the exact firing order: the one the detector named (largest with lean>0)
R=[r for r in csv.DictReader(open("playground_orders.csv")) if r["is_anchor"]=="0"]
def f(x,d=None):
    try: return float(x)
    except (TypeError,ValueError): return d
SEG={(r["sym"],r["anchor"]):r["segment"] for r in csv.DictReader(open("MIXED_tick_pre4_allbands.csv"))}
rows=[]
for sym,anch,date,k in FIRES:
    cand=[r for r in R if r["sym"]==sym and r["anchor"]==anch and r["date"]==date
          and r["strike"]==k and r["side"]=="C" and f(r["lean"]) is not None and f(r["lean"])>0]
    if not cand: continue
    r=max(cand,key=lambda x:f(x["lots"],0))
    m=f(r["multiple"])
    if m is None: continue
    rows.append((SEG[(sym,anch)],sym,f(r["price"]),f(r["anchor_close"]),m,f(r["lots"]),f(r["premium"])))
print("  %-9s %-6s %7s %8s %8s %7s" % ("band","sym","entry","exit","mult","$ risked"))
for seg,sym,e,x,m,l,p in sorted(rows,key=lambda t:-t[4]):
    print("  %-9s %-6s %7.2f %8.2f %7.2fx %8.0f" % (seg,sym,e,x,m,p))
BY=defaultdict(list)
for seg,sym,e,x,m,l,p in rows: BY[seg].append(m)
print()
print("  mean realised multiple, by band")
for b in ("UP10","UP_SOME","FLAT","DN_SOME","DOWN10"):
    if BY[b]: print("    %-9s %6.2fx   (n=%d)" % (b,st.mean(BY[b]),len(BY[b])))
BASE={"UP10":11.3,"UP_SOME":19.3,"FLAT":38.3,"DN_SOME":20.2,"DOWN10":11.0}
s=sum(BASE.values()); BASE={k:v*100/s for k,v in BASE.items()}
NTOT={"UP10":29,"UP_SOME":19,"FLAT":60,"DN_SOME":12,"DOWN10":6}
NFIRE={"UP10":5,"UP_SOME":4,"FLAT":7,"DN_SOME":1,"DOWN10":2}
print()
print("  REWEIGHTED TO THE REAL BASE RATE (equal dollars per fire)")
num=den=0.0
for b in BASE:
    if not BY[b]: continue
    w=BASE[b]*NFIRE[b]/NTOT[b]          # fires per 100 events in this band
    num+=w*st.mean(BY[b]); den+=w
    print("    %-9s %5.2f fires/100  x %5.2fx" % (b,w,st.mean(BY[b])))
print("    %-9s %5.2f fires/100" % ("total",den))
for hc,lab in ((0.0,"exit at the close (optimistic)"),(0.05,"5% exit haircut"),(0.10,"10% exit haircut")):
    e=(num/den)*(1-hc)
    print("    E[multiple] %5.2fx  -> %+6.1f%% per trade   [%s]" % (e,100*(e-1),lab))
print()
be=den/num if num else 0
print("  the drag: DOWN10 contributes %.2f fires/100 at %.2fx" % (BASE["DOWN10"]*NFIRE["DOWN10"]/NTOT["DOWN10"], st.mean(BY["DOWN10"]) if BY["DOWN10"] else 0))
