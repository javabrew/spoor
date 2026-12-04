"""SPOOR phase 1. THREE PATHS, one floor they all share. Flags, never filters.

THE PATHS HAVE NAMES (2026-10-29), because "PATH B" and "PATH D" told nobody
what they did:
    SURGE   a burst of near-money volume against standing open interest. RETIRED.
    PRINT   one large trade, one day, into a line where nobody was.
            Traders already call a big trade a 'print', and spoor is a
            tracking word: this is ONE footprint, deep and fresh.
    BUILD   volume accumulated across the window against the starting position.
    REACH   how far out of the money the flow sits - a SHARE, not a size.
    the floor   otm_share >= OTM_FLOOR, applied to all three.
Each name says its own shape: a burst, one decision, many decisions, and where
the money is pointing. The COLUMN names are unchanged - voi, blatant, acc,
otm_share are data and renaming them would break every log ever written.

PHASE 1 (this file) searches for informative trading. PHASE 2 filters out
individually. PHASE 3 chooses the vehicle - calls or shares. Nothing here is a
trade recommendation; it is the morning list phase 2 works through.

Rewritten 2026-10-27 after a day of fixes left the comments describing a system
that no longer existed. Reset to the 220-name operating point on 2026-10-28;
see OTM_FLOOR for the measurement that forced it.

SURGE (was PATH A) - voi. RETIRED 2026-10-28. A ratio of signal-session band volume over
    the band's peak open interest, with preconditions the METRIC needed rather
    than the thesis: MIN_SESS active sessions, MIN_OI of band open interest.
    It was the weakest of the four paths - 41% recall at 31% of controls, LR
    1.30 - and OR-ing it in dropped the union from ~2.0 to 1.37. `voi` is still
    COMPUTED AND LOGGED on every name so the choice stays reversible against
    the forward record. It no longer makes anything fire.

PRINT (was PATH B) - blatant. THE THESIS: someone opened a position where nobody was.
    >= BLATANT_MIN dollars in ONE contract-day, moneyness >= SIG_MNY, inside
    the last SIG_N sessions, and volume >= BLATANT_VOI x the PRIOR session's
    open interest - or ANY volume if that open interest was zero, which is the
    purest case and was being discarded by a divide-by-zero guard until
    2026-10-27. No baseline, no gate. A single print is the whole signal.

    This path BYPASSES the gate. It must: gating it was the bug that would have
    lost KNSA on 2026-10-15 ($257,750 at 41x prior OI, rejected as thin(6)).

WHY THE BAND HAS NO PRICE CAP. It had `px <= $2.00`, then 3% of spot. Both were
a PHASE-3 constraint - what we would be willing to BUY - sitting inside PHASE 1,
where it decided what we could SEE. Measured over 6,255 name-days it cut median
band volume 9x and halved the share of names clearing MIN_SESS; it was the only
gate parameter that bound. Removed 2026-10-27. Recall on 8%+ gaps: 8% -> 19%.
TRADEABILITY is now MEASURED (tradeable_usd) and never used to exclude.

EXCLUSIONS ARE FLAGS. Every name that fires stays in the log with a column per
exclusion, so each rule's catch-cost stays measurable.

Usage:  python3.12 study/spoor/scan2.py [--csv-only]
"""
import csv
import json
import pathlib
import re
import statistics
import sys
from collections import defaultdict
from datetime import date, timedelta

H = pathlib.Path(__file__).parent
D = H / "data"
SPIKE_MIN, VOI_MIN = 3.0, 0.5
# VOI_MIN IS NOT CALIBRATED FOR THE CURRENT BAND. 0.5 was derived when the band
# carried a $2.00 price cap. Removing the cap changed BOTH sides of the ratio:
# median band OI 503 -> 730, median voi 0.10 -> 0.22, and the share of names
# clearing 0.5 went 22% -> 33%. Re-measured 2026-10-27 over 6,255 name-days:
#     voi >= 0.5   LR 1.48      voi >= 1.0   LR 1.87
#     difference +0.39, 95% CI by name [-0.04, +0.82]  NOT distinguishable
# So there is no evidence to justify tightening, and 0.5 is kept by default -
# NOT because it was re-derived. If the forward record ever separates them,
# this is the first number to move.
# 2026-10-26: spike3 REMOVED FROM THE GATE, still computed and logged.
# Measured on 337 event / 490 control windows, liquidity-controlled:
#   spike3 >= 3.0 alone          catch 89%  FPR 82%  LR 1.08
#   voi    >= 0.5 alone          catch  4%  FPR  1%  LR 2.91
#   both gates together          catch  4%  FPR  1%  LR 2.91
# spike3 at this threshold fires on 82% of CONTROLS: it is not discriminating,
# so the names it removes are not chosen on evidence. On 2026-10-23 live it was
# cutting 25 of 93 candidates. Dropped from the gate; still computed and logged
# so a different window (spike6?) can be compared. USE_SPIKE_GATE=True restores.
USE_SPIKE_GATE = False
SIG_N, BASE_N = 3, 17
MIN_SESS_FRAC = 0.40   # of the sessions ACTUALLY IN THE WINDOW, not a count
MIN_SESS, MIN_VOL = 8, 1000
# BUG FIX 2026-10-27. MIN_SESS was a flat count, so it meant 8 of 20 sessions
# (40%) in a live scan but 8 of 11 (73%) in any replay at 10 sessions of lead -
# the gate silently DOUBLED in strictness exactly where lead time is needed,
# and "no baseline" became the top miss reason at lead 10. It is now a fraction
# of the window actually present; 0.40 reproduces 8-of-20 on a live run.
# PRECONDITIONS FOR SURGE ONLY. MIN_VOL is INERT as of 2026-10-27: with the
# price cap gone, band volume clears 1,000 almost everywhere, and a sweep at
# 100 / 200 / 500 / 1000 gave identical recall (19-20%) and LR (1.59-1.66).
# Kept at 1000 as a nominal sanity floor; it is not doing work. MIN_SESS still
# excludes ~25% of names (was ~52% with the cap).
# 2026-10-26: floor raised 100 -> 1000, matching scan3. voi is a RATIO of two
# counts; at 100 contracts over 20 sessions (5/day) both are too small for it
# to mean anything. Swept on the labelled panel, liquidity-controlled, top 14%:
#     floor    POS  FAKE  catch   LR    95% CI
#       100    414   635    29%  2.09  [1.67, 2.48]
#      1000    337   490    36%  2.55  [1.95, 3.18]
#      2000    270   386    37%  2.60  [1.91, 3.25]
#      5000    216   297    35%  2.46  [1.70, 3.54]
# The CIs overlap, so 1000 beating 100 is NOT established - it is chosen
# because the curve plateaus there and a ratio needs a floor to be estimable.
SIG_MNY = 1.12        # the 60th-percentile moneyness edge, as measured
MIN_OI = 1000          # SURGE only: voi's denominator. Below this the ratio
                       # is noise. Path B ignores it by design.
