#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# PLAY80 needs THREE data streams and the collectors only fetch one.
#   tape      IB TRADES           <- collect_f1..f4, running
#   OI + vol  dxFeed              <- oi_exact.py, REQUIRED by R4 f/g/h
#   bid/ask   IB BID_ASK per order<- fill_quotes_all.py, for bought-vs-written
# Without the OI pull, three of eight clauses are unevaluable and the detector
# silently cannot fire - the trap that made "0 of 20 UP10" meaningless earlier.
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
say() { echo "$(date '+%F %T') $1" >> $SP/play80chain.log }
have() {
  python3.12 -c "
import csv,json
P={(c['sym'],c['anchor']) for c in json.load(open('SCHED_PLAY80_sealed.json'))}
got=set()
for f in ('p1_ticks.csv','p2_ticks.csv','p3_ticks.csv','p4_ticks.csv',
          'p1_chain.csv','p2_chain.csv','p3_chain.csv','p4_chain.csv','nonqual.csv'):
    try:
        for r in csv.DictReader(open(f)): got.add((r['sym'],r['anchor']))
    except FileNotFoundError: pass
print(len(P&got))" 2>/dev/null || echo 0
}
say "waiting for the PLAY80 tape"
while true; do
  H=$(have)
  [ "${H:-0}" -ge 80 ] && { say "tape complete at $H"; break; }
  pgrep -f "collect_f[1234].py" >/dev/null 2>&1 || { say "collectors exited at $H of 80"; break; }
  sleep 180
done
# let any in-flight writes settle
sleep 120
say "pulling OI + daily volume from dxFeed"
python3.12 oi_exact.py p1_ticks.csv p2_ticks.csv p3_ticks.csv p4_ticks.csv >> $SP/oiex_play80.log 2>&1
say "OI done"
python3.12 repair_spot_all.py >> $SP/repair_play80.log 2>&1
say "spot repair done"
# STAGE 1: $5k floor, ~384 orders, ~1.2h - enough to tune on
say "bid/ask stage 1: orders >= \$5k"
python3.12 fill_quotes_all.py 5000 >> $SP/quotes_play80.log 2>&1
say "stage 1 done"
{
  echo "PLAY80 — SCHEDULED playground, 80 earnings cases"
  echo "target: UP = any move >= +3% (UP10 + UP_SOME), 21 of 80 = 26%"
  echo "generated $(date '+%F %T')"
  echo
  python3.12 detect.py SCHED_PLAY80_sealed.json 2>&1
} > $SP/PLAY80_RESULT.txt
say "SCORED -> PLAY80_RESULT.txt"
# STAGE 2: every order, no floor. ~4,800 orders, ~14.7h. Resumable, so this
# only fetches what stage 1 skipped. Re-scores into a FINAL file when done.
say "bid/ask stage 2: EVERY order, no floor"
python3.12 fill_quotes_all.py 0 >> $SP/quotes_play80.log 2>&1
say "stage 2 done - every order has a quote attempt"
{
  echo "PLAY80 FINAL - complete tape, OI, and bid/ask on EVERY order"
  echo "generated $(date '+%F %T')"
  echo
  python3.12 detect.py SCHED_PLAY80_sealed.json 2>&1
} > $SP/PLAY80_RESULT_FINAL.txt
say "RE-SCORED -> PLAY80_RESULT_FINAL.txt"
