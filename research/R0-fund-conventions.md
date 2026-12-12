# R0 · what an ETF return actually measures

**11 December 2026 UTC.** Input reconciliation, no strategy selection. The [frozen EXP-003](../EXP003.md) paths use split-adjusted closing prices with fractional reinvestment at the ex-date close. A fund's NAV, bid/ask midpoint, last sale and an investor's realized price can differ. An ex-date receivable is not settled cash.

## Issuer check

Recorded diagnostic scope in the [checkpoint](../STATE.md) before calculations. Compare before modeled trading costs, in USD, against issuer market performance. The rounding interval is ±0.5 bp for percentages displayed with two decimals. Differences are modeled minus published, not execution slippage.

| Issuer and window | Definition | Finding |
|---|---|---|
| [iShares IEF](https://www.ishares.com/us/products/239456/ishares-710-year-treasury-bond-etf) and [EFA](https://www.ishares.com/us/products/239623/ishares-msci-eafe-etf), each calendar year 2021–25 | Both disclosures changed from midpoint to closing price on August 10, 2020. Market-price series account for distributions. | 10/10 within rounding. Worst absolute gap 0.4951 bp. No inference about the earlier midpoint era. |
| [State Street GLD](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-gold-shares-gld), year ending November 30, 2026 | Market Value uses bid/ask midpoint at NAV calculation time. No cash distributions in the frozen sample. | +0.2152 bp. One close match does not make price definitions equivalent. |
| [State Street SPY](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy), same year | Market Value also uses the midpoint. Fund Before Tax NAV is a separate series. | **FAIL** exact market reconciliation, +15.2958 bp. Keep the historical input and the exception visible. |

### Where the SPY difference arises

Checked all 87 ex-dates against [State Street historical distributions](https://www.ssga.com/library-content/products/fund-data/etfs/us/spdr-etf-historical-distributions.xlsx). All dates paired. One cash amount, December 17, 2021, differed by more than $0.0005 per share, outside the comparison year. The four payments in the comparison year arrived 41–43 calendar days after ex-date. All settled within the interval, so no ending receivable was dropped.

| Fixed issuer amounts, same trailing year | Ex-date reinvestment | Pay-date reinvestment |
|---|---:|---:|
| Last close vs published midpoint market return | +15.2923 bp | +12.0517 bp |
| [NAV history](https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx) vs published NAV return | +3.6340 bp | +0.4321 bp |

Changing distribution precision alone accounts for under 0.004 bp here. Payment timing explains approximately 3.24 bp on the close path. The NAV/pay-date calculation matches within rounding. It does not establish State Street's exact intermediate conventions. Historical midpoint quotes were unavailable. The remaining market gap cannot be assigned to spreads, skill or vendor error. The initial NAV parser encountered empty workbook rows. The check excludes blanks and requires coverage of every frozen price date. Detached Decimal share accounting and a separate pandas growth-factor calculation agreed to five decimal places in bp.

**Disposition: ADOPT_AS_BASELINE** a clearly labeled closing-price total-return proxy for research, with the frozen cases unchanged. **DEFER** any claim of settled, self-financing cash availability or broker-realizable performance. A subsequent reviewed specification must separate receivables from spendable cash, track distributions through exits, avoid double-counting distributions or fund expenses, and document whether the chosen price can be executed. No retroactive cost adjustment.

## Portfolio interpretation

* **Geography is not crash insurance.** [Asness, Israelov & Liew (2011)](https://doi.org/10.2469/faj.v67.n3.1) distinguish short-run co-movement from long-horizon country diversification. **ADAPT** that distinction for interpreting SPY and EFA. Both are equity exposures. The USD listing of a foreign equity fund does not remove underlying currency risk.
* **Duration is not cash.** [AQR, A Changing Stock-Bond Correlation](https://www.aqr.com/Insights/Research/Journal-Article/A-Changing-Stock-Bond-Correlation) documents different macro regimes and the risks of renewed positive correlation. IEF tracks intermediate Treasuries. The issuer's current duration cannot be applied to an earlier vintage. **REJECT** treating a 60/40 capital split as constant risk, or using IEF as the cash comparator.
* **Gold has no guaranteed real floor.** [Erb & Harvey, working paper](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2078535) question short- and medium-horizon realized inflation hedging. [Published article](https://doi.org/10.2469/faj.v69.n4.1) discusses both valuation mean reversion and possible shifts in demand. **DEFER** any dedicated inflation-hedge role without liability horizon, inflation vintage and opportunity-cost evidence.
* **Opportunity cost.** For a cash switch, distinguish the return on the foregone holding from the return on attainable cash over the same dates, after turnover and settlement effects. A signal affecting multiple correlated sleeves is one portfolio decision. A large number of small transfers does not increase the number of independent observations.

## Audit trail

Queries were the four ticker names plus issuer “market price returns”, “market value”, “historical distributions”, “NAV history”, “international diversification”, “stock-bond correlation” and “golden dilemma”. The latter research claims are from abstracts and institutional summaries. Nasdaq's dividend endpoint supplied no usable SPY data. The issuer workbook provided both dates and amounts. No redistribution rights assumed.

The [aggregate gaps and file digests](../evidence/issuer-check-20261211.json) identify six local issuer inputs in ignored `.research/diagnostics/issuer/`. In table order the HTML filenames are `ief.raw`, `efa.raw`, `state.raw`, `spl.raw`. The linked workbooks are `spydiv.xlsx` and `spynav.raw`. With those frozen inputs and the original EXP-003 archive, run `python research/issuer_check.py` from the repository root with openpyxl 3.1.5. Compare the entire JSON including hashes. Current web pages are rolling snapshots. A changed page is not an exact replay. No public CI download or new off-host copy of these supplemental pages was made.
