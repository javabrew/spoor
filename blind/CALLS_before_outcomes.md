# BLIND CALLS — written 2026-11-22 BEFORE opening blind/SEALED_outcomes.csv

Reader: Claude. Inputs: blind/dossiers.txt only (no gap, band, P&L or anchor-day data).
Call = direction of the anchor-session move: UP / DOWN / NONE (no read).
Confidence 1 (weak) .. 3 (strong). TRADE = would take the long-call trade (UP, confidence >= 2).

## Pre-specified scoring (decided now, before outcomes)
  1. TRADE calls: share that went UP at all (UP10 + UP_SOME) vs the base of all 58 cases.
  2. All UP calls vs all non-UP calls among the 14 fires: up share in each.
  3. Description: v3 fires as a whole (14) vs base - an out-of-sample description of v3,
     NOT the frozen forward score (that needs forward cases after 2026-11-22).
  With 14 fires nothing here can be significant; this is a rehearsal of the procedure.

| Fire | Call | Conf | TRADE | Reading |
|---|---|---|---|---|
| SPXC | UP | 3 | yes | Dormant 170C (OI 1-6 for weeks). T-1: 50 lots above mid, then 25 at the ask, 3 x 5 at/near the ask in the last 15 minutes. Day lots 92, next stamp +92: every lot OPENED. One buyer, held into the event, 2% OTM. The cleanest single-actor build in the set. |
| PI | UP | 2 | yes | T-1: 8 + 14 + 28 lots of 190C (8% OTM) bought AT THE ASK within 27 seconds, paying a $1.80-wide market - urgency. OI 38 -> 98 (+60): opened. Context muddies it: a 773-lot put position rolled 155P -> 165P (same size) - a large holder adjusting a hedge after a rally. |
| ATI | UP | 2 | yes | One actor working an order: 6-9 lot clips of 170C at the ask, every few minutes on 10-27 while the stock FELL 167 -> 159 (buying weakness), then 32 lots on T-1. OI 29 -> 92 -> 125: opened and held, ~95 lots. Against: heavy 155P flow the same day (unsigned, $500K+), and a -15% drop on 10-22 means a lot is already in the price. |
| NVT | UP | 2 | yes | 54 lots 140C at the ask (5% OTM) on 10-27, three hours BEFORE a 700-lot 135/140 call-spread floor trade; on 10-28 repeated 140/145 call-spread blocks. OI 15 -> 770. Institutional bullish structures + the first buyer ahead of them. Crowd risk: it is a busy, rising name (122 -> 142). |
| SIRI | UP | 1 | no | 52 and 89 lots of ATM 27.5C at the ask on separate days, plus steady 2-6 lot buyers; OI 36 -> 196 opened steadily. A cheap retail name - looks like a crowd, not one informed buyer. |
| BG | UP | 1 | no | Small at-ask buys (5, 6 lots), then 40 lots near the ask 10-28, OI +47 opened. But the stock slid 104 -> 96 into T-1 and the calls halved. |
| AN | NONE | 1 | no | 15 lots 185C (9% OTM) at the ask late T-1, barely over $5K. Same afternoon 87 lots of 170P (ATM) unsigned - possibly a collar/hedge. No read. |
| ODFL | NONE | 1 | no | 2 + 6 lots at the ask, $8K, a week out; stock fell 193 -> 181 the next day. Too small to read. |
| MPWR | NONE | 1 | no | 2 lots of a Dec 14% OTM call ($10K) in a chain trading millions a day. Noise. |
| STX | NONE | 1 | no | 16 lots 640C ($84K) at the ask, then small adds - but the chain traded ~$90M over the window. A dormant strike in a mega-busy chain is incidental. |
| STRL | NONE | 1 | no | Stock crashed 426 -> 347 inside the window, then rebounded to 389 by T-1. Fire = many 2-4 lot at-ask buys across 4 strikes on the rebound day - a crowd chasing the bounce. |
| VICR | NONE | 1 | no | Stock -29% inside the window (267 -> 191). 20+5+5 lots bought at the ask on 10-15, but 82 + 10 + 2 + ... lots SOLD at the bid the same day; OI +149. Two-sided: dip-buyers vs writers. |
| UAL | DOWN | 1 | no | The "buy" (79 lots at 5.25 at the ask) prints in the same 2 seconds as 18 + 83 lots SOLD at the same 5.25 - one seller working down a quote that had collapsed to 5.20/5.25. Mis-signed: this is a ~180-lot SELLER, stock falling 102 -> 96. OI +147 = new short calls. |
| TER | DOWN | 1 | no | The only buy is 2 lots ($5.8K); 40 minutes later 69 lots ($199K) SOLD at the bid on the same contract, OI 34 -> 80. A large writer dominates; stock fell 347 -> 311 in the window. |

## Counts
  TRADE (UP, conf >= 2): SPXC, PI, ATI, NVT        (4)
  UP conf 1:            SIRI, BG                   (2)
  NONE:                 AN, ODFL, MPWR, STX, STRL, VICR   (6)
  DOWN:                 UAL, TER                   (2)

## Lessons for the procedure, before outcomes
  - Two of 14 fires (UAL, TER) are not buyers at all on reading: a seller sweeping a
    collapsing quote can print "at the ask" (UAL), and a large writer can sit on the same
    contract (TER). v3's clauses cannot see either.
  - Five fires sit in names whose stock moved 10-30% INSIDE the 5-session window
    (ATI, STRL, VICR, plus UAL/TER drifts): the event was partly pre-empted.
  - Size relative to the chain matters: STX and MPWR fire on noise in mega-chains.

## SCORED 2026-11-22 (outcomes opened once, after the sha256 above)
  58-case base: 29/58 up (50%); bands UP_SOME 29, DN_SOME 20, FLAT 6, DOWN10 3, UP10 0.
  1. TRADE calls up 2/4 (ATI +5.9, PI +3.1; SPXC -4.5, NVT -8.9) vs base 50%.
  2. UP calls up 3/6; non-UP calls up 4/8; DOWN calls: TER -3.5 (right), UAL +3.4 (wrong).
  3. v3 fires up 7/14 = 50% vs base 50%; non-fires 50%.
  The strongest read (SPXC, conf 3: one buyer, 92 lots all opened, held) went DOWN 4.5%.
  Nothing separates. With 14 fires this is a rehearsal, not a test - but it gives no hint of skill.
