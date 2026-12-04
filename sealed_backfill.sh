#!/bin/zsh
SPOOR_HOME="${SPOOR_HOME:-$(cd "$(dirname "$0")" && pwd)}"
FERDINAND_HOME="${FERDINAND_HOME:-$(cd "$SPOOR_HOME/../.." && pwd)}"
SPOOR_SCRATCH="${SPOOR_SCRATCH:-$SPOOR_HOME/scratch}"
# Resilient quote backfill for the SEALED cases.
#
# HARD DEADLINE: 9,838 of 10,626 worklist orders sit on 2026-11-20 contracts.
# After that date IB cannot resolve the contract AT ALL (Error 200, no security
# definition), so the aggressor becomes unknowable and both the UP and DOWN
# tests on this corpus are impossible forever. 2,401 orders on the 2026-11-13
# expiry are already lost.
#
# dxFeed is NOT an alternative here: TimeAndSale history reaches ~4 days and
# these orders are 15-37 days back, while dxFeed bid/ask CANDLES bottom out at
# 1 minute and reproduce the IB tick lean only 61% of the time with a third of
# signs inverting - measured, not assumed.
#
# TWS auto-restarts daily, closes on its own, and was mid-update when this was
# written. The loop WAITS FOR THE PORT INDEFINITELY rather than failing, and a
# wait does NOT consume a round - rounds are only spent when fill_quotes_all
# actually exits. 200 rounds so a week of closures cannot exhaust it.
# fill_quotes_all.py is resumable: it skips orders already in IB_nbbo_perorder_oct26.csv,
# so every restart picks up exactly where it stopped.
#
# IT WILL NOT FINISH WHILE ANOTHER PROCESS HOLDS IB. Measured 2026-11-13:
# with collect_t2.py running, ZERO quotes resolved in 115 seconds, against
# 10.6s/order when the quote run has IB to itself. Check for competing
# collectors before trusting any ETA from this script.
cd ${SPOOR_HOME}
export PYTHONUNBUFFERED=1
echo "=== SEALED BACKFILL START $(date)"
for ROUND in $(seq 1 200); do
  until nc -z -G 2 127.0.0.1 7497 2>/dev/null; do
    echo "  $(date '+%H:%M:%S') waiting for TWS on 7497"; sleep 60
  done
  echo "--- round $ROUND: port open, starting backfill $(date)"
  BEFORE=$(wc -l < IB_nbbo_perorder_oct26.csv)
  # COLLECTION FLOOR = 0. The $500 floor is a TESTING threshold
  # (thin_def.MIN_PREMIUM), not a collection one. The user, 2026-11-13:
  # "You don't have too during collection" - and earlier, "Cross out when
  # detecting, not when collecting of course." Collect everything while the
  # contracts are alive; filter at analysis time, where it is reversible. fill_quotes_all.py FILTERS THE WORKLIST by its first
  # argument, so passing 5000 silently re-imposed the premium floor that was
  # deliberately removed from the worklist. 90% of the thin tier (2,255 of
  # 2,515 orders) is below $5,000 - median $50 - and the thin-band median call
  # order is $426, so a $5k floor discards the entire population the rule aims
  # at. Third instance today of a rule enforced in two places and changed in
  # one: the thin definition, the dOI window, and this.
  python3.12 fill_quotes_all.py 0 IB_nbbo_worklist_oct26.csv worklist >> sealed_quotes.log 2>&1
  AFTER=$(wc -l < IB_nbbo_perorder_oct26.csv)
  echo "--- round $ROUND ended $(date)  quotes $BEFORE -> $AFTER (+$((AFTER-BEFORE)))"
  LEFT=$(python3.12 - <<'PY'
import csv
H="${SPOOR_HOME}/"
def nd(s):
    s=(s or "").strip()
    return "%s-%s-%s"%(s[:4],s[4:6],s[6:8]) if len(s)==8 and s.isdigit() else s
have={(r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"])
      for r in csv.DictReader(open(H+"IB_nbbo_perorder_oct26.csv"))}
wl=[r for r in csv.DictReader(open(H+"IB_nbbo_worklist_oct26.csv"))
    if (r["sym"],nd(r["date"]),r["ts"],nd(r["expiry"]),r["strike"],r["side"]) not in have]
print(len(wl))
PY
)
  echo "--- worklist orders still unresolved: $LEFT"
  [ "$LEFT" -lt 50 ] && { echo "=== COMPLETE"; break; }
  sleep 30
done
echo "=== SEALED BACKFILL DONE $(date)"
