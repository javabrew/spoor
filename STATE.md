# Spoor — state of the project, 2026-10-25

## What it is
Detect informed option buying before a corporate event, buy a cheap call, collect
on the announcement. Target payoff 5x+.

---

## EVERY VARIABLE, DEFINED

### The option band — which contracts we look at and buy
| term | definition |
|---|---|
| **moneyness** | strike ÷ spot. 1.00 = at the money. 1.30 = strike 30% above the stock. For puts it runs the other way: 0.70 = strike 30% below. |
| **near-money band** | calls with moneyness 1.00–1.30, closing price ≤ $2.00, ≤ 45 days to expiry. The contracts the trade would actually buy. |
| **DTE** | days to expiry, measured on the day of the observation. |
| **spot** | the stock price that session. |

### The signal
| term | definition |
|---|---|
| **sessions_before** | trading days before the announcement. 0 = announcement day (contains the news, never used as signal). 1 = the last session before it. 20 = four weeks before. |
| **spike3** | mean band volume over sessions 1–3, divided by mean band volume over sessions 4–20. "Is the last three days loud compared to this name's own normal day." Threshold ≥ 3. |
| **vol/OI** | total band volume over sessions 1–3, divided by the peak band open interest in the window. Above ~1 means more contracts changed hands than existed — positions were *opened*, not recycled. Threshold ≥ 0.5. |
| **open interest (OI)** | contracts outstanding. A *stock*, not a flow — reported only on days a contract trades, so it must be carried forward across quiet days. |
| **footprint** | contracts that $200k buys at the nearest strike above spot, ÷ that strike's open interest. Measures conspicuousness, not capacity — market makers create contracts on demand. Reported, not scored. |
| **the gate** | ≥ 8 sessions with any band volume in the trailing 20, AND ≥ 100 contracts total. Below this there is nothing to buy. |

### Evaluation
| term | definition |
|---|---|
| **pre window** | the 20 sessions before a real announcement. |
| **control window** | the same 20 sessions, **364 calendar days earlier** — 52 weeks, so the same weekday and the same point in the earnings cycle. The original 120 days landed mid-quarter and created a bad artifact. |
| **sensitivity** | share of real pre-announcement windows the filter fires on. |
| **FPR** | false-positive rate — share of control windows it fires on anyway. |
| **LR** (likelihood ratio) | sensitivity ÷ FPR. How much seeing the signal multiplies your *odds*. LR 3 takes 1:250 odds to 1:83. |
| **AUC** | probability the signal ranks a real window above a random one. 0.50 = coin flip. |
| **hit rate** | share of all trades taken that turn out to be real events. **This is the number that decides profitability**, and it is not the same as sensitivity. |
| **SEEN / UNSEEN** | names used to generate a hypothesis vs names held out to test it (`seen.json`). |

### The trade
| term | definition |
|---|---|
| **entry** | nearest strike above spot, 30–45 DTE, under $2 (floor ~$0.30 — below that commission and spread dominate). |
| **hold** | 10 sessions. |
| **exit** | sell into the gap if the event lands; close if nothing. |
| **payoff multiple** | exit price ÷ entry price. |
| **miss cost** | what a position returns over 10 sessions when nothing happens: **+2.3% mean at the mid, −12.7% after spread**. |
| **breakeven** | hit rate needed for zero P&L. **1.14%** paying the spread at a 12x payoff. Negative at the mid, because the carry is positive. |

---

## THE PIPELINE
```
874 names        US optionable, $5–$150, from the EDGAR concentration list
   ↓
790 scored       have cheap near-money calls in the panel
   ↓
466 eligible     pass the gate
   ↓
 68 fire         spike3 ≥ 3 AND vol/OI ≥ 0.5     (~9/day median, range 2–23)
   ↓
 36 survive      mechanical flags: deal already public, earnings, expiry week
   ↓
2–4 traded       research discards ~90%
   ↓
hold 10 sessions, 1 contract in the pilot
```

---

## WHAT IS MEASURED

**Reach.** Of 123 verified M&A events: 80% have listed options, 31% pass the
gate, **19% fire**. Of the ones tradable at all, **61% fire**. The dominant loss
is not the filter — 57% of targets have no options or books too thin to trade.

