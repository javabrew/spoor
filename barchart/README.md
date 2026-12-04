# Barchart UOA ingestion

**Do not hand-transcribe these files.** On 2026-10-25 Claude re-typed a pasted
Barchart export into a heredoc, captured only 76 of ~250 rows, and invented
three rows (INTC, CSCO, CVLG) that were not in the source. The file was
deleted. Fabricated rows in a research input are worse than a missing file,
because nothing downstream can detect them.

**Workflow:** save the export to
`study/spoor/barchart/uoa_<YYYY-MM-DD>.csv` and tell Claude the path. Claude
reads it from disk. No copying.

## Expected columns (Barchart default UOA export)

Symbol, Price~, Exp Date, DTE, Type, Strike, Moneyness, Bid, Latest, Ask,
Volume, Open Int, Vol/OI, Imp Vol, IV, Delta, Time

`Time` is the data date, which is NOT the download date - a file downloaded
Sunday 10-25 carries Friday 10-23 data. Key the file by the `Time` value.

## Triage, from the research in LOG_2026-10-25.md

The raw list is dominated by weekly megacap gamma. In the 76-row sample, 55
rows (72%) had DTE <= 6, concentrated in MU (10), AMD (8), AVGO (6), TSLA (6),
AAPL (4) - all in their earnings week. Those are not informed flow.

    DTE >= 21          match the hold; scoring 5-day options is incoherent
    $ >= 25,000        volume x price x 100. The blatant-print floor: informed
                       prints ran a $127k median against $17k for all others
    moneyness >= 1.12  where mb34 separates (LR 3.21, CI 2.43-4.22)

On the sample those three cuts took 76 rows to 8, in 7 names.

## What to log, and why

Log EVERY name Barchart lists, including ones Spoor does not flag - those are
the direct evidence of what the detector is blind to, and they are the most
informative cases we can collect. Snapshot the full chain for them the same
day: once a target delists the history is gone (EA, WBD, Kellanova and nine
others are permanently unreadable for exactly this reason).

Barchart's Vol/OI is the same family as spike3 and vol_over_oi, which ranked
158th and 126th of 186 features. So the honest prior is that it adds little on
its own. The test is whether it is INDEPENDENT of mb34 - measure the rank
correlation once there are a few weeks of data. Barchart needs only 1.35x of
independent lift for the combination to clear breakeven.