OTM_FLOOR = 0.40
# APPLIED TO EVERY PATH, and the reason SURGE is gone (2026-10-28).
# Each path had been calibrated to fire on ~20% of controls SEPARATELY, then
# four were OR'd together. Scored as a unit on panel_mine (420 events with a
# 10%+ gap vs 648 controls, liquidity-controlled, bootstrapped by NAME) the
# union fired on 51% of controls and came out WORSE than any single path:
#
#                                   recall  ctrl   LR@1  LR@5  LR@10
#   B blatant alone                   38%   18%    2.15  ....  1.44
#   D otm_share alone                 35%   17%    2.12  1.87  1.86
#   A voi alone                       41%   31%    1.30  ....  ....
#   A or B or C or D (as built)       69%   51%    1.37  1.16  1.27
#   (B or C or D) and otm >= 0.40     47%   23%    2.04  1.87  1.79   <- now
#   (B or C) and otm >= 0.40          33%   15%    2.27  1.98  1.90
#
# SURGE was the weakest of the four and dragged the union down; it is retired.
# The 98-name variant buys a little more LR with intervals that overlap this
# one entirely, so the difference is not established; this point keeps 37%
# recall at lead 10 against that variant's 20%.
#
# CAVEAT: otm_share was DISCOVERED on this panel (0.56 caught / 0.41 babies /
# 0.07 discarded controls). It has never been tested out of sample. The forward
# record is the test. voi is still computed and logged for exactly that reason.
RESCUE_OTM, RESCUE_VOL = 0.50, 200
# REACH, "reincarnation of babies". Compare three groups at lead 10: events the
# screen CAUGHT, events it MISSED that still paid >3x (the babies), and the
# controls the gate ALSO threw out. The babies look like the fires, not like the
# controls - share of window volume at moneyness >= 1.12: caught 0.56, babies
# 0.41, discarded controls 0.07.  Rescue rule, measured:
#     base, no rescue             recall 34%  ctrl 33%  LR 1.03  [0.85, 1.24]
#     OTM >= 50%, vol >= 200             49%       38%     1.28  [1.11, 1.47]
#                                                          38 babies recovered
# LOOSER IS BETTER here, uniquely: 50% beats 60% and 70% on BOTH recall and LR,
# because this path works on a population the gate never examined, where
# controls sit at 7% OTM share. MAXDOL as a rescue is INERT (LR 1.04).
ACC_OI_FLOOR = 10      # separates acc_ratio from acc_new. LOGGING ONLY.
ACC_MIN = 498          # BUILD: accumulation bar = the 80th percentile of the
                       # CONTROL distribution, measured on a FULL 20-SESSION
                       # window - which is what a live scan has.
                       #   33% of events clear it, 20% of controls -> LR 1.67
                       # CALIBRATION TRAP, hit 2026-10-27: the first value, 95,
                       # came from the lead-10 study where the window is only
                       # ELEVEN sessions. Cumulative volume roughly doubles over
                       # 20, and so does ACC - 95 fired on 31% of the live
                       # universe instead of the intended 20%. Any ACC bar must
                       # be quoted WITH the window length it was fitted on.
BLATANT_MIN = 10_000   # PRINT: dollars in one contract-day.
# 25,000 -> 10,000 on 2026-10-27. Measured on 420 events (10%+ gap) vs 648
# controls at LEAD 10, liquidity-controlled, bootstrapped by name:
#   $100,000  recall 10%  ctrl  5%  LR 1.98  [1.23, 3.20]   41 events
#   $ 50,000         12%        7%     1.67  [1.13, 2.54]   51
#   $ 25,000         15%       10%     1.50  [1.08, 2.05]   65   <- was
#   $ 10,000         20%       14%     1.44  [1.12, 1.85]   86   <- now
#   $  5,000         24%       19%     1.24  [0.99, 1.54]  100   interval hits 1
#   $  1,000         37%       30%     1.26  [1.05, 1.52]  157
# NOTE the direction: this path gets BETTER as the bar RISES - 1.98 at $100k is
# the highest LR measured all day. 10,000 is chosen for RECALL, trading 0.06 of
# LR to nearly double the events caught (65 -> 86), because phase 2 does the
# filtering and ~94 names/day is readable. Below 10k it breaks down.
BLATANT_VOI = 2        # PRINT: multiple of PRIOR-session OI (0 prior OI qualifies).
# 2026-10-26, SECOND revision. The first pass set these at $250k / 10x by
# eyeballing the name list. Measured on 337 event / 490 control windows,
# liquidity-controlled, a window qualifies if it holds any print clearing the bar:
#
#     bar            catch   FPR    LR     95% CI
#     $250k / 10x       7%    2%   3.72   [1.84, 9.45]   <- the eyeballed setting
#     $100k /  5x      17%    4%   4.44   [2.80, 7.83]
#     $25k  /  2x      37%   14%   2.61   [2.03, 3.48]   <- chosen
#     $25k  /  1x      44%   19%   2.32   [1.86, 2.95]
#
# Paired bootstrap, $25k/2x minus $250k/10x:
#     dLR    -1.63  CI [-6.80, +0.69]  NOT distinguishable
#     dcatch +29.9% CI [+24.9%, +35.0%] DIFFERENT
#
# The LR is indistinguishable at every setting; the catch is not. Tightening
# bought no measurable quality and discarded 30 points of events. It also
# contradicted the 2026-10-25 hindsight pass, where the 121 blatant prints had
# a MEDIAN v/OI of 2.2 - right on this bar, nowhere near 10.
#
# Phase 1 maximises RECALL; phase 2 does the discriminating (it took 97 names
# to 1 on 2026-10-26). Subtle-but-real is worth more than blatant-but-rare.
# 2026-10-26: FIX exposed this. $1,160 stock, whole 1.00-1.30 band held 938
# contracts of OI, and on 10-20 a single strike 22% out of the money that had
# ZERO open interest took 280 contracts - $2,979,200, 95% of it stuck. The OI
# floor (added the same morning to kill MSCI's voi=289 on OI of 3) excluded
# the name entirely. The floor belongs on the RATIO, not on the name: a large
# absolute print qualifies a name whatever its open interest looks like.
LOG = H / "scan_log.csv"
SNAP = H / "snapshots"          # contract-level tape, one file per scan day
SNAP_SESS = 10                  # sessions of detail kept per firing name
MERGER = {"425", "PREM14A", "DEFM14A", "SC 14D9", "SC 13E3", "PREM14C",
          "DEFM14C", "SC TO-T"}
