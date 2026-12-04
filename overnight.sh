#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Overnight chain, 2026-11-13. Each step waits for the previous one.
#   1  wait for the in-flight RUN2 pull (2,128 cases, 153 names)
#   2  score RUN2 once, on the snapshotted list - THE test
#   3  pull the ADDED cases from the expanded list (4,366 cases, 305 names)
#   4  score RUN3 on the ADDED cases ONLY - a disjoint replication (AMENDMENT 4)
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== CHAIN START $(date)"

echo "--- step 1: waiting for the RUN2 pull"
until ! pgrep -f "hist_pull_multi.py --four" >/dev/null; do sleep 60; done
echo "    RUN2 pull done $(date)"
wc -l < sched_daily_33sess_2023-2026.csv

echo "--- step 2: scoring RUN2 (153 names) $(date)"
python3.12 score_frozen.py --four --cases hist_cases_RUN2.json > SCORE_RUN2.log 2>&1
echo "    exit $?"; tail -40 SCORE_RUN2.log

echo "--- step 3: pulling the ADDED cases $(date)"
python3.12 hist_pull_multi.py --four --scales > four_pull_run3.log 2>&1
echo "    exit $?"; tail -4 four_pull_run3.log
wc -l < sched_daily_33sess_2023-2026.csv

echo "--- step 4: scoring RUN3 (added names only) $(date)"
python3.12 score_frozen.py --four --cases hist_cases_RUN3.json \
    --minus hist_cases_RUN2.json > SCORE_RUN3.log 2>&1
echo "    exit $?"; tail -40 SCORE_RUN3.log

echo "=== CHAIN DONE $(date)"
