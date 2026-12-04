# Spoor, short side — proposed rules
Drafted 2026-10-25. MOSTLY UNTESTED — panel_puts.csv is still collecting and
there are only 6 terminated-agreement events in hand. Marked [M] measured,
[A] assumed.

## Why it may be better hunting than the long side
[A] The decision is made at the CUSTOMER. Procurement and category managers at a
large company deciding to drop a small supplier have no connection to that
supplier's ticker, no blackout, no compliance system covering them, and often no
idea the rule applies to them. That is the least surveilled configuration in
this project.
[M] The magnitude is predictable in advance. Customer concentration is disclosed
in the 10-K, so you know before anything happens that losing Customer A costs 34%
of revenue. On the long side you never know the premium until it is announced.
[M] Castlight lost Walmart and fell 25.8% in a day.

## Three places it differs from the long side, and all three matter

### 1. DO NOT EXCLUDE EARNINGS — invert the rule
[M] Castlight disclosed the Walmart loss IN THE Q2 EARNINGS RELEASE. A revenue
guidance change is exactly what a quarterly report is for, so customer losses
surface there by default. The earnings exclusion that costs the long side 20% of
catches would have discarded this event entirely.
-> SHORT SIDE: watch names GOING INTO earnings rather than excluding them. The
   pre-earnings window is the signal window, not the noise.

### 2. SHORTER KNOWLEDGE WINDOW -> SHORTER HOLD
[M] Castlight's CEO said they learned "the previous week". That is ~5 trading
sessions, against 6-8 for BRZE and six months for AXTA.
[A] If a week is typical, the signal window is 3-5 sessions and the hold is 5,
not 10. Which also means a third of the capital per position.

### 3. LAYOFFS ARE THE AFTERMATH, NOT THE WARNING
[M] Castlight announced 50-75 cuts as a RESPONSE to losing Walmart. The 8-K item
2.05 test found 1 of 111 targets filing one beforehand. Hand-checking six names
showed the same: cuts follow bad news, they do not precede it.
-> do not use layoffs as a leading indicator. Use customer concentration instead,
   which is knowable in advance.

## Universe — and here the pool IS the opportunity
Unlike the long side (where the strategic-review pool covered only 9% of deals
and scanning everything beat it), the short side has no equivalent broad scan,
because there is no "any company can lose a customer" population worth watching.
  - 10-K discloses a single customer >= 20% of revenue
  - $5-$150, optionable, PUTS actually trading (not just calls)
  - expect 100-300 names, a standing watchlist
[A] 1,316 companies disclose concentration language and 930 disclose dependence
language (both measured); the subset above 20% is unmeasured because EDGAR full
text search returns no snippets - it needs per-filing fetches.

## Signal
Mirror of the long side, on puts:
  spike3 = mean(put volume, last 3 sessions) / mean(sessions 4-20)
  vol/OI = last-3-session put volume / peak put open interest
  band   = strike/spot 0.70-1.00, price <= $2.00, <= 45 DTE
[A] PLUS the asymmetry that only two panels can give: PUTS WITHOUT CALLS. A
directional bet on bad news shows puts alone; a hedge or a volatility position
shows both. This is the one thing the long side could never test and it may be
where the whole signal lives.

## Exclusions, short side
  already public      the stock already gapped down - same free lever, 0 cost
  market-wide down    the 2025-04-09 problem in reverse; cut dates where many
                      names fall together [M: median day has 12 names gapping
                      8%+, so the cut belongs near 60]
  sector-wide         a whole sector falling is not company news
  NOT earnings        see above - inverted

## Trade
  nearest strike BELOW spot, 30-45 DTE, cheap
[A] puts on small caps are wider and thinner than calls, so the spread problem -
  already the dominant cost on the long side - is worse. The price floor should
  probably be higher than the $0.30 proposed for calls.

## What has to be measured before any of this is real
  1. payoff:        what a cheap near-money put pays on a -25% gap (needs
                    panel_puts.csv, collecting now)
  2. signal:        does v1 fire before the 6 terminated-agreement events
  3. the asymmetry: puts-without-calls, pre vs control
  4. the universe:  how many names actually disclose >20% concentration AND
                    have tradable puts
