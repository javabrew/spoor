# The sets — what each one is

Named `SEGMENT_resolution_span_threshold`, so the segment is in the filename and
cannot be forgotten. `_open` = seal-breached cases removed, so the file may be
used to SCORE.

Built by `dedupe_tapes.py` → `build_playground.py` → `pg_cases.py` →
`clean_set.py` → `rename_sets.py`.

## Current

| file | cases | what it is |
|---|---|---|
| `EARN_tick_pre4_allbands.csv` | 55 (open 53) | the move WAS the earnings release — 8-K item 2.02 accepted before the anchor opened |
| `UNSCHED_tick_pre4_allbands.csv` | 56 | the calendar covers the window and the move was NOT the release |
| `CALUNK_tick_pre4_allbands.csv` | 17 | the calendar cannot speak for this anchor (fetch predates it) |
| `MIXED_tick_pre4_allbands.csv` | 128 | all of them — **a build artefact, never a test set** |
| `playground_orders.csv` | 101,910 orders | every order, 56 columns, all sources joined |
| `playground_cases.csv` | 181 cases | case roll-up before the completeness filter |

`span pre4` = at least 4 pre-anchor sessions of tape. `allbands` = no gap
threshold; every band from UP10 to DOWN10 is present, so the band is a label,
not an inclusion rule.

## Why the renaming happened

The set was called `CLEAN_SET`. That name said the data was complete and said
nothing about what was in it. 76 of its 128 cases came from **PLAY148, the
superseded UNSCHEDULED pool**, and R4 — a rule derived on 15 cases of which 12
were earnings — was scored on it for a full day. Splitting the pool inverted the
result: 0.51x in the scheduled cell, 2.33x in the unscheduled one. The pooled
1.24x was the average of the two and meant nothing.

**Never score anything on `MIXED_*`.** Score a cell.

## Composition by draw

| draw | cases | earnings | not | unknown |
|---|---|---|---|---|
| PLAY148 | 76 | 6 | 54 | 16 |
| SCHED_PLAY80 | 37 | 37 | 0 | 0 |
| earn5m_draw | 10 | 10 | 0 | 0 |
| broad_gaps | 3 | 0 | 2 | 1 |
| SCHED_TEST156 | 2 | 2 | 0 | 0 |

`draw` is provenance plus seal bookkeeping. It is **not** a classification and
is never counted alongside bands.

## The scheduled flag

Two columns, because they are different questions. `scheduled` asks whether the
date was publicly known in advance; `event_type` asks what the event was.
Earnings is one scheduled event — an FDA date or an investor day is another, and
no source for those exists here.

Source is `data/earn_cal.json`, SEC 8-K item 2.02 **acceptance timestamps**, not
filing dates: an 8-K accepted after the close belongs to the next session's move.
`refresh_cal.py` stamps a `fetched` date per name and never shrinks an entry.

Absence is only evidence when the fetch postdates the anchor. `earn_cal.py`
skips names already cached, so 58 of 128 cases had history ending in July or
August 2026 — and "no 8-K within 6 days" was read as "not earnings", putting
NKE, DAL, RTX and KMB down as unscheduled moves.

## Superseded

`CLEAN_SET.csv`, `CLEAN_SET_open.json`, `CELL_sched.json`, `CELL_unsched.json`
are in the session scratchpad. `MIXED_tick_pre4_allbands.csv` reproduces
`CLEAN_SET.csv` row for row.

## panel_sched.csv — a warning

2,267 cases, 4.5M rows, `sessions_before` to 43 and `dte` to 81. The biggest
panel and the only one that covers the long lookback.

**Never score it with EARN_QUIET included.** The draw is EARN_GAP_UP 650 /
EARN_GAP_DOWN 486 / EARN_QUIET 1069, and the gapped arms carry 1.85x the
pre-anchor call volume of the QUIET arm. Any activity-correlated metric
therefore predicts the label by construction: activity alone scores AUC 0.5275
(p=0.0137) against the gap label, which is pure selection.

Score **UP vs DOWN inside the gapped arms** (1,125 cases, 642 UP / 483 DOWN),
where both sides were drawn for moving and activity is matched by design. A
planted null in that harness returns AUC 0.524, so treat anything under ~0.53
as noise.

# Collection files — renamed 2026-11-14

The case sets above were already named by content. The COLLECTION files were not:
`quotes_large.csv` said "large" and nothing about vendor, resolution or scope, and
`tns_live.csv` was not live — it is an accumulating historical file.

Scheme: **`VENDOR_stream_resolution_scope`**. Vendor first because ONE
capability differs irrecoverably: **IB has no aggressor field at all**, so every
side in an IB-sourced file is INFERRED from where the trade printed in the
spread — and that inference fails structurally on auction fills, which fill
inside the spread by design and are 23% of the tape. dxFeed states the side
outright. Two files sourced from the two vendors therefore do not select the
same population, which is why the vendor belongs in the filename
([[earnings-anchor-must-be-confirmed]], AMENDMENT 3 of FROZEN_dormant_long.md).

IB's other gap is NOT a problem and should not be listed as one: it drops the
uppercase `I` code, but it labels every OTHER code separately, so a blank
unambiguously MEANS `I`, i.e. single-leg. Measured 2026-11-14: IB blank 46.2%
against dxFeed `I` 47.2% ([[opra-condition-codes-give-leg-type]]). Leg type
survives the round trip; the side does not.

| old | new | what it is |
|---|---|---|
| `quotes_large.csv` | `IB_nbbo_perorder_oct26.csv` | IB-reconstructed NBBO at the timestamp of each pre-anchor ORDER, October sealed set. One row per order, not per print. |
| `SEALED_quote_worklist.csv` | `IB_nbbo_worklist_oct26.csv` | the orders that file is being built from, 88,183 rows |
| `tns_live.csv` | `DX_optprint_pertrade_fwd.csv` | dxFeed option TimeAndSale, one row per PRINT, forward corpus. Carries stated aggressor_side and spread_leg. |
| `tns_equity_flow.csv` | `DX_eqflow_permin_fwd.csv` | dxFeed EQUITY TimeAndSale aggregated to signed buy/sell volume per (symbol, minute). Prints are never stored — see AMENDMENT 6 of FROZEN_conflict.md. |
| `tns_under_1m.csv` | `DX_eqbar_1min_fwd.csv` | 1-minute equity candles, forward names |
| `fire_under_1m.csv` | `DX_eqbar_1min_oct26fires.csv` | same, for the five October fires only, pulled 2026-11-14 before they aged out |
| `sealed_oi.csv` | `DX_optcandle_perday_oct26.csv` | dxFeed DAILY option candles — open interest, volume, close, VWAP, IV — for the October sealed-set contracts. The only stream with real history. |
| `deep_oi.json` | `DX_optcandle_perday_play.json` | the same, for the earlier playground contracts |

**OLD NAMES STILL RESOLVE.** Each old path is a symlink to the new file, so a
script or a `.bak` copy that was missed keeps working. 53 references were updated
across 33 scripts; the symlinks cover whatever was not found.

**DELIBERATELY NOT RENAMED.** `broad_daily.json` (56 references),
`playground_orders.csv` (33) and `data/earn_cal.json` (29) are infrastructure
whose names already say what they hold. The churn is not worth the risk.

Scope tokens: `oct26` = the October 2026 sealed corpus, `fwd` = the forward
collection from 2026-11-10 onward, `play` = the superseded playground.