# Deliberately EXCLUDES "DEF 14A" and "DEFA14A" - those are routine annual
# proxies, 24,861 of them in filings.json, and would flag most of the universe.
DEAL_LOOKBACK = 540    # MERGER forms only
AGMT_LOOKBACK = 120   # 8-K item 1.01, now a SEPARATE flag - see below
# WAS 120 DAYS FOR BOTH, AND IT WAS WRONG (fixed 2026-10-28). A single 120-day
# cut was
# applied to BOTH the deal and the earnings test, and a merger stays pending far
# longer than four months, so any deal announced earlier read as "no deal".
#
# UNF is the case that exposed it. It ranked 7th on the first surprise-only list
# with x_deal_public BLANK, while holding:
#     2026-05-11  DEFM14A                 definitive merger proxy
#     2026-05-26  425                     merger communication
#     2026-06-12  8-K 5.07, 7.01, 8.01    shareholder vote held
# 169 days before the scan - a fully public, still-pending merger on a list
# whose entire purpose is finding information that is NOT public. Its
# $1,028,800 "footprint" was 1,286 calls bought on 2026-10-27 AFTER the stock
# fell 10.4%, i.e. merger-arb repricing, not accumulation.
#
# filings.json holds back to 1994 (median filing age 1,723 days), so 120 was a
# code choice, not a data limit. 540 days covers a long-pending deal; the flag
# stores the DATE, so phase 2 can tell a 5-month-old proxy from an 18-month-old
# one and judge whether it is still live. A completed or abandoned deal will
# over-flag - that is the accepted cost of not routing public mergers into a
# non-public-information screen.
#
# AND 8-K ITEM 1.01 IS NOW A SEPARATE FLAG, which was the bigger error. It had
# been OR-ed into x_deal_public, but 1.01 is "Entry into a Material Definitive
# Agreement" - credit facilities, leases, supply contracts, employment terms,
# anything material. Measured over the 1,013 names scanned on 2026-10-27:
#
#   definition                                 120d   365d   540d
#   8-K item 1.01 ALONE                         32%    67%    79%
#   425 alone                                    3%     6%     8%
#   MERGER forms, no 1.01                        6%    10%    13%
#   MERGER + 1.01 (what it used to be)          34%    68%    79%
#
# One name in three signs a material agreement every four months, so widening
# the lookback on the combined test flagged 79% of the universe - unusable as
# an exclusion. Splitting them makes x_deal_public mean what its name says
# (13% at 540 days) and keeps the 1.01 information visible as
# x_material_agmt without letting it drive anything.
#
# WHAT THIS GIVES UP: a merger agreement IS first announced via 8-K 1.01, so
# x_deal_public now misses a deal for the few days or weeks before the first
# 425 / DEFM14A / SC 14D9 appears. That is the right trade - those first days
# are also the only window in which the screen could legitimately have seen
# something before the market - but it means x_deal_public is not a guarantee
# the news is old.
iso = lambda s: date(*map(int, s.split("-")))



