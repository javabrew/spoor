#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Collection status with the GAP COLUMN SUPPRESSED, so reading progress cannot
# leak the outcome of a case I have not yet called.
cd ${SPOOR_HOME}
SP=${SPOOR_SCRATCH}
echo "running: $(pgrep -f collect_ticks.py >/dev/null && echo yes || echo NO)"
grep -vi warning $SP/collect_ticks.log | grep -E "option ticks|strikes|stock:" | sed -E 's/gap [+-]?[0-9.]+%/gap [hidden]/' | tail -6
python3.12 -c "
import csv
from collections import defaultdict
n=defaultdict(int); p=defaultdict(float)
for r in csv.DictReader(open('ticks_set.csv')):
    n[r['sym']]+=1; p[r['sym']]+=float(r['prem'] or 0)
print()
print('  %-6s%10s%14s' % ('sym','ticks','premium\$'))
for s in n: print('  %-6s%10d%14s' % (s,n[s],format(int(p[s]),',')))
" 2>&1 | grep -vi warning