**Not M&A-specific.** On 41 non-M&A events (contract wins, terminations, FDA):
**62% sensitivity**, against 61% for M&A. Small sample — 13 pre, 9 control.

**Payoff.** Midcap under $25, near-money call: **2.55x median per name, 5.58x
mean**, 7 of 16 names at 3x+, median contract cost $0.43. The nearest strike
above spot is best: 6.1x median, 82% paid 3x, 4% lost. Further out is worse.

**Deal premium drives everything.** Gap ≥15% → 88–100% of names pay 3x, none
lose. Gap <3% → 55% lose.

**Economics.** 9 fires/day = 2,250 trades/yr catching ~3.6 deals = **0.16% hit
rate** against a 1.14% bar. The hit rate is **flat across every threshold** —
tightening cuts trades and catches in equal proportion. At the mid every
configuration is profitable; paying the spread every one loses. **Execution is
the first lever, discarding the second, the signal a distant third.**

**Discarding.** Needs ~86% discard keeping all catches, 88.8% keeping 80%.
Every 10 points of catches given up costs only ~1.5 points of extra discard, so
**discard aggressively**. Mechanical rules supply ~2x; research must supply 3–4x.

**The one free exclusion.** "Deal already public" removes 35% of fires at **zero**
catch cost. Earnings removes 10% at a **20%** catch cost.

**The news prior.** Companies announcing a strategic review: **31% acquired
within 12 months** (n=249) = 2.44% per 20-session window vs a 0.40% base rate.
But it precedes only **9%** of deals, median lead 260 days — a strong flag on a
rare subset, not a universe. Scanning everything beats restricting to the pool.

---

## WHAT IS DISPROVED
Three pre-registered tests, three failures — all vivid in the names that
generated them:
- **OI accumulation** (the original thesis): 8/14 unseen, p=0.79
- **Expiry roll**: 4/11, pre rolls *less* than control — it is the calendar
- **OI exit rule**: +10% separation, a coin flip

Conventional wisdom, four of five claims dead:
- **share-price run-up before announcement**: AUC 0.514
- **board / officer changes**: 124 filings vs 124, exactly null
- **layoffs beforehand**: 1 of 111; Castlight's followed the news
- **asset disposals**: 15 vs 20, p=0.50
- *confirmed*: "exploring strategic alternatives", 31%

Also null: volume timing, session-1 spike, strike widening, footprint size,
persistence after a spike, consecutive-day accumulation, net direction from
OI-and-price, **and calls-without-puts** (74% calls before vs 69% in controls,
20/41 — cheap near-money flow is 70% calls *always*).

---

## WHAT IS BUILT
| file | what |
|---|---|
| `scan2.py` | the daily scan — flags, never filters, appends to `scan_log.csv` |
| `digest.py` | EDGAR daily index → 8-K items → morning research list |
| `RESEARCH.md` | seven research lenses, fixed order, verdict recorded per name |
| `SHORT_SIDE.md` | proposed short-side rules (inverted earnings, 5-session hold) |
| `events_final.json` | 123 verified announcement dates |
| `panel_full.csv` | 27,707 rows — M&A, calls, both windows |
| `panel_puts.csv` | 19,725 rows — same events, puts |
| `panel_nonma.csv` | 23,696 rows — 41 non-M&A events |
| `live_panel.csv` | 67,662 rows — 874-name universe, 30 sessions |
| `data/filings.json` | every SEC filing for 874+ names |

---

## WHAT IS OPEN
1. **Research enrichment** — the only lever that can close the gap. Unmeasured
   until the log accumulates.
2. **Execution** — can you fill near the mid in thin books? Decides sign of P&L.
3. **Intraday** — 5m/30m/1h candles exist for historical contracts (found
   2026-10-25). Single-print detection and time-of-day untested.
4. **Daily candles can silently omit sessions** — BRZE's reported 7% of its
   volume. 11 of 12 other contracts were complete. Extent unquantified.
5. **Hiring freezes** — job postings are public and countable; the only
   conventional-wisdom claim left standing untested.
6. **Short side** — needs the payoff measured on puts and the concentration
   watchlist built.