def snapshot(rows, out, sessions, today):
    """Write the contract-level tape for every name that fired.

    WHY THIS MUST HAPPEN THE SAME DAY. On 2026-10-25 an attempt to recover the
    39 verified events that had no panel data failed almost completely. DXFeed
    keeps NO history for a delisted ticker, and a closed deal delists the
    target - so EA, WBD, Kellanova, Discover, Ansys, Hologic, Exact Sciences,
    Marathon, Dayforce, Verint, Clearwater and US Cellular all traded tens of
    thousands of contracts before their announcements and are now permanently
    unreadable. Waiting for the outcome before capturing the detail loses
    exactly the cases that resolve as POSITIVES.

    NOT filtered to the signal band. The band (1.00-1.30 moneyness, <= $2.00)
    is the DETECTOR; if positives and false positives differ somewhere outside
    it, a band-filtered snapshot could never show that. Every traded contract
    goes in.

    One file per scan day so nothing is ever overwritten, plus an append-only
    index with a blank `resolved` column for the EDGAR check to fill in later.
    """
    SNAP.mkdir(exist_ok=True)
    fired = {o["sym"] for o in out if o["fires"]}
    if not fired:
        return 0, 0
    keep = set(sessions[-SNAP_SESS:])
    meta = {o["sym"]: o for o in out}
    cols = ["scan_date", "sym", "fired", "gate", "spike3", "voi", "blatant", "footprint",
            "n_flags", "spot", "contract", "expiry", "strike", "date",
            "sess_back", "close", "volume", "open_interest", "moneyness", "dte"]
    sess_ix = {d: len(sessions) - 1 - i
               for i, d in enumerate(reversed(sessions))}
    recs = []
    for r in rows:
        if r["sym"] not in fired or r["date"] not in keep:
            continue
        try:
            if float(r["volume"] or 0) <= 0:
                continue
        except (TypeError, ValueError):
            continue
        m = meta[r["sym"]]
        recs.append({
            "scan_date": today, "sym": r["sym"], "fired": 1,
            "gate": m["gate"], "spike3": m["spike3"], "voi": m["voi"],
            "footprint": m["footprint"], "n_flags": m["n_flags"],
            "spot": m["spot"], "contract": r["contract"],
            "expiry": r["expiry"], "strike": r["strike"], "date": r["date"],
            "sess_back": len(sessions) - 1 - sess_ix[r["date"]],
            "close": r["close"], "volume": r["volume"],
            "open_interest": r["open_interest"],
            "moneyness": r["moneyness"], "dte": r["dte"]})
    f = SNAP / f"snap_{today}.csv"
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(recs)

    # index of fires, for the EDGAR resolution step to annotate. ONE ROW PER
    # (scan_date, sym): re-running the scan on a date REPLACES that date's rows
    # rather than appending, so a second run against a refreshed live_panel
    # does not leave two rows with conflicting feature values. Any `resolved`
    # the EDGAR step already wrote is carried forward. (2026-10-26)
    idx = SNAP / "fires.csv"
    icols = ["scan_date", "sym", "spot", "spike3", "voi", "footprint",
             "n_flags", "x_deal_public", "x_material_agmt", "x_earnings",
             "x_expiry_week", "x_recent_gap",
             "n_contracts", "band_volume", "coverage", "resolved", "event_date"]
    # How much of the universe this scan actually saw. collect_live walks names
    # in sorted order, so a run killed early covers an ALPHABETICAL prefix and
    # the day looks like a normal scan with fewer fires. On 2026-10-26 it saw
    # 516 of 1067 names - A through K - and wrote 33 fires, none of them from
    # L-Z. Without this column attribute.py would later score every L-Z event
    # that day as a phase-1 miss on names that were never looked at.
    try:
        uni = json.loads((H / "universe_optionable.json").read_text())
        n_uni = len(set(uni))
    except Exception:
        n_uni = 0
    n_seen = len({r["sym"] for r in rows})
    if n_uni and n_seen < 0.98 * n_uni:
        coverage = f"PARTIAL {n_seen}/{n_uni}"
    elif n_uni:
        coverage = f"full {n_seen}/{n_uni}"
    else:
        coverage = f"{n_seen}/?"
    bysym = {}
    for r in recs:
        b = bysym.setdefault(r["sym"], [0, 0.0])
        b[0] += 1
        b[1] += float(r["volume"] or 0)
    prior, kept, extra = {}, [], []
    if idx.exists():
        with idx.open() as fh:
            rd = csv.DictReader(fh)
            # ANY column the record has gained that this writer does not know
            # about - phase2 verdicts, hand annotations - is preserved. On
            # 2026-10-26 a phase2 column cost the whole forward record: the
            # file was opened "w" (truncating it) and writerows then raised
            # ValueError on the unknown key, which the caller swallowed as
            # "scan unaffected". 102 rows and 28 verdicts went to zero while
            # the scan printed success.
            extra = [c for c in (rd.fieldnames or []) if c not in icols]
            for r in rd:
                if r.get("scan_date") == today:
                    prior[r.get("sym")] = r          # same date -> superseded
                else:
                    kept.append(r)
    cols = icols + extra
    # Write to a sibling temp file and rename only on success. A crash mid-write
    # now leaves the previous record untouched instead of truncated.
    tmp = idx.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in kept:
            w.writerow({c: r.get(c, "") for c in cols})
        for sym in sorted(fired):
            m = meta[sym]
            p = prior.get(sym, {})
            row = {c: p.get(c, "") for c in extra}     # keep this date's verdicts
            row.update({
                "scan_date": today, "sym": sym, "spot": m["spot"],
                "spike3": m["spike3"], "voi": m["voi"],
                "footprint": m["footprint"], "n_flags": m["n_flags"],
                "x_deal_public": m["x_deal_public"],
                "x_material_agmt": m.get("x_material_agmt", ""),
                "x_earnings": m["x_earnings"],
                "x_expiry_week": m["x_expiry_week"],
                "x_recent_gap": m.get("x_recent_gap", ""),
                "n_contracts": bysym.get(sym, [0, 0])[0],
                "band_volume": round(bysym.get(sym, [0, 0.0])[1]),
                "coverage": coverage,
                "resolved": p.get("resolved", ""),
                "event_date": p.get("event_date", "")})
            w.writerow(row)
    # Refuse to shrink the record. Only a smaller same-date fire count is a
    # legitimate reason for fewer rows; losing OLD dates never is.
    n_old_before = len(kept)
    n_old_after = sum(1 for r in csv.DictReader(tmp.open())
                      if r.get("scan_date") != today)
    if n_old_after < n_old_before:
        tmp.unlink()
        raise RuntimeError(f"fires.csv would lose {n_old_before - n_old_after} "
                           f"historical rows - refusing to write")
    tmp.replace(idx)
    return len(recs), len(fired)


