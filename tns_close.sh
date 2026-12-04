#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# At the close: SIGINT the hand-started collector (SIGINT, not SIGTERM, so its
# finally: block flushes), then prove the PATCHED code starts and heartbeats.
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== TNS CLOSE $(date)"
# wait until 13:05 PT / 16:05 ET
while [ $(date +%H%M) -lt 1305 ]; do sleep 60; done
BEFORE=$(wc -l < DX_optprint_pertrade_fwd.csv)
pkill -INT -f "collect_tns.py WATCH_forward.txt" && echo "  SIGINT sent"
sleep 20
AFTER=$(wc -l < DX_optprint_pertrade_fwd.csv)
echo "  session capture: $BEFORE -> $AFTER  (+$((AFTER-BEFORE)) rows)"
echo "--- verifying the PATCHED collector starts and heartbeats (150s, market shut)"
python3.12 collect_tns.py WATCH_forward.txt > tns_patch_verify.log 2>&1 &
P=$!; sleep 150; kill -INT $P 2>/dev/null; sleep 5
tail -8 tns_patch_verify.log
echo "=== TNS CLOSE DONE $(date)"
