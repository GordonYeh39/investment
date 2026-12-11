# T06 · price history adjudication, 2026-12-11 UTC

**FAIL for unqualified investment use.** This is a diagnostic on the frozen [EXP-003 inputs](../evidence/exp003.json), not a replacement feed, return series or backtest. No dates or values were corrected.

| Original primary vs Yahoo, 1976–2025 | Paired | More than 10 bp apart | Of those, month ends | Third source covers | Near primary only | Near Yahoo only | Uncovered disputes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cboe SPX vs ^GSPC | 12,604 | 15 | 2 | 2 | 1 | 1 | 13 |
| FRED NASDAQCOM vs ^IXIC | 12,605 | 286 | 18 | 264 | 0 | 264 | 22 |

The original denominator is Yahoo. “Near” means within one basis point of the corroborating close, for triage only. Month end is the last expected XNYS session. A standard-library Decimal recount using cross-multiplication and calendar dates independently matched the table. The one-basis-point check and era breakdown are exploratory, not new ingestion tolerances.

* **Nasdaq.** [Direct COMP history](https://api.nasdaq.com/api/quote/COMP/historical?assetclass=index&fromdate=1976-01-01&todate=2025-12-31&limit=14000) returned 10,660 rows starting 1984-10-11. Only 10,386 were expected sessions. Non-session values are not prices for simulation. All 264 covered disputed closes were within 0.0051 index points of Yahoo. Of 286 disputes, 145 were in 2003 and 93 in 2004. The 22 uncovered disputes all precede that direct history. The [NYSE notice](https://ir.theice.com/press/news-details/2017/NYSE-Group-Announces-2018-2019-and-2020-Holiday-and-Early-Closings-Calendar/default.aspx) confirms Good Friday closure on 2019-04-19. Keep the extra FRED date excluded.
* **SPX.** The archived FRED SP500 comparison covers 2,276 expected sessions. It supports Yahoo on 2019-02-28 and Cboe on 2021-08-11. Do not prefer either vendor globally. The Nasdaq endpoint returned no SPX instrument despite HTTP 200. ALFRED vintage retrieval timed out. The 1999-12-31 Cboe gap and 1985-09-27 extra observation remain recorded.
* **Limits.** Only 8 Nasdaq and 4 SPX disputes were near the preceding or following Yahoo session. A blanket one-day shift cannot explain them. Agreement does not establish independent provenance. The current [Nasdaq rulebook](R0-evidence.md) allows late close corrections, but the archived feed does not establish which vintage changed, when, or why. FRED also cites Nasdaq as its source. No attribution of fault. Do not substitute Nasdaq-100, adjust price-only series for dividends or suppress month-end disagreements.
* **Next evidence.** Obtain dated provider corrections or vintage-matched official closes, prioritizing the 2003–04 cluster, the earliest uncovered period, and conflicting SPX month ends. Distinguish historical index inception, dissemination, corporate actions and investable proxy inception. No broad allocation conclusion depends on this quarantine. EXP-003 traded ETF proxies separately.

## Reproduction

Restore the two original private archives per [EXP-003](../EXP003.md). Use the pinned Python environment. Keep the direct response in ignored storage. Its hash and URL are in the [audit](../evidence/index-review-20261211.json). A later response may be revised. Preserve a distinct filename and compare its hash before claiming a frozen replay.

```bash
python -m inv.index_review --snapshot .research/diagnostics/comp-20261211.json > .research/review.json
cmp .research/review.json evidence/index-review-20261211.json
```

The module verifies the original source hashes and reproduces the old counts before triangulating. It rejects empty, wrong-symbol, partial, nonpositive, nonfinite or duplicate reference responses. An initial short request returned 510 of 523 rows. The full request matched the provider's total. The additional direct response was retained locally, without publishing vendor payloads.
