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

## Engineering lessons worth knowing

- **Silent failures are the worst failures.** The downloader once swallowed
  feed errors and reported success. It now retries each chunk, makes two
  further passes on a fresh session, and exits with an error above a 2% failure rate.
- **Vendor behaviour changes.** dxFeed tick history once reached about 4 days;
  it was later measured at the current session only. A reboot-missed day had
  to be rebuilt from IB, then folded in with a marker.
- **Open interest is a minefield.** It lags a session, can be provisional, and
  reports 0 when it means "unknown". One check (`|ΔOI| ≤ volume`) found 7.7% of
  rows impossible under a single convention.
- **Spot at the time.** Moneyness computed from the event-day close instead of
  the trade-time price broke four separate results.
- **Prints are not orders.** One order across four exchanges is one decision.
- **Duplicate-looking prints can be real.** A "deduplication" step was removed
  after it was shown to undercount daily volume.
- **Header drift.** Append-only CSVs gained columns over time. Writers now
  refuse to append when the existing header differs.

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
