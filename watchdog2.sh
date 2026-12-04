#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Per-collector watchdog. Supersedes watchdog.sh, which summed p1+p2 row counts
# so a healthy collector masked a stalled one (cost 51 min on 2026-11-08), and
# which pkill'd BOTH collectors to restart one.
#   - tracks p1 and p2 independently
#   - restarts ONLY the stalled collector
#   - 300s poll, 2 strikes => ~10 min detection instead of ~30
#   - probes IB twice before any restart, so it never restarts into a dead feed
SP=${SPOOR_SCRATCH}
cd ${SPOOR_HOME}
LOG=$SP/watchdog2.log
say() { echo "$(date '+%F %T') $1" >> $LOG }

# LIVENESS = LOG GROWTH, not row growth. A case with a wide chain (DHI had 45
# strikes x 2 expiries = 90 contracts) spends 10+ minutes probing before it
# writes a single tick row. Measuring rows read that as a stall and killed f1
# mid-case three times (00:25, 01:09, 01:49), so the widest chains could never
# finish. The collector prints a line per expiry throughout, so log size is the
# signal that it is alive. Rows are added in so a quiet-but-writing collector
# still counts as progress.
rows() {
  L=$(/usr/bin/wc -c < $SP/p$1.log 2>/dev/null || echo 0)
  R=$(/usr/bin/wc -l < p$1_ticks.csv 2>/dev/null || echo 0)
  echo $((L + R))
}
left() {
  python3.12 -c "
import csv,json
t=0
for n in (1,2,3,4):
    try:
        d=set()
        for fn in ('p%d_ticks.csv'%n,'p%d_chain.csv'%n):
            try:
                for r in csv.DictReader(open(fn)): d.add((r['sym'],r['anchor']))
            except Exception: pass
        t+=sum(1 for c in json.load(open('targets_p%d.json'%n)) if (c['sym'],c['anchor']) not in d)
    except Exception: pass
print(t)" 2>/dev/null || echo 99
}
probe() {
  python3.12 -c "
from ib_insync import IB, Stock
import sys
ib=IB()
try:
    ib.connect('127.0.0.1',7497,clientId=$1,readonly=True,timeout=12)
    b=ib.reqHistoricalData(ib.qualifyContracts(Stock('SPY','SMART','USD'))[0],
        endDateTime='', durationStr='1 D', barSizeSetting='1 hour',
        whatToShow='TRADES', useRTH=True)
    ib.disconnect(); sys.exit(0 if b else 1)
except Exception: sys.exit(1)
" >/dev/null 2>&1
}

last1=$(rows 1); last2=$(rows 2); last3=$(rows 3); last4=$(rows 4); s1=0; s2=0; s3=0; s4=0; cid=400
say "watchdog2 up - p1=$last1 rows p2=$last2 rows, $(left) targets left"
while true; do
  sleep 300
  L=$(left)
  if [ "${L:-99}" -eq 0 ]; then say "all targets done - exiting"; exit 0; fi

  n1=$(rows 1); n2=$(rows 2); n3=$(rows 3); n4=$(rows 4)
  [ "$n1" = "$last1" ] && s1=$((s1+1)) || { s1=0; last1=$n1 }
  [ "$n2" = "$last2" ] && s2=$((s2+1)) || { s2=0; last2=$n2 }
  [ "$n3" = "$last3" ] && s3=$((s3+1)) || { s3=0; last3=$n3 }
  [ "$n4" = "$last4" ] && s4=$((s4+1)) || { s4=0; last4=$n4 }
  say "p1 $n1 (s$s1)  p2 $n2 (s$s2)  p3 $n3 (s$s3)  p4 $n4 (s$s4)   $L left"

  for F in 1 2 3 4; do
    eval "st=\$s$F"
    # 6 polls x 300s = 30 MINUTES of total silence before a restart.
  # 3 polls (15 min) still killed healthy collectors: the collector prints one
  # line PER EXPIRY, so probing 90 contracts inside one expiry is silent even
  # with log-growth liveness. f4/f2/f3 were each cut mid-case at 02:18-02:25
  # while cases were demonstrably still completing. The failure this guards
  # against - an Error 1100 corpse socket - persists indefinitely, so a long
  # threshold still catches it and stops destroying real work.
# 10 polls x 300s = 50 MINUTES. Raised from 6 after 15 restarts in one run,
  # each discarding an in-flight case. The watchdog kept firing on THIN cases
  # (CSWC has 3 strikes and writes almost nothing) which look identical to a
  # dead socket under a byte-count test. The failure it exists for - an Error
  # 1100 corpse - persists indefinitely, so 50 min still catches it while
  # legitimate slow cases no longer trip it.
  if [ "$st" -ge 10 ]; then
      # a collector with no remaining targets is finished, not stalled
      mine=$(python3.12 -c "
import csv,json
try:
    d=set()
    for fn in ('p${F}_ticks.csv','p${F}_chain.csv'):
        try:
            for r in csv.DictReader(open(fn)): d.add((r['sym'],r['anchor']))
        except Exception: pass
    print(sum(1 for c in json.load(open('targets_p${F}.json')) if (c['sym'],c['anchor']) not in d))
except Exception: print(99)" 2>/dev/null)
      if [ "${mine:-99}" -eq 0 ]; then
        say "f$F has no targets left - done, not stalled"
        eval "s$F=0"; continue
      fi
      say "f$F STALLED ($mine left) - probing IB"
      cid=$((cid+1))
      if probe $cid; then
        sleep 45; cid=$((cid+1))
        if probe $cid; then
          say "IB stable - restarting f$F ONLY"
          pkill -f collect_f$F.py; sleep 3
          nohup python3.12 collect_f$F.py >> $SP/p$F.log 2>&1 &
          eval "s$F=0"; eval "last$F=\$(rows $F)"
        else say "IB unstable on 2nd probe - not restarting f$F"; fi
      else say "IB down - not restarting f$F"; fi
    fi
  done
done
