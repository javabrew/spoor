#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Overnight chain v2, after the DNS outage voided v1's RUN2 score.
#   1  pull every unmarked case (1,222 RUN2 retries + 2,238 new)
#   2  GUARD: refuse to score if coverage is still poor
#   3  score RUN2 (contaminated - a 750-case partial was seen; see AMENDMENT 5)
#   4  score RUN3 on the ADDED cases only - THE CLEAN TEST, never seen
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== CHAIN2 START $(date)"

echo "--- step 1: pulling remaining cases"
for ATTEMPT in 1 2 3; do
  echo "    attempt $ATTEMPT $(date)"
  python3.12 hist_pull_multi.py --four --scales >> four_pull_run3.log 2>&1
  RC=$?
  echo "    exit $RC"
  LEFT=$(python3.12 -c "
import json,csv
H='${SPOOR_HOME}/'
c=json.load(open(H+'hist_cases_2023_2024_2025_2026.json'))
d={(r[0],r[1]) for r in csv.reader(open(H+'hist_done_four.csv')) if len(r)>=2}
print(sum(1 for x in c if (x['sym'],x['anchor']) not in d))")
  echo "    unmarked remaining: $LEFT"
  [ "$LEFT" -lt 200 ] && break
  echo "    retrying after a pause (likely another network interruption)"
  sleep 300
done

COV=$(tail -n +2 sched_daily_33sess_2023-2026.csv | cut -d, -f1,2 | sort -u | wc -l | tr -d ' ')
echo "--- step 2: coverage guard - $COV cases have data of 4366"
if [ "$COV" -lt 3000 ]; then
  echo "    *** ABORT: coverage $COV < 3000. NOT scoring. A score on a"
  echo "    *** network-truncated corpus is what voided the first run."
  echo "=== CHAIN2 STOPPED $(date)"; exit 1
fi

echo "--- step 3: scoring RUN2 $(date)"
python3.12 score_frozen.py --four --cases hist_cases_RUN2.json > SCORE_RUN2.log 2>&1
echo "    exit $?"; sed -n '1,32p' SCORE_RUN2.log

echo "--- step 4: scoring RUN3, ADDED CASES ONLY - the clean test $(date)"
python3.12 score_frozen.py --four --cases hist_cases_RUN3.json \
    --minus hist_cases_RUN2.json > SCORE_RUN3.log 2>&1
echo "    exit $?"; sed -n '1,32p' SCORE_RUN3.log
echo "=== CHAIN2 DONE $(date)"