def main():
    rows = list(csv.DictReader((H / "live_panel.csv").open()))
    sessions = sorted({r["date"] for r in rows})
    sig_days, base_days = set(sessions[-SIG_N:]), set(sessions[-(SIG_N+BASE_N):-SIG_N])
    today = max(sessions)
    fil = json.loads((D / "filings.json").read_text())

    vol = defaultdict(lambda: defaultdict(float))
    oi, spot, strikes = defaultdict(float), {}, defaultdict(dict)
    tot_vol = defaultdict(float)
    spot_at = {}          # latest date seen per name, for `spot`
    tradek = defaultdict(dict)   # sym -> strike -> [signal volume, price]
    for r in rows:
        try:
            m, px = float(r["moneyness"]), float(r["close"] or 0)
        except (TypeError, ValueError):
            continue
        # BUG FIX 2026-10-27. Was `spot[sym] = float(r["spot"])`, which keeps
        # whatever row comes LAST IN THE FILE - the OLDEST date, not the most
        # recent. Harmless while collect_live wrote one constant spot per name;
        # the moment that was fixed to write historical spots, this started
        # reporting a six-week-old price (INTC 108.75 from 17 Sep instead of
        # 93.76) and picking the tradeability bracket around it.
        if r["date"] >= spot_at.get(r["sym"], ""):
            spot[r["sym"]] = float(r["spot"])
            spot_at[r["sym"]] = r["date"]
        # TOTAL option volume, every strike, no price cap. OBSERVATIONAL - it
        # changes nothing that fires. The scope floor was CALIBRATED on total
        # volume (what 25% of the busiest contract-day buys) but applied to the
        # BAND volume below, which is far stricter. KNSA on 2026-10-27: 7,751
        # total, 276 in band, excluded as untradeable while its busiest in-band
        # contract could absorb $126,471. (2026-10-27)
        tot_vol[r["sym"]] += float(r["volume"] or 0)
        # BUG FIX 2026-10-27. Was an ABSOLUTE `px > 2.00`. Median spot in this
        # universe is $38.82, so $2.00 is 5.2% of the median name but only 0.4%
        # of a $500 one - the cap was loose on cheap names and nearly closed on
        # expensive ones. KNSA at $79: its accumulation traded $2.18-2.80 and
        # the band read ZERO on every day that mattered, which is why the gate
        # called it thin(6).
        # PRICE CAP REMOVED 2026-10-27. It was `px > 2.00` (absolute), then
        # briefly 3% of spot. Both were a PHASE-3 constraint - what we would be
        # willing to BUY - living inside PHASE 1, where it decided what we could
        # SEE. Measured over 6,255 name-days: the cap cut median band volume 9x
        # (536 -> 58) and halved the share of names clearing MIN_SESS (67% ->
        # 36%). It was the ONLY gate parameter that bound; MIN_VOL at 100, 200,
        # 500 or 1,000 all gave identical recall once it was gone. Removing it
        # takes recall on 8%+ gaps from 8% to 19%.
        #
        # KNSA is the case: 1,031 contracts at $2.50 on 2026-10-15 against a 3%
        # cap of $2.40. Ten cents over, so the band recorded ZERO on the single
        # largest accumulation day. The same contract at $2.18 the next day was
        # inside. Price moved; the thesis did not.
        #
        # TRADEABILITY is now MEASURED, not capped - see tradeable_usd below.
        # Requiring $10,000 of capacity costs 1 point of recall and removes 7
        # fires of 119, so it barely binds: the cap was never buying tradeability.
        # per-STRIKE signal volume, collected BEFORE the band filter so strikes
        # BELOW spot are included - the band starts at moneyness 1.00 and would
        # otherwise hide the entire lower half of the bracket.
        if r["date"] in sig_days and px > 0:
            try:
                _k = float(r["strike"])
            except (TypeError, ValueError):
                _k = 0.0
            if _k:
                _c = tradek[r["sym"]].setdefault(_k, [0.0, 0.0])
                _c[0] += float(r["volume"] or 0)
                _c[1] = max(_c[1], px)
        if not (1.00 <= m < 1.30) or px <= 0:
            continue
        vol[r["sym"]][r["date"]] += float(r["volume"] or 0)
        o = float(r["open_interest"] or 0)
        oi[r["sym"]] = max(oi[r["sym"]], o)
        if r["date"] in sig_days:
            k = float(r["strike"])
            cur = strikes[r["sym"]].get(k)
            if cur is None or o > cur[1]:
                strikes[r["sym"]][k] = (px, o)

    # TRADEABILITY across ONE BELOW / ONE AROUND / ONE ABOVE spot. Three
    # contract anywhere in the band. The busiest line is often far out of the
    # nearest by absolute distance can all land on one side; a bracket cannot.
    # For each of the three, take 25% of its
    # signal-session volume at its price - being more than a quarter of a thin
    # option's daily volume is a footprint, not a fill - and sum them.
    # This REPLACES the price cap: capacity is measured, never used to exclude.
    trade = defaultdict(float)
    tradn = defaultdict(int)
    for _sym, _by in tradek.items():
        _sp = spot.get(_sym, 0)
        if not _sp or not _by:
            continue
        _below = sorted(k for k in _by if k < _sp)
        _above = sorted(k for k in _by if k >= _sp)
        _pick = []
        if _below:
            _pick.append(_below[-1])               # 1 BELOW spot
        if _above:
            _pick.append(_above[0])                # 1 AROUND spot
            if len(_above) > 1:
                _pick.append(_above[1])            # 1 ABOVE that
        trade[_sym] = sum(0.25 * _by[k][0] * _by[k][1] * 100 for k in _pick)
        tradn[_sym] = len(_pick)

    # Daily closes for the whole universe, for x_recent_gap. Refreshed by
    # run_spoor.py before this runs, so it is current.
    try:
        _eq = json.loads((D / "equity_daily.json").read_text())
    except Exception:
        _eq = {}

    GAP_LOOKBACK, GAP_MIN = 20, 0.12

    def recent_gap(sym):
        """Did this name already gap >= GAP_MIN in the last GAP_LOOKBACK
        sessions? The user's argument, 2026-10-26: a recent gapper gapped
        BECAUSE of a preceding event, so its elevated option activity has an
        innocent explanation and the detector cannot tell an echo from a
        precursor. That makes post-gap fires a candidate false-positive source.

        A FLAG, NOT A FILTER - the screen stays frozen and nothing stops
        firing. The panel cannot settle this: collect_mine.py built the control
        pool with EVENT_GUARD=40 calendar days around every known event, which
        is exactly the window a preceding gap would fall in, leaving only 34
        post-gap controls. Three cuts of that data failed the same way. The
        forward record can answer it - compare resolution rates for flagged vs
        clean fires once enough have resolved.
        """
        d = _eq.get(sym) or {}
        ser = {k: (v[0] if isinstance(v, list) else v) for k, v in d.items()
               if (v[0] if isinstance(v, list) else v) and len(k) == 10
               and k <= today}
        ks = sorted(ser)[-(GAP_LOOKBACK + 1):]
        for i in range(1, len(ks)):
            if ser[ks[i]] / ser[ks[i - 1]] - 1 >= GAP_MIN:
                return ks[i]
        return ""

    def earn_dates(sym):
        f = fil.get(sym)
        if not isinstance(f, list):
            return []
        return sorted({d for form, it, d in f
                       if d and str(form).startswith("8-K") and "2.02" in (it or "")})

    def next_earnings(sym):
        """last 2.02 + that name's own median cadence. +/- 2 WEEKS on any one
        name, so it is a FLAG and never a filter. The error is real: on
        2026-10-27 it put INTU's next report at Nov 24 when the pattern says
        late November, and the signal contract expired Nov 20 - on the day."""
        ds = earn_dates(sym)
        if len(ds) < 2:
            return None
        dd = [iso(x) for x in ds]
        g = sorted(x for x in ((dd[i+1]-dd[i]).days for i in range(len(dd)-1))
                   if 40 <= x <= 140)
        cad = g[len(g)//2] if g else 91
        nxt = dd[-1] + timedelta(days=cad)
        while nxt < iso(today):
            nxt += timedelta(days=cad)
        return nxt

    def flags(sym):
        """Every exclusion as a flag. None of them drop the row."""
        f = fil.get(sym)
        out = {"x_deal_public": "", "x_material_agmt": "", "x_earnings": "",
               "x_expiry_week": "", "x_recent_gap": recent_gap(sym),
               "x_earn_in_window": "", "x_earn_ahead": "", "x_expiry_spans_earn": ""}
        # SCOPE, logged so the forward record can score it (2026-10-29). The
        # surprise-only decision lived only in surprise_list.py, applied by hand
        # after the fact, so nothing in the log said WHY a name was dropped.
        #   x_earn_in_window      an 8-K 2.02 ACTUALLY FILED inside the window.
        #       KNX is why this exists: it passed a forward-only filter (next
        #       report ~Jan 20, correct) and ranked near the top of the list,
        #       while its $8.6M of blocks sat either side of a 2026-10-21
        #       earnings release INSIDE the signal window. A resolved scheduled
        #       event, not a surprise precursor.
        #   x_earn_ahead          estimated next report, in days.
        #   x_expiry_spans_earn   the SIGNAL CONTRACT expires after that date.
        #       ADBE is why: its window was clean of earnings so it passed, but
        #       the Jan 15 contract spans a Dec 10 report. The position's LIFE
        #       contains a scheduled event even though its signal window does
        #       not - the mirror image of the KNX case.
        _w0 = sessions[0] if sessions else today
        _in = [d for d in earn_dates(sym) if _w0 <= d <= today]
        if _in:
            out["x_earn_in_window"] = max(_in)
        _n = next_earnings(sym)
        if _n:
            out["x_earn_ahead"] = (_n - iso(today)).days
        if isinstance(f, list):
            deal_cut = (iso(today) - timedelta(days=DEAL_LOOKBACK)).isoformat()
            agmt_cut = (iso(today) - timedelta(days=AGMT_LOOKBACK)).isoformat()
            for form, it, d in f:
                if d > today:
                    continue
                if form in MERGER:
                    # MOST RECENT match, not the last one in list order.
                    if d >= deal_cut and d > out["x_deal_public"]:
                        out["x_deal_public"] = d
                if form.startswith("8-K") and "1.01" in (it or ""):
                    if d >= agmt_cut and d > out["x_material_agmt"]:
                        out["x_material_agmt"] = d
                if form.startswith("8-K") and "2.02" in (it or "") \
                   and abs((iso(d) - iso(today)).days) <= 5:
                    if d > out["x_earnings"]:
                        out["x_earnings"] = d
        # monthly expiry: the third Friday
        d = iso(today).replace(day=1)
        while d.weekday() != 4:
            d += timedelta(days=1)
        third = d + timedelta(days=14)
        if abs((iso(today) - third).days) <= 3:
            out["x_expiry_week"] = third.isoformat()
        return out

    # largest single contract-day in the last 6 sessions where volume took out
    # the PRIOR session's open interest. Open interest is published a day late,
    # so the comparison must be against the previous print, not the same day.
    blat = {}
    conser = defaultdict(dict)
    for r in rows:
        try:
            v = float(r["volume"] or 0); o = float(r["open_interest"] or 0)
            c = float(r["close"]); m = float(r["moneyness"])
        except (TypeError, ValueError):
            continue
        conser[(r["sym"], r["contract"])][r["date"]] = (v, o, c, m)
    # MUST match the conditions the bar was measured under (voi_bar.py):
    # moneyness >= SIG_MNY, inside the SIG_N signal sessions. Scanning the whole
    # 1.00-1.30 band over 6 sessions fired 201 of 299 eligible names - 67% -
    # against a measured FPR of 14%. The rule was looser than its measurement.
    recent = set(sessions[-SIG_N:])
    # ---- BUILD: ACC, accumulation -------------------------------------
    # ACC = cumulative volume in ONE out-of-the-money contract over that
    # contract's open interest at the START of the window.
    #
    # THAT DESCRIPTION IS ONLY TRUE FOR 19% OF FIRES. The denominator is floored
    # at 1, so a contract starting the window with ZERO open interest gets an
    # ACC equal to its raw contract volume, not a multiple. On the 220 fires of
    # 2026-10-27:
    #     window-start OI == 0    164  (74.5%)   acc == raw contract volume
    #     window-start OI 1-9      14  ( 6.4%)   acc inflated 10x or more
    #     window-start OI >= 10    42  (19.1%)   acc is a real multiple
    # So the 498 bar does NOT mean "498 times over the standing position" for
    # most fires; it means "498 contracts traded in a new line". At the same
    # control rate the two honest bars are acc_ratio >= 31 and acc_new >= 1,183.
    #
    # THE DEGENERATE BRANCH IS THE CLEANER ONE, which was not expected. A
    # contract starting at zero OI cannot be closed into, so its volume is
    # almost necessarily NEW positioning. Correlation with the open interest
    # actually created over the window:
    #     start OI == 0    corr 0.766   median dOI/vol 0.76    4% end net lower
    #     start OI >= 10   corr 0.745   median dOI/vol 0.48   12% end net lower
    #     pooled           corr 0.477   <- what mixing the two scales costs
    #
    # SPLITTING THE THRESHOLD WAS TESTED AND REJECTED (acc_split.py, lead 10,
    # 420 events vs 648 controls, bars matched to the same 7.7% control rate):
    #     BUILD alone   current  LR 1.57 [1.10, 2.28]   split  LR 1.73 [1.20, 2.53]
    #     FULL RULE      current  LR 1.79 [1.49, 2.16]   split  LR 1.81 [1.51, 2.19]
    # +0.02 on the full rule with intervals almost entirely overlapping, so the
    # firing threshold STAYS. The two components are logged (acc_ratio, acc_new,
    # acc_branch) so the forward record can settle on live outcomes what the
    # panel cannot resolve.
    #
    # WHY IT EXISTS. Paths A and B read a 3-session window and a single print,
    # so they are BURST detectors. Measured 2026-10-27 on 420 events (10%+ gap)
    # vs 648 controls, liquidity-controlled, bootstrapped by name:
    #
    #            lead 1   lead 3   lead 5   lead 10
    #   voi/blat   1.38     1.09     0.93      1.02     <- dies past lead 3
    #   ACC        1.66     1.54     1.30      1.40     <- survives
    #
    # AUC at lead 10: ACC 0.551 [0.515, 0.590]; voi 0.476 [0.438, 0.515], i.e.
    # the burst paths are slightly ANTI-predictive at the lead we would trade.
    # KNSA is the case: ~3,300 contracts into a line holding 25, over ELEVEN
    # sessions - SIG_N=3 can see three of them.
    #
    # NO SIZE FLOOR. A $25k cumulative floor lifts LR 1.40 -> 1.50 and discards
    # 34% of signals, and the discarded ones pay MORE (median 5.00x vs 4.28x).
    # The moneyness floor IS load-bearing: below 1.12 ACC runs at 0.72-0.73,
    # i.e. accumulation near the money predicts the ABSENCE of an event.
    acc, acc_con, otmv, allv = {}, {}, defaultdict(float), defaultdict(float)
    acc_ratio, acc_new, acc_oi0 = defaultdict(float), defaultdict(float), {}
    for (sym, con), by in conser.items():
        ds = sorted(by)                      # oldest -> newest
        if len(ds) < 2:
            continue
        cum = sum(by[d][0] for d in ds)
        allv[sym] += cum
        if by[ds[-1]][3] < SIG_MNY:          # moneyness at the NEWEST session
            continue
        otmv[sym] += cum
        if cum <= 0:
            continue
        oi0 = by[ds[0]][1]                   # OI at the START of the window
        a = cum / max(oi0, 1.0)
        if a > acc.get(sym, 0.0):
            acc[sym], acc_con[sym], acc_oi0[sym] = a, con, oi0
        # The two components, LOGGED ONLY - neither gates anything.
        # ACC_OI_FLOOR is 10 rather than 0 because a ratio against an open
        # interest of 3 is noise, not a 100x accumulation.
        if oi0 >= ACC_OI_FLOOR:
            acc_ratio[sym] = max(acc_ratio[sym], cum / oi0)
        else:
            acc_new[sym] = max(acc_new[sym], cum)

    for (sym, _con), by in conser.items():
        ds = sorted(by)
        for i in range(1, len(ds)):
            if ds[i] not in recent:
                continue
            v, _o, c, m = by[ds[i]]
            if m < SIG_MNY:
                continue
            poi = by[ds[i - 1]][1]
            # $250k alone lets in every mega-cap: NVDA printed 5,445
            # contracts against 1,854 already open, a ratio of 2.9. What made
            # FIX blatant was 167 contracts into open interest of 1. Require
            # both size AND an extreme ratio - this is an escape hatch for
            # thin chains, not a second general path.
            # BUG FIX 2026-10-27. `poi < 1` discarded every print into a
            # strike with ZERO prior open interest - the purest form of the
            # thesis, a position opened where nobody was. The guard existed to
            # avoid dividing by zero; the right reading of v/0 here is
            # INFINITE, not disqualifying. Measured on the live panel: 132
            # prints of $25k+ at moneyness >= 1.12 were being dropped, $13.8M
            # of notional, including KTOS taking 12,577 contracts into open
            # interest of 0 for $1,446,355 on 2026-10-21.
            if v <= 0 or c <= 0:
                continue
            if poi >= 1 and v / poi < BLATANT_VOI:
                continue
            d = v * c * 100
            if d > blat.get(sym, 0.0):
                blat[sym] = d

    # MIN_SESS as a FRACTION of the window actually present (see MIN_SESS_FRAC).
    # On a live run the window is the last SIG_N+BASE_N sessions, so this
    # reproduces the old 8-of-20; in a replay with a shorter window it scales
    # instead of silently tightening.
    _wlen = min(len(sessions), SIG_N + BASE_N)
    _min_sess = max(1, round(MIN_SESS_FRAC * _wlen))
    out = []
    for sym, byday in vol.items():
        act = [d for d, v in byday.items() if v > 0]
        tot = sum(byday.values())
        gate = ("ok" if len(act) >= _min_sess and tot >= MIN_VOL
                else f"thin({len(act)}/{_min_sess})" if len(act) < _min_sess
                else f"quiet({tot:.0f})")
        bd = [byday.get(d, 0.0) for d in base_days]
        sd = [byday.get(d, 0.0) for d in sig_days]
        base = statistics.mean(bd) if bd else 0.0
        sp = (statistics.mean(sd) / base) if base > 0 else (
            float("inf") if sum(sd) > 0 else 0.0)
        voi = (sum(sd) / oi[sym]) if oi[sym] > 0 else 0.0
        ks = sorted(strikes[sym])
        fp = None
        if ks:
            px_, o_ = strikes[sym][ks[0]]
            if px_ > 0:
                fp = (200_000 / (px_ * 100)) / max(o_, 1)
        rec = dict(date=today, sym=sym, spot=round(spot.get(sym, 0), 2), gate=gate,
                   sessions=len(act), vol20=round(tot), base=round(base, 1),
                   tot_vol20=round(tot_vol.get(sym, 0.0)),
                   tradeable_usd=round(trade.get(sym, 0.0)),
                   trade_strikes=tradn.get(sym, 0),
                   sig=round(sum(sd)), spike3=("inf" if sp == float("inf") else round(sp, 2)),
                   voi=round(voi, 3), oi=round(oi[sym]),
                   footprint=(round(fp) if fp else ""),
                   strike=(ks[0] if ks else ""),
                   blatant=round(blat.get(sym, 0.0)),
                              # BUG FIX 2026-10-27. This read `gate == "ok" AND (voi OR
                   # blatant)`, so a thin name could never fire blatant however
                   # large the print - the exact opposite of the documented
                   # intent ("a name must not be gated OUT by a thin chain... a
                   # large absolute print qualifies a name whatever its open
                   # interest looks like"). KNSA: 1,031 contracts into open
                   # interest of 25 on 2026-10-15, $257,750 at moneyness 1.17,
                   # 41x the whole prior position - gated out as thin(6),
                   # because its band volume read ZERO under the price cap.
                   # The blatant path now BYPASSES the gate.
                   acc=round(acc.get(sym, 0.0), 1),
                   acc_contract=acc_con.get(sym, ""),
                   acc_ratio=round(acc_ratio.get(sym, 0.0), 1),
                   acc_new=round(acc_new.get(sym, 0.0)),
                   acc_branch=("ratio" if acc_oi0.get(sym, 0.0) >= ACC_OI_FLOOR
                               else "new" if sym in acc_oi0 else ""),
                   otm_share=round(otmv.get(sym, 0.0)
                                   / max(allv.get(sym, 0.0), 1.0), 3),
                   window_vol=round(allv.get(sym, 0.0)),
                   fires=((blat.get(sym, 0.0) >= BLATANT_MIN        # PRINT
                           or acc.get(sym, 0.0) >= ACC_MIN          # BUILD
                           or (otmv.get(sym, 0.0)
                               / max(allv.get(sym, 0.0), 1.0) >= RESCUE_OTM
                               and allv.get(sym, 0.0) >= RESCUE_VOL))  # REACH
                          # OTM_FLOOR applies to EVERY path. See the note at
                          # the top: without it the union fires on half the
                          # market and scores WORSE than any single path.
                          and (otmv.get(sym, 0.0)
                               / max(allv.get(sym, 0.0), 1.0)) >= OTM_FLOOR
                          and (sp >= SPIKE_MIN if USE_SPIKE_GATE else True)))
        rec.update(flags(sym))
        # x_expiry_spans_earn needs the SIGNAL CONTRACT's expiry, which is not
        # known inside flags() - acc_con is built later. ADBE is the case: its
        # 20-session window held no earnings so it passed the scope filter,
        # while the .ADBE270115C295 contract it fired on expires after a Dec 10
        # report. The position's LIFE contains a scheduled event. Flagged only.
        _c = acc_con.get(sym, "")
        _m = re.match(r"^\.[A-Z]+(\d{6})[CP]", _c or "")
        if _m and rec.get("x_earn_ahead") not in ("", None):
            try:
                _e = date(2000 + int(_m.group(1)[:2]), int(_m.group(1)[2:4]),
                          int(_m.group(1)[4:6]))
                _ne = iso(today) + timedelta(days=int(rec["x_earn_ahead"]))
                if _e >= _ne:
                    rec["x_expiry_spans_earn"] = _ne.isoformat()
            except (ValueError, TypeError):
                pass
        # x_recent_gap is OBSERVATIONAL and deliberately excluded from n_flags.
        # n_flags drives the "TO RESEARCH" list; counting it there would push
        # flagged fires off that list, they would get less phase-2 attention,
        # and the resolution-rate comparison it exists to enable would be
        # biased by our own triage. Tag it, do not act on it. (2026-10-26)
        rec["n_flags"] = sum(1 for k, v in rec.items()
                             if k.startswith("x_") and v
                             and k not in ("x_recent_gap", "x_material_agmt"))
        # x_material_agmt is excluded for the same reason as x_recent_gap: it is
        # OBSERVATIONAL. It fires on 34% of the universe (one name in three signs
        # a material agreement every four months), so counting it in n_flags
        # would push a third of all fires off the "TO RESEARCH" list and bias the
        # resolution-rate comparison by our own triage. Tag it, do not act on it.
        out.append(rec)

    # ONE ROW PER (date, sym). This used to append unconditionally, so every
    # re-run of a date stacked another full copy: on 2026-10-26 five runs left
    # 2,303 rows for 479 names, 4.8x. attribute.py takes within-day percentiles
    # over these rows and counts each name once per copy, so every recall and
    # precision number it produced would have been wrong. Re-running a date now
    # REPLACES that date, matching how fires.csv behaves.
    cols = list(out[0].keys())
    kept = []
    if LOG.exists():
        with LOG.open() as f:
            rd = csv.DictReader(f)
            cols = list(dict.fromkeys(list(rd.fieldnames or []) + cols))
            seen = set()
            for r in rd:
                if r.get("date") == today:
                    continue                      # superseded by this run
                k = (r.get("date"), r.get("sym"))
                if k in seen:                     # drop pre-existing duplicates
                    continue
                seen.add(k)
                kept.append(r)
    tmp = LOG.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in kept:
            w.writerow({c: r.get(c, "") for c in cols})
        for r in out:
            w.writerow({c: r.get(c, "") for c in cols})
    tmp.replace(LOG)
    # contract-level tape for the firing names. Wrapped because a snapshot
    # failure must never take down the scan or the log.
    nrec, nsym = 0, 0
    snap_err = None
    try:
        nrec, nsym = snapshot(rows, out, sessions, today)
    except Exception as e:
        snap_err = f"{type(e).__name__}: {e}"
        print(f"  SNAPSHOT FAILED ({snap_err})")

    fired = [o for o in out if o["fires"]]
    clean = [o for o in fired if o["n_flags"] == 0]
    if "--csv-only" in sys.argv:
        print(f"{len(out)} rows appended to {LOG}")
        return
    print(f"SPOOR {today}   signal {min(sig_days)}..{max(sig_days)}\n")
    print(f"{len(out)} scored | "
          f"{len(fired)} fired | {len(clean)} after flags\n")
    print(f"  {'sym':<7}{'spot':>8}{'strike':>8}{'spike3':>8}{'vol/OI':>8}"
          f"{'fp':>7}  flags")
    print("  " + "-" * 68)
    for o in sorted(fired, key=lambda x: -(x["spike3"] if x["spike3"] != "inf" else 1e9)):
        fl = " ".join(k[2:] for k in ("x_deal_public", "x_earnings", "x_expiry_week") if o[k])
        print(f"  {o['sym']:<7}{o['spot']:>8.2f}{str(o['strike']):>8}"
              f"{str(o['spike3']):>8}{o['voi']:>8.2f}{str(o['footprint']):>7}  {fl}")
    print(f"\n  TO RESEARCH ({len(clean)}): "
          + (" ".join(o["sym"] for o in clean) or "none"))
    print(f"  flagged out: "
          + (" ".join(f"{o['sym']}({o['n_flags']})" for o in fired if o["n_flags"]) or "none"))
    print(f"\n  log appended to {LOG} - every name, every day, flags not filters")
    if snap_err:
        # Never print success for a step that failed. The old code printed the
        # fires-indexed line unconditionally, so a wiped record looked like a
        # clean run in the log. 2026-10-26.
        print(f"\n  !! SNAPSHOT AND FIRES INDEX NOT WRITTEN: {snap_err}")
        print(f"  !! snapshots/fires.csv is UNCHANGED - re-run after fixing")
        sys.exit(1)
    print(f"  snapshot: {nrec:,} contract rows for {nsym} firing names "
          f"-> snapshots/snap_{today}.csv")
    print(f"  fires indexed in snapshots/fires.csv with resolved= blank")


if __name__ == "__main__":
    main()
