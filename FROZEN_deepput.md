# FROZEN SPEC - deep OTM outright put buying. Written 2026-11-01, BEFORE collection.

## Why this one is different

Every other measure in this project needed to know WHO INITIATED a trade, and
the only available answer was DXFeed's inferred side, which agrees with open
interest direction 49% of the time. Nine constructions were built on that coin
flip.

Here the sign is DETERMINED BY ECONOMICS, not inferred. Selling a 15-20% OTM
put collects a few cents against the risk of the stock halving; nobody runs it
as a strategy. So volume there is customer BUYING, with a market maker on the
other side because they must quote.

The one real exception is the spread short leg - buy the 10% put, sell the 20%
to cheapen it - and that is screenable, because a spread leaves comparable
volume at two strikes in the same session and expiry.

## The spec

    UNIVERSE   earnings movers >=10%, entry IV >= 0.75,
               >=$50k/day of near-money option premium
    SPAN       the 15 sessions before pre_end
    DEEP       put strike <= 0.85 x spot AT THE TIME of the bar
    OUTRIGHT   no nearer-strike put in the same session and expiry with
               volume within 0.8x of it
    SIGNAL     any deep outright put premium at all -> predict DOWN
               none                                 -> predict UP

    PASS       LR+ >= 1.5 with a 95% CI excluding 1
    FAIL       CI contains 1

15% IS FIXED BECAUSE IT IS WHERE THE OUT-OF-SAMPLE PANEL CLEARED, not where
training looked best. Training preferred 20% (LR 1.73 [1.07, 3.17]) while the
hourly out-of-sample cleared at 15% (LR 1.71 [1.10, 3.13]). Choosing the
training optimum is exactly what killed the T-2 span yesterday: 73% in sample,
55% out, zero edge over always-guessing-the-majority.

NO OTHER DEPTH OR TOLERANCE IS TO BE TRIED ON THIS DATA.

## Why high IV, having spent the night arguing for low IV

Low IV is where the TRADE pays - cheap options, big multiple on a surprise. But
it is not where the SIGNAL can be seen. Measured 2026-11-01:

```
  put premium by distance below spot
                     LOW-IV mid-caps    HIGH-IV panel
    0-5%                   71.6%            36.2%
    15-20%                  1.8%            11.9%
    20-30%                  0.1%             6.3%
```

In low-IV names 95% of put premium sits within 10% of spot and the deep strikes
are empty - nobody sells a 20% OTM put there, and nobody buys one either. The
two criteria cannot both be satisfied. High IV is also where P(move>=10%) is
0.65-0.77 rather than ~5%, which the economics showed is the binding term.

## What it is being tested on

135 uncollected high-IV cases from surprise.csv, 63 down / 72 up, 2026-01 to
2026-08. No name overlaps panel_earn5, panel_oos1h or cand25. Baseline 53%.

## What a pass would and would not mean

At LR 1.7 against a 53% prior the posterior is about 66%. Behind an IV>=0.80
gate, where P(move) is 0.77 and 65% direction pays roughly +30% per trade, that
is the right order of magnitude to matter. It would move this from "weak
consistent lean" to "worth trading small" - NOT to established. Sample sizes
here resolve LR 1.5 from LR 1.0 and little else.

---

## RESULT: FAILED, 2026-11-01. And it exposed why the earlier signal existed.

Scored once on 135 fresh high-IV cases, 63 down / 72 up, no name overlapping
any earlier panel.

```
              DOWN     UP
  fired         63     72          EVERY case fired
  quiet          0      0
  LR+ 1.00   CI [1.00, 1.00]   hit 47% vs 53% baseline
```

**THE BINARY IS DEGENERATE, AND THE EARLIER RESULT WAS A COLLECTION ARTEFACT.**

parts.py, earn_collect.py and oos_collect.py all built their strike grid as
0.80 to 1.15 x spot. A 15% OTM put sits at 0.85 - near the edge. A 20% OTM put
sits at 0.80 - the boundary itself. So a case recorded as having "no deep
activity" very often had none COLLECTED, not none traded.

This run used +/-35% coverage. With the grid actually reaching the deep strikes,
every one of 135 cases shows deep outright put premium, and the presence/absence
signal has nothing left to separate.

That also explains the thing that was odd at the time and not chased: the
threshold would not replicate between panels (training cleared at 20%,
out-of-sample at 15%). It was tracking where each panel's strike grid ran out.

### The continuous version, post-hoc, also nothing

```
  depth     n   median DOWN   median UP     AUC    luck   perm p
  15%     135        0.0245      0.0271   0.531   0.598   0.262
  20%     135        0.0078      0.0084   0.512   0.598   0.408
  25%     135        0.0023      0.0016   0.539   0.598   0.216
  30%     135        0.0004      0.0002   0.553   0.598   0.135
```

### What stands and what does not

STANDS: the economics. Nobody sells a 15-20% OTM put for pennies, so volume
there is customer buying and the sign is DETERMINED rather than inferred. That
reasoning was never wrong.

DOES NOT: that knowing the sign helps. Deep OTM outright put buying carries no
information about which way a high-IV earnings reaction goes, on 135 cases with
adequate strike coverage.

**THE RULE THIS BUYS:** a measure defined at the edge of the collected strike
grid is measuring the grid. Check coverage before interpreting any moneyness
threshold - plot the share of premium by depth and confirm it falls off because
trading falls off, not because collection stops.
