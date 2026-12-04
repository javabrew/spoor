# QUARRY — THE RESEARCH INSTRUMENT
Rewritten 2026-11-12. The user: *"QUARRY is not stage 5. QUARRY is a research
tool. We are simply trying to learn what could be a spoor."*

The first version of this file was a trading programme — six stages, fire
logic, pass/retire thresholds, a stop rule, an entry protocol. That was wrong
in kind. It specified how to SCORE an answer we do not have. Kept at
`QUARRY_v1_tradingplan.md.bak` for the parts worth reusing later.

---

## WHAT QUARRY IS

**A machine for producing readable cases.**

One case = one (stock, event) with enough resolution that a human can look at
it and say what happened. Nothing more. It does not fire, score, rank or
decide. It makes the tape legible.

What we are doing with the output is in `HYPOTHESES.md`: read cases one at a
time, write down what each suggests, note where it agrees or disagrees with
what came before. H1–H20 so far, all from 36 UP10 cases plus LUNR.

**We do not yet know what a spoor is.** Everything frozen so far was an attempt
to guess the answer and test it. The guesses failed — `FROZEN_daily_accum` at
0.64x on 1,201 fresh cases, `FROZEN_accum` resting on 13 anchor dates,
`FROZEN_persistent_lift` derived from a session that turned out to be a
liquidation. The reason they failed is not bad statistics. It is that they were
specified before anyone had looked at enough tape to know what to specify.

---

## WHAT A READABLE CASE REQUIRES

The four fields, in the order they earned their place:

**1. ORDERS, not prints.** Prints aggregated into orders by instant and
contract. Without this, one 500-lot order reads as forty prints.

**2. OPRA CONDITION CODES.** Leg type per order. Currently 15.5% confirmed
single-leg, 35% confirmed multi-leg, **46% blank and therefore UNKNOWN**. Blank
means "no special condition applied", not "outright". Most of what we have read
has been UNKNOWN, so "outright" has been an assumption throughout.

**3. THE QUOTE AT THE TRADE.** Bid, ask and lean per order. dxFeed carries it
on every print; IB resolves 7.9% of large orders and 63% of those come back
INSIDE. This is why every case read so far shows `I` and almost never `L`, and
why H15 cannot yet be distinguished from a measurement artifact.

**4. DAILY OPEN INTEREST PER CONTRACT.** Whether the position EXISTS, and
whether it STAYS. `oi_track.py`, built today. This is the field that separates
a build from a liquidation and nothing else does.

> HRI 2026-10-27, now visible for the first time:
> `.HRI261120C140` — 246 lots bought 10-21, OI 16 → 260 → 277, still 277 on
> 11-06, nine sessions past a +22.7% gap. Never sold.
> `.HRI261218C140` — same strike, same day, 259 lots. OI 37 → 297, then 182
> lots trade ON the anchor and OI halves to 141.
> Same actor, two expiries, two completely different exits.

---

## THE UNIVERSE AND WHY

$1–100B market cap with `vol20 >= 2,000`, known cap required, 78-name block
list. Entry 6–10 sessions before the projected anchor.

Not a trading constraint — a LEGIBILITY constraint. A mega-cap chain has too
many actors for one to be visible: ORCL's case carried $45.5M across 10,044
orders and nothing in it can be attributed to anybody. A $2B chain has no tape
to read at all: WWW produced 95 prints and $40,357 in three sessions. The band
is where one participant can still be seen.

Cap is a proxy; **liquidity is the real criterion.** LUNR at $1.7B traded
$1.08M of options in two sessions — more than the median of the entire $5–100B
set over six — which is why the floor moved to $1B with a volume test rather
than staying at $5B.

---

## WHAT IS BUILT

```
roll_watch.py    universe, rebuilt each morning          WORKS
collect_tns.py   forward tick stream, codes + lean       WORKS, strikes drift
oi_track.py      daily OI per contract, pinned strikes   BUILT TODAY
case_read.py     the per-case rendering we read from     BUILT TODAY
fire_log.py      records a candidate and its context     premature, harmless
HYPOTHESES.md    H1-H20, the actual output               LIVE
```

**One defect left:** `collect_tns.py` re-derives its strike band from the
latest close every morning, so contracts fall out of coverage as a stock moves.
This is how LUNR's $11 call — the one worth reading — went unwatched on 11-11
and 11-12. `oi_track.py` already pins strikes per case; the tick collector must
do the same.

---

## HOW MANY CASES, AND BY WHEN

```
eligible names, $1-100B, vol20 >= 2,000        433
earnings events a year                       1,684
subscription ceiling                   ~266 at once
names in the window today                       17
```

The window is not the constraint — 17 of 266 slots are used. **1,973 calendar
names have no market-cap entry** and are dropped, so refreshing `mcap.json` is
the largest single lever on how many cases we get to read.

Historical tick is a closing window: IB holds ~34 days, so the 274 playground
cases (13 anchor dates, all October) plus the 192 now collecting (20 dates, 9
of them new) are the entire 2026 corpus we will ever have. After late November
it is forward collection only.

---

## WHAT WOULD END THIS

Not a precision threshold — there is nothing yet to be precise about.

It ends when either a hypothesis in the register survives being read across
enough independent cases that it is worth freezing and testing properly, or
when enough cases have been read with nothing recurring that the premise itself
looks wrong.

**Independent ANCHOR DATES are the unit**, not cases. A 3.34x built on 13 dates
inverted to 0.64x on 174. Whatever comes out of the register has to be read
across dates, not names.
