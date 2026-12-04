# The playground — one canonical table, one clean set

Built 2026-11-09. `dedupe_tapes.py` → `build_playground.py` → `pg_cases.py` → `clean_set.py`.

## Files

| file | unit | rows |
|---|---|---|
| `playground_orders.csv` | one ORDER | 101,910 |
| `playground_cases.csv` | one CASE, all of them | 181 |
| `CLEAN_SET.csv` | one CASE, clean only | **128** |

ORDER = all prints sharing (sym, anchor, date, ts, expiry, strike, side).

## The clean set: 128 cases

Clean means the data is complete enough to measure: tape not TRUNCATED or
NO_TICKS, ≥ 4 pre-anchor sessions, a gap computable from the close series, and
over half the orders priceable. 53 cases dropped — 38 under 4 sessions, 15 under
half priceable.

**UP10 31 · UP_SOME 19 · FLAT 60 · DN_SOME 12 · DOWN10 6**

## Classification vs provenance — these are not the same thing

The classification axes are the **band** (from the gap) and **scheduled vs
unscheduled**. That is all.

`PLAY80`, `TEST156` and the rest are **draws** — which file a case was sampled
into. A draw is provenance plus seal bookkeeping. It is not a kind of case, and
it is never counted alongside bands. The columns are `draw` and `sealed`, and
they do not appear in any case listing.

`scheduled` is marked only where a source says so, and is **unknown for 107 of
181 cases**. No calendar covers these names: `earn_sample.csv` is a 50-row SEC
8-K sample and matches 2 of them. It is left unknown rather than guessed,
because "never mix scheduled and unscheduled" is only enforceable if the flag
is honest. Getting it for all 128 needs the SEC calendar fetched for these names.

## The gap label was wrong and is now computed, not looked up

`broad_gaps_10pct.json` holds **two-day** moves for every 2026-10-30 anchor. It
was built while the 2026-10-29 session was missing from `broad_daily.json`, so
its "gap" spans 10-28 → 10-30. Verified on the 169 conflicting cases:
`broad_gaps.json` reproduces 169/169 against the 10-29 close,
`broad_gaps_10pct` reproduces 167/169 against the 10-28 close. Loading the two
files in sequence let the wrong one win — GPN read 16.0 where the true one-session
gap is 13.2; MRVL −10.0 vs −21.9; FORM −10.1 vs −20.8.

The gap is now computed from `broad_daily.json` as one session, so there is no
file precedence left to get wrong. Every other anchor date agreed across both
files (1,503 cases), so the fault is confined to 2026-10-30.

## Rules baked into the build

- **Clean tapes, re-deduped every rebuild.** The previous `*_clean.csv` were a
  stale snapshot: SNDK held 377 prints where raw had 3,030, because collectors
  kept appending after dedupe ran. Current: 156,712 → 144,365 prints.
- `EXCLUDE.json` hard exclusions dropped; THIN_SPAN and SEAL_BREACHED carried
  in `soft_flags`.
- **Anchor rows kept but flagged** `is_anchor`, never silently included.
- **dOI = OI(d+1) − OI(d)**; `open_interest <= 0` is missing, not zero.
- Spot and moneyness **as at the trade**.
- `conversion_ok` — 900 rows had dOI in the thousands against a contract-day
  volume of 1 lot (RTX 172.5P: dOI 4,503 on 1 lot). Source mismatch, not a
  build. Conversion NULL below a 10-lot floor.
- `lean_suspect` — 7 prints sit outside their own quoted spread (stale quote).

## What is actually blocking: the quote queue, not the data

`quote_status` is three-way, because "not reached yet" is not "cannot be quoted":

Across the 128 clean cases:

| status | UP10 | UP_SOME | FLAT | DN_SOME | DOWN10 | total |
|---|---|---|---|---|---|---|
| RESOLVED | 3 | 1 | 13 | 2 | 2 | **21** |
| UNQUOTABLE | 0 | 0 | 0 | 0 | 0 | 0 |
| NOT_ATTEMPTED | 28 | 18 | 47 | 10 | 4 | **107** |

The fill queue was drawn from one draw file, so **28 of 31 clean UP10 cases have
never had a quote requested**. No clean case is unquotable — the only one that
was, CVNA, fell out of the clean set on span. Clause i is a gate, so an unquoted
case abstains entirely: the detector currently cannot read 9 of every 10 UP10
cases for a queue reason, not a data reason. The three it can read are HRI,
BLDR and JLL.

## A correction recorded against myself

An earlier version of this file reported "UP10: 4" and counted cases by draw
("PLAY80 28, other 1, TEST156 zero"). Both were wrong. The 4 was the count
surviving a quote filter that removed 31 UP10 cases the queue had never
attempted, and I then reasoned from it that four UP10 was not a test of
anything. Counting by draw is a category error. The real counts are above.

## 2026-11-17 — STALE COUNTS ABOVE; B1+T2 EXTENSION

The counts above are from 2026-11-09. playground_orders.csv now holds 274 cases
/ 193,029 orders; playground_cases.csv (11-10) predates the 11-13 orders rebuild
- current roll-up is playground_cases_20261117.csv.

EXTENSION, same schema, same rules: playground_orders_b1t2.csv +
playground_cases_b1t2.csv (B1 = UP10-only draw, T2 = mixed), built by
prep_b1t2.py -> build_playground_b1t2.py -> pg_cases_b1t2.py.
WORKING SET: CLEAN_SCHED_cases.csv (clean_sched_set.py) - 113 clean, strictly
scheduled, unsealed cases across both files. See study/themes/spoor.md.
