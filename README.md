# Spoor

**Detecting informed options trading before corporate events.**

*Spoor* is a hunting term for the track an animal leaves. You never see the
animal. You read what it left on the ground. Here the "animal" is a trader who
knows something before the market does: an earnings surprise, an FDA decision,
a takeover. Their trade is invisible. Its tracks are volume, open interest and
the way individual orders hit the options tape.

The project asks one question:

> Can you see informed option buying early enough, and reliably enough, to
> follow it profitably?

It is two things at once:
- **a data system** that records the full options tick tape for a rolling list
  of stocks with an upcoming event, every trading day, unattended;
- **a research programme** that tests detection rules against that data under
  strict anti-overfitting rules (pre-registration, sealed hold-outs, matched
  controls, permutation tests).

About 590 Python scripts, 37 shell scripts and 50 method documents.
Every file is described in **[FILES.md](FILES.md)**.

Built by directing an AI coding agent. See
[what it got wrong and how I caught it](#built-with-an-ai-coding-agent-what-it-got-wrong-and-how-i-caught-it).

---

## The idea in two minutes

1. Before a big price move, some people know it is coming. Some of them trade
   options, because options give leverage and a capped loss.
2. Their buying should leave marks: unusual volume on a strike nobody trades,
   new open interest, orders that pay the ask, cheap out-of-the-money calls.
3. If those marks can be detected *before* the event, you can buy the same
   options and collect when the news lands. The target payoff is 5x or more.

The hard part is not finding marks. Marks are everywhere. The hard part is
the **denominator**: how often the same marks appear when nothing happens.

```
P(marks | event)     often high        "informed trading happens" - true
P(event | marks)     what pays          usually far too low to trade
```

A 10% daily move happens in about 0.5% of stock sessions. A detector that
fires on 5% of sessions has to be very precise before a long option position
makes money, because every miss costs the premium.

---

## System architecture

```
                         ┌─────────────────────────────────────────┐
  DATA SOURCES           │  SCHEDULED PIPELINE (launchd, Mon-Fri)  │
                         │                                          │
  SEC EDGAR  ───────────►│  05:45  run_tns.py   PRE-OPEN            │
  (8-K 2.02, PDUFA,      │         cal_sweep    refresh earnings cal│
   merger filings)       │         daily_patch  fill missing closes │
                         │         earn_forward confirmed dates     │
  tastytrade API ───────►│         pdufa_cal    FDA decision dates  │
  (confirmed earnings)   │         roll_watch   pick today's names  │
                         │                                          │
  dxFeed (DXLink) ──────►│  09:30  collect_tns  LIVE tick tape      │
  TimeAndSale + candles  │         (every option trade: size, NBBO, │
                         │          aggressor, spread-leg flag)     │
                         │                                          │
  Interactive Brokers ──►│  16:05  POST-CLOSE                       │
  historical ticks       │         tns_backfill / ib_tns_day  gaps  │
  (backfill only)        │         tns_under   1-min stock bars     │
                         │         tns_oi      daily open interest  │
  OCC ──────────────────►│         oi_refetch  settled OI overwrite │
  (official OI)          │         tns_clean   prints -> ORDERS     │
                         │         tns_cases   anchor + outcome     │
                         │                                          │
                         │  16:45  run_spoor.py  DAILY SCAN         │
                         │         collect_equity / collect_live    │
                         │         scan2        phase-1 screen      │
                         │         resolve      score old fires     │
                         │         attribute    where misses died   │
                         └───────────────┬─────────────────────────┘
                                         ▼
                ┌────────────────────────────────────────────────┐
                │  RESEARCH LAYER                                 │
                │  FROZEN_*.md  rule fixed BEFORE scoring         │
                │  detectors / scorers  run ONCE on sealed cases  │
                │  ~400 experiment scripts, each one question     │
                └────────────────────────────────────────────────┘
```

### Data sources

| Source | What it gives | Why it is used |
|---|---|---|
| **dxFeed TimeAndSale** (via tastytrade DXLink) | every option trade: true size, NBBO at the trade, aggressor side (BUY/SELL), spread-leg flag, OPRA condition codes | the only affordable feed that states who was aggressive. History reaches the current session only, so it must be recorded live |
| **dxFeed candles** | daily option and stock bars, open interest; daily bars on *expired* contracts go back years | historical panels, the strike grid, daily OI |
| **Interactive Brokers** `reqHistoricalTicks` | ~5 weeks of option ticks for unexpired contracts | backfilling a missed day. No aggressor, so prints have to be signed from quotes |
| **SEC EDGAR** | 8-K item 2.02 (earnings), merger proxies and tenders, PDUFA dates in press releases | event calendars and labels: *what happened, and when* |
| **tastytrade market metrics** | confirmed forward earnings dates, with before/after-market timing | projected dates were wrong 14 times out of 17 |
| **OCC** | official daily open interest | ground truth when vendor OI is ambiguous |

---

## The production pipeline in detail

### Morning: `run_tns.py` (05:45 PT)

The tick collector is a **live** stream. A session nobody subscribed to is
gone. So the morning steps exist to make sure the right names are subscribed
before the open.

- **`cal_sweep.py`**: refreshes the SEC-based earnings calendar, stalest names
  first, on a time budget. It was found stale for 2,665 of 2,788 names, which
  would have spent subscription slots on events that had already happened.
- **`daily_patch.py`**: backfills missing sessions in the daily price file. One
  missing day made every move look like a two-day move.
- **`earn_forward.py`**: confirmed next earnings dates from tastytrade. It
  replaced a "last report + 91 days" projection that was usually wrong.
- **`pdufa_cal.py`**: finds upcoming FDA decision (PDUFA) dates by searching
  EDGAR press releases and extracting the date from the sentence. This feeds
  the DOCKET segment, which is scored separately from earnings.
- **`roll_watch.py`**: builds today's watch list. A name enters when its event
  is 3 to 14 sessions away, so enough pre-event tape accumulates. It applies
  market-cap ($3-10B), price and option-volume filters, and keeps each name
  until 2 sessions after its event.
- **`collect_tns.py`**: subscribes to every contract in a strike band
  (0.8x-1.2x spot, 3 expiries) for each watched name and writes each trade to
  disk. Subscriptions are rate-limited (200 per batch, 1.5 s apart) or the feed
  disconnects.

### After the close

- **`tns_backfill.py` / `ib_tns_day.py` + `ib_fold.py`**: recover prints the
  live stream missed. dxFeed history covers only today; IB covers older days
  but has no aggressor. IB rows are tagged so they can always be told apart.
- **`tns_under.py`**: 1-minute stock bars. They are needed to compute moneyness
  from the stock price *at the trade*, and to tell whether an option print led
  or followed a stock move.
- **`tns_oi.py`, `oi_refetch.py`, `occ_daily.py`**: daily open interest.
  OI is published overnight and lags one session. The evening value is often
  provisional, so it is re-fetched once settled and checked against OCC.
  Zero OI is stored as missing, not zero.
- **`tns_clean.py`**: turns prints into **orders**. One order that sweeps four
  exchanges prints four times; counting prints inflates every size measure.
  It also attaches leg type (single vs multi-leg) from the OPRA codes and daily OI.
- **`tns_cases.py`**: attaches the event anchor and the outcome (the price gap
  and its segment) to every order, so the forward data can be scored.

### Daily scan: `run_spoor.py`

- **`collect_equity.py`, `collect_live.py`**: today's stock bars and a trailing
  20-session option panel for ~1,000 names. The downloader retries failed
  chunks and fails loudly if more than 2% of names fail.
- **`scan2.py`**: phase-1 screen. It flags, never filters. It has named paths:
  PRINT (one large fresh trade), BUILD (accumulation against the starting
  position) and REACH (how far out of the money the flow sits).
- **`resolve.py`**: looks forward from each past flag and records what
  happened: deal filing, material 8-K, unexplained gap, or nothing.
- **`attribute.py`, `daily_report.py`**: for every event, where the pipeline
  lost it (gate, phase 1, phase 2), and whether it was even tradeable.

---

## Research method

The research layer is built to resist self-deception. Most of the code exists
because an earlier, simpler test produced a confident wrong answer.

- **Pre-registration.** Every candidate rule gets a `FROZEN_*.md` file. It fixes
  the clauses, the sample, the statistic and the pass line *before* the data
  is scored. A rule is scored once.
- **Sealed hold-outs and blind calls.** Cases are split into a fitting pool and
  a sealed test pool. In `blind/` and `takeover_pool/`, cases were judged with
  the outcome hidden, and the calls were written down before the result was
  revealed.
- **The permuted ceiling, not 0.5.** With many features, shuffled labels alone
  reach AUC 0.56-0.65. A result has to beat that noise floor, not a coin flip.
- **Matched controls.** Busy names have more of everything. Controls are
  matched on price, dollar volume and implied volatility, or the "signal" is
  just activity.
- **Count independent dates.** Events cluster by sector and day. A test on 236
  cases that sit on 39 dates has about 39 observations, not 236.
- **Never pool segments.** Earnings (scheduled) and unscheduled events behave
  differently. Every rule is scored within its segment.
- **Validate inputs first.** Coverage that differs between outcome groups
  (data present for winners, missing for controls) voids a result. Several
  scripts exist only to audit this.

---

## What the research found

These are the main results, stated as tests and results.

**Things that do not work, or are already priced:**
- **Option flow is mostly reactive.** Prints follow stock moves 3-12x more
  often than they precede them.
- **Most markers are one axis: activity.** Six separate "informed" markers all
  turned out to proxy for how busy the name was. Matched on activity, the
  trace effect fell from +29 points to -2.
- **The pre-event ramp is real but priced.** Option premium can reach 6.5x its
  own baseline before an event, but implied volatility rises with it. Names
  that fired beat their own implied move only 44% of the time.
- **The standard "unusual options activity" metric (volume / OI) runs
  backwards.** A high ratio mostly marks thin contracts, and lift falls as the
  ratio rises.
- **A published academic signal failed forward.** It scored 0.422 in-sample
  and 0.506 on 336 fresh cases (0.5 = chance).
- **Direction is much harder than magnitude.** Option activity predicts *that*
  something will happen far better than *which way*.

**Candidates still open:**
- A frozen dormant long-call rule (fresh buying in an out-of-the-money call
  strike nobody else trades). It is under forward test; the sample is still
  too small to judge.
- Per-order put fingerprints and dealer-hedge classification are being
  measured on the forward tick tape, which is still small.

**Why forward collection matters.** The binding constraint is sample size.
The aggressor-signed tape exists only from live recording, so each
trading day adds a few cases and a missed day is permanently lost. Most of
the engineering effort is spent on keeping that collection unbroken and clean.

---

## Built with an AI coding agent: what it got wrong and how I caught it

Most of this code was written by an AI coding agent (Claude Code) under my
direction. I set the questions, the designs and the tests. The agent wrote and
ran the code. My job was to judge what it produced.

The agent was fast and usually right. When it was wrong, it was wrong with
confidence. These are the failures that mattered, grouped by kind.

### 1. Code that reported success while failing

- **Swallowed errors.** The option-history downloader
  ([collect_live.py](collect_live.py)) caught stream errors and treated them
  as the normal end of data. A name whose download failed looked like a quiet
  name. *Fix:* each chunk is retried; failed names get two more passes on a
  fresh session; the run prints "N FAILED after retries" and exits non-zero
  if more than 2% of names still fail.
- **A cleaning step that deleted real data.** The agent added a step that
  removed "duplicate" prints: same contract, same second, same price. They were
  real trades, one order filled across several exchanges. *Caught by* checking
  the raw tape against the exchange's published daily volume: raw matched on
  100% of contract-days, so the cleaned tape undercounted. The step was
  removed ([tns_clean.py](tns_clean.py) explains why it does not deduplicate).
- **A rule biased toward the answer we wanted.** The buyer/seller classifier
  ([aggr_rule.py](aggr_rule.py)) tested the ask side first. In a 1-2 cent
  market, a trade *at the bid* was labelled a buy: 600 of 92,040 orders, 77%
  of them in one stock. "Buy" is the side the detector reads, so the bug
  inflated the signal. *Fix:* nearest side wins; dead centre is unclassified.
- **Header drift.** An append-only writer ([tns_oi.py](tns_oi.py)) added
  columns under an old header for over two weeks, so every reader silently
  misaligned the new rows. *Fix:* the file was rebuilt, and the writer now
  refuses to append under a different header.
- **Cleanup that deleted a live event.** The FDA-calendar builder
  ([pdufa_cal.py](pdufa_cal.py)) pruned every date already passed, including
  a decision the watch list still needed for its post-event window. *Fix:*
  keep 14 days of passed dates.

### 2. Claims about outside systems, stated as fact after one probe

- **How far back the tick feed reaches.** The agent first wrote that dxFeed
  tick history was "live only". It later found about 4 days of history and
  built a backfill on it ([tns_backfill.py](tns_backfill.py)). Weeks later a
  reboot-missed day recovered 1 trade: the depth had become the current
  session only. That day was rebuilt from Interactive Brokers
  ([ib_tns_day.py](ib_tns_day.py), [ib_fold.py](ib_fold.py)), with every
  row marked as backfilled.
- **Event dates.** The agent projected the next earnings date as "last report
  + 91 days". Checked against confirmed dates, it was wrong for 14 of 17
  names, by up to two weeks ([earn_forward.py](earn_forward.py) replaced it).

### 3. Results that passed the check but not the problem

This is the category that matters most. Each result looked significant under
the test the agent chose.

- **Data coverage tied to the outcome.** The quote backfill
  ([fill_quotes_all.py](fill_quotes_all.py)) processed winners first. When it
  stopped, winners had 11.5% quote coverage and losers 6.0%. Any feature that
  needs a quote would then "predict" the outcome. *Fix:* outcome-blind work
  order, and a coverage check by group before any test.
- **Activity in disguise.** A +29-point effect fell to -2 once controls were
  matched on trading activity ([FROZEN_block.md](FROZEN_block.md)). Six
  separate "informed trading" markers turned out to measure how busy a stock
  was.
- **Too few independent observations.** An effect of 3.34x on 13 event dates
  became 0.64x on 174 dates. Events cluster by day and sector, so the count
  that matters is dates, not cases.
- **The real noise floor.** In a feature search, shuffled labels reached 2.05
  standard errors a quarter of the time. A result has to beat the shuffled
  ceiling, not a coin flip.
- **Failing forward.** A published academic measure scored 0.422 in-sample
  and 0.506 on 336 fresh cases, where 0.5 is chance ([FROZEN_hu.md](FROZEN_hu.md)).

### What this taught me about directing an agent

- Ask "what would this look like if it were broken?" before "does it run?"
  A crash is cheap. A quiet success that is wrong is expensive.
- Make failure loud: non-zero exit codes, refusals on a schema mismatch,
  failure counts in every summary.
- Check a pipeline against an independent number (exchange daily volume, OCC
  open interest), never only against itself.
- Treat claims about outside systems as dated measurements, and re-probe
  before relying on them.
- Write the rule down before scoring it ([FROZEN_*.md](FILES.md)). Otherwise
  the tuning drifts toward the result.
- Long sessions lose context. The agent repeated a mistake it had been
  corrected on, computing moneyness from the wrong day's price, four times.
  Written rules and notes it re-reads fixed most of that.

### Data lessons

- **Open interest is a minefield.** It lags a session, can be provisional, and
  reports 0 when it means "unknown". One check (`|ΔOI| ≤ volume`) found 7.7% of
  rows impossible under a single convention.
- **Prints are not orders.** One order across four exchanges is one decision.

---

## Repository layout

```
*.py              pipeline, collectors, detectors and experiments (see FILES.md)
*.sh              supervisors / chains for long IB and dxFeed pulls
FROZEN_*.md       pre-registered rule specifications
PREREGISTERED*.md pre-registrations; SEALED_DO_NOT_SCORE.md hold-out rules
GLOSSARY.md       project vocabulary (case, anchor, segment, trace, ...)
RESEARCH_NOTEBOOK.md  the original working notebook
FILES.md          what every file does
ferdinand_journal.py  shared market-data helpers (session, quotes, closes)
blind/            blind-call tooling
takeover_pool/    the strategic-review takeover study
scratch/          intermediate files (git-ignored)
```

Data files (several GB of tick tape, panels and calendars) are not in the
repository. The collectors regenerate them going forward.

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# credentials: tastytrade / dxFeed OAuth (never committed)
cp secrets_local.example.py ../secrets_local.py     # then fill it in
export SECRETS_DIR=..                                # where secrets_local.py lives

# SEC EDGAR requires a contact User-Agent
export SEC_USER_AGENT="Your Name you@example.com"
```

- **Interactive Brokers** (backfill only): a local TWS or IB Gateway on port
  7497. Connections are read-only and request market data only.
- **Paths.** Every script resolves its paths from environment variables, with
  defaults relative to the repository:

  | Variable | Default | Holds |
  |---|---|---|
  | `SPOOR_HOME` | the repository | code, and the data files the collectors write |
  | `SPOOR_SCRATCH` | `./scratch` | intermediate files from one-off experiments |
  | `SECRETS_DIR` | two levels above the repo | `secrets_local.py` |
  | `FERDINAND_HOME` | two levels above the repo | the parent trading project (optional) |

- `ferdinand_journal.py` provides the three market-data helpers the scripts
  share (`get_session`, `fetch_quotes`, `daily_closes`). The name is kept from
  the parent project the code grew up in.

### Daily run

```bash
python3.12 run_tns.py      # before the open: calendars, watch list, live tape, post-close cleaning
python3.12 run_spoor.py    # after the close: daily panel, phase-1 scan, resolution
```

In production both run from macOS `launchd`, Monday to Friday.
