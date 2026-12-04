#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# 2026-11-17. Rebuild the playground once the overnight IB sweep AND the re-sign
# have finished (both write playground-side files). Picks up: the anchor-close
# fallback (build_playground.py), the re-signed aggr labels, the refreshed SEC
# calendar, and every quote the sweep added. Backups first.
P=/opt/homebrew/opt/python@3.12/bin/python3.12
cd ${SPOOR_HOME}
while pgrep -f resign_after_sweep.sh >/dev/null || pgrep -f sweep_1000_overnight.sh >/dev/null || pgrep -f fill_quotes_all >/dev/null; do sleep 60; done
echo "=== rebuild start $(date)"
cp playground_orders.csv playground_orders.csv.bak-20261117-prerebuild
cp playground_cases.csv playground_cases.csv.bak-20261117-prerebuild
$P build_playground.py && $P pg_cases.py | grep -E "anchor_close|aggr|playground_cases" && $P clean_sched_set.py && $P sanity_detect.py
echo "=== rebuild done $(date)"
