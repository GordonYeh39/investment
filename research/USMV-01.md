# USMV-01 · defensive equity sleeve · research registration

12 December 2026 UTC. Research only. The decision is WAIT. No personal recommendation or model-generated allocation. This is a deterministic comparison proposal pending independent review.

## Question and scope before computing historical outcomes

Does buying the published MSCI USA minimum volatility portfolio via USMV add net value beyond reducing market risk mechanically? Among two iShares US factor wrappers (minimum volatility and sector-neutral quality), prioritize the one with lower trailing three-year volatility AND lower issuer P/E than the S&P 500 proxy. These attributes and current YTD summaries were already viewed. The screen selects USMV. It ranks research needs, not winners. No search over holdings or lookbacks. MSFT is an industry case study. Prior price requests for QQQ, RSP and NVDA do not enter the ranking.

Reuse [MSCI's constrained minimum variance index](https://www.msci.com/indexes/index/139133/msci-usa-minimum-volatility-usd-index) through its investable wrapper. [Frazzini and Pedersen](https://www.aqr.com/Insights/Research/Journal-Article/Betting-Against-Beta) discuss leverage constraints and a flatter security market line. Their financed long/short factor is not this long-only fund. [Ang et al.](https://doi.org/10.1111/j.1540-6261.2006.00836.x) study idiosyncratic volatility, a different exposure. [Prior register](R0-evidence.md) covers replication and selection risk. Lower realized volatility alone cannot establish a useful premium. Use actual ETF history and a passive risk control rather than reconstructing historical constituents.

## Locked diagnostic

Use 2013–15 for warmup and every full calendar year 2016–25 plus 2026 through Dec 11 separately. Each calendar year invest at first XNYS close, exit at last close. Remain flat over the intervening single interval and leave the 2026 position open with a liquidation reserve. This calendar convention provides comparable annual cycles, not a fitted signal. Start USD 1,000, roll all wealth, fractional units, no leverage or flows. Model reinvested ex-date distributions, embedded expenses and 10 bp per side. No income on unallocated overnight cash between cycles. Use the same execution for SPY and a passive starting mix of SPY and delayed DTB3. Set SPY fraction to the trailing three calendar years' daily USMV / SPY return standard deviation ratio capped at 100%, ending before entry. Drift until exit. Also disclose continuous SPY including the missed intervals and continuous bills. The ratio is an ex ante volatility approximation, not a hedge guarantee.

Report full net wealth, drawdown, excess Sharpe, relative gaps and completed comparisons. No IBKR estimates. No historical result counts as prospective. Reject any claim of superiority if the sleeve fails either full-window net market comparison or risk-adjusted comparison with scaled SPY. No retuning, no annualized alpha inference from ten cycles.

## Historical result · FAIL for adoption

[Market report and plan](US-2026-12-12.md) · [Registry and feedback](USMV-01.json) · diagnostic definition committed at dafcb98 before portfolio calculation. This is viewed history. The screen used contemporary fund information. No unseen holdout or receipt-backed trade.

| USD 1,000 funded 4 Jan 2016 | Final USD | CAGR | Ann. vol | Sharpe over bills | Max drawdown |
|---|---:|---:|---:|---:|---:|
| USMV | 2,965.14 | 10.45% | 14.25% | 0.605 | −33.10% |
| Same-cycle SPY | 4,056.77 | 13.66% | 17.80% | 0.678 | −33.70% |
| Volatility-scaled SPY + bills | 3,295.17 | 11.52% | 14.12% | 0.678 | −25.97% |
| Continuous SPY | 4,166.57 | 13.94% | 17.81% | 0.691 | −33.70% |
| Continuous bill proxy | 1,293.13 | 2.38% | 0.17% | undefined | <0.01% |

USMV gave up $330.03 against the scaled alternative with slightly higher realized volatility and a 7.13 percentage point deeper maximum drawdown. It did defend in 2018 and 2022, but lagged even the scaled alternative in 2020. Daily 5% expected shortfall was −2.11% versus −2.19% scaled and −2.73% SPY. One tail metric improved without establishing overall superiority. Continuous SPY also exposes the cost of resetting the annual position, including missed overnight moves.

### All annual cycles · net percentages

| Year | USMV | SPY | Scaled | IBKR |
|---|---:|---:|---:|---|
| 2016 | 11.74 | 13.36 | 11.42 | missing |
| 2017 | 18.36 | 20.54 | 17.21 | missing |
| 2018 | 1.19 | −5.42 | −4.17 | missing |
| 2019 | 28.56 | 30.82 | 24.57 | missing |
| 2020 | 5.39 | 17.04 | 13.12 | missing |
| 2021 | 22.31 | 30.26 | 26.55 | missing |
| 2022 | −9.04 | −18.80 | −16.54 | missing |
| 2023 | 10.01 | 26.47 | 23.53 | missing |
| 2024 | 15.07 | 25.34 | 20.67 | missing |
| 2025 | 7.60 | 17.77 | 14.36 | missing |
| 2026 to Dec 11 **open** | 7.90 | 3.84 | 3.78 | pending |

Two wins in ten completed cycles against SPY and five against scaled SPY. The 2026 mark is included in wealth and excluded from completed counts. Exploratory 95% circular block intervals for annualized average daily active return are −8.29 to +1.24 percentage points vs SPY and −4.83 to +2.81 vs scaled. These use the existing seeded performance helper, 252-session blocks, 2,048 resamples, no multiple-testing adjustment. Both include zero. They are not CAGR intervals. Ten annual cycles and a survivor selected today provide limited evidence. No market timing or forecast claim.

### Reproduce

Use [the project environment](../README.md#development-checks) and run `python research/usmv_study.py` with the original private files in `.research/dec12/`. Source requests on Dec 12 UTC were [USMV](https://query1.finance.yahoo.com/v8/finance/chart/USMV?period1=1356998400&period2=1797033600&interval=1d&events=div%2Csplits), [SPY](https://query1.finance.yahoo.com/v8/finance/chart/SPY?period1=1356998400&period2=1797033600&interval=1d&events=div%2Csplits) and [DTB3](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3), saved under ticker names. Hashes below identify the actual bytes. Revisions on redownload require separate evidence. Do not upload vendor responses.

* USMV · 6cfa1621cbe9ff89b477ae7eb64b0d2663446c58567ead5c8f8f0c4066e8dbe3
* SPY · a10305d9453682f1ffe0715819f594a5a64237d264e496303e8a17c3a3b14e0d
* DTB3 · d0132be9768ad57c18a6c6a1f395ff6dfb524ab13cdbfd838992aeaff6d913e5

USMV inception Oct 2011. Validated complete 2013-onward exchange sessions, 56 USMV and 55 SPY distributions and adjustment factors. USMV Dec 11 matched iShares. [SPY issuer](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy) Dec 10 close $703.50 matched the same date. No independent verification of all actions. Delayed bill returns use seven calendar days and revised series. All 2,752 evaluation sessions retained. Represent each reinvested position by a normalized return unit. Reconcile the existing closed-cycle engine against the sleeve engine and use the performance module on indexed net wealth paths. The historical timestamps encode assumed timing only. The initial zero-return funding boundary books the entry cost. Coefficients, fees and the 2026 open status are fixed in this dated analysis. No raw financial records in CI.

## USMV-01-P · frozen proposal, blocked for launch

* Purpose is a single independent replication of the negative finding. No portfolio substitution. Require independent R0 approval, approved model identity for consequential judgment, pinned source eligibility, full plan digest and trusted receipt **before** the Jan 4, 2027 XNYS open. Separate from the December pilot. If any gate fails, expire without entry. No delayed substitution.
* Give each reference and challenger its own USD 1,000. No deposits or withdrawals. Execute the same annual policy on Jan 4 close, HOLD, sell all at Dec 31 2027 close (verify exchange calendar on registration). No interim trading. Freeze entry and exit rules together. Inputs for sizing the scaled comparator require validated 2024–26 data before the opening deadline. If unavailable, block the cohort. Require prior receipts and complete observed marks. Do not infer a receipt from this document.
* Gross maximum 100% at entry, zero borrowing, zero derivatives or shorts. Reserve 10 bp each side, maximum funded capital at risk USD 1,000. The mandate accepts equity drawdowns in paper only. No intraday stops. Quarantine missing or revised data and signal a risk failure if drawdown exceeds the contemporaneous scaled control at final review. Preserve all losses. No discretionary re-entry.
* Primary owner hurdle is net cycle TWR strictly above the prebound actual aggregate IBKR over identical closes. The public co-hurdles are positive excess over SPY including distributions and higher net excess Sharpe over bills than the scaled alternative with no deeper drawdown. Record bill return, continuous SPY and official S&P 500 TR separately if licensed. A missing owner comparison is inconclusive even if public hurdles pass. Never substitute SPY for IBKR. If only public data are available, label any independently approved pilot standalone only.
* Record mark, idle balances and risk daily, review errors weekly and summarize monthly on demand. A single closed year is descriptive only. No automatic promotion, threshold updates or repeated searches.
