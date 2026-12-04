#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
while true; do
  OUT=$(python3.12 - <<'PY'
import csv, sys
sys.path.insert(0,"${SPOOR_HOME}")
from thin_def import is_thin, premium_ok   # ONE definition, shared everywhere
H="${SPOOR_HOME}/"
def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
att=set()
for r in csv.DictReader(open(H+"IB_nbbo_perorder_oct26.csv")):
    att.add((r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"]))
wl=[r for r in csv.DictReader(open(H+"IB_nbbo_worklist_oct26.csv"))
    if is_thin(r["sym"],r["anchor"]) and premium_ok(r["premium"])]
d=sum(1 for r in wl if (r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"]) in att)
print("%d %d" % (d,len(wl)))
PY
)
  D=${OUT%% *}; N=${OUT##* }; PCT=$(( 100 * D / N ))
  echo "$(date '+%H:%M')  thin: $D / $N = ${PCT}%"
  [ "$PCT" -ge 98 ] && break
  sleep 180
done
echo "=== THIN COMPLETE $(date) ==="
python3.12 - <<'PY'
import csv, json, sys
sys.path.insert(0,"${SPOOR_HOME}")
from thin_def import is_thin, is_tradeable, premium_ok
from collections import Counter
H="${SPOOR_HOME}/"
def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
Q={}
for r in csv.DictReader(open(H+"IB_nbbo_perorder_oct26.csv")):
    Q[(r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"])]=r
seg={}
for r in csv.DictReader(open(H+"playground_cases.csv")): seg[(r["sym"],r["anchor"])]=r["segment"]
for f in ("HOLDOUT_sealed.json","TEST328_sealed.json","TEST52_sealed.json"):
    for x in json.load(open(H+f)):
        if x.get("gap") is None: continue
        g=float(x["gap"])
        seg.setdefault((x["sym"],x["anchor"]),"UP10" if g>=10 else "UP_SOME" if g>=3 else "FLAT" if g>-3 else "DN_SOME" if g>-10 else "DOWN10")
wl=[r for r in csv.DictReader(open(H+"IB_nbbo_worklist_oct26.csv"))
    if is_thin(r["sym"],r["anchor"]) and is_tradeable(r["sym"]) and premium_ok(r["premium"])]
src=Counter(); agg=Counter()
for r in wl:
    q=Q.get((r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"]))
    src[q.get("quote_src","") if q else "NOT ATTEMPTED"]+=1
    if q and q.get("quote_src")=="REAL": agg[q.get("aggr","")]+=1
cs={(r["sym"],r["anchor"]) for r in wl}
print("  thin AND tradeable (vol20>=250): %d orders, %d cases" % (len(wl),len(cs)))
print("  quote_src: %s" % dict(src.most_common()))
print("  aggressor: %s" % dict(agg.most_common()))
print("  segments:  %s" % dict(Counter(seg.get(k,"?") for k in cs).most_common()))
PY
