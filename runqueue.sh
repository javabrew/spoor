#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
cd ${SPOOR_HOME}
S=${SPOOR_SCRATCH}
# wait for the control draw
until grep -q "wrote ctrl_cases" $S/ctrl2.log 2>/dev/null; do sleep 30; done
echo "=== controls done ===" 
tail -4 $S/ctrl2.log
# collect per-contract detail for the controls, reusing the cand collector
sed -e 's|OUT = H / "cand25.csv"|OUT = H / "ctrl_detail.csv"|' \
    -e 's|for r in csv.DictReader(open(H / "surprise.csv")):|for r in csv.DictReader(open(H / "ctrl_cases.csv")):|' \
    -e 's|if not (2e4 <= pp < 5e5 and float(r\["iv"\]) < 0.60):|if False:|' \
    cand25.py > ctrl_detail.py
python3.12 ctrl_detail.py 2>&1 | tail -3
echo "=== prior quarters ==="
python3.12 priorq.py 3 2>&1 | tail -3
echo "=== QUEUE DONE ==="
