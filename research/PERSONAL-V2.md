# Personal investment intelligence · V2

**Decision under study** — When changing an existing exposure, would a simpler instrument, a different size or waiting serve the same thesis better at acceptable combined risk? One investigation at a time. The owner decides. No position or risk preference is inferred from prior trades.

## Evidence before advice

Reconcile trade dates, fills versus orders, splits, transfers and reinvestments to each current quantity. Compare discretionary activity on identical windows. Inspect both closed cycles and the open book. Separate gross losses from net wealth. Check proceeds redeployment before calling any sale premature. A fill cannot establish intent.

[Barber & Odean](https://faculty.haas.berkeley.edu/odean/papers/returns/Individual_Investor_Performance_Final.pdf) found high turnover costly in an older US sample. [Odean](https://faculty.haas.berkeley.edu/odean/papers/disposition/disposition.html) documents asymmetric realization. Different taxes, risk budgets, fees and information can explain individual patterns. Neither paper diagnoses an individual. [FINRA 09-31](https://www.finra.org/rules-guidance/notices/09-31) explains daily resets. Compare actual fund paths with same-index unlevered exposure before interpreting long-window returns. Equal dollars imply different risks. A trending path can benefit from compounding.

Separate demand and margins, price-implied growth, revisions, sentiment, timing, instrument and size. Ask what would disprove the business case. Even an intact thesis may exceed loss capacity. Conversely a price decline alone does not invalidate it. Compare patient holding with changing the instrument or reducing exposure rather than applying mechanical stops.

## Smallest useful review

Use existing [decision records](LIFECYCLE.md) and [performance conventions](PERFORMANCE.md) privately. This is a manual review protocol. No new execution service.

1. Before advice, capture ID, UTC time, cutoff and sources, proposed action and rationale, current combined exposure, funding, maximum acceptable loss and what would change the owner's mind. If intent was never recorded, keep the case retrospective.
2. Before outcomes, freeze **A** original proposal, **B** independent alternative or explicit abstention, **C** no discretionary change including ordinary contributions, **D** feasible passive use of the same funds. A missing review has no B result. Specify buy, hold, wait, add, reduce or exit, quantity, price eligibility, expiry, thesis horizon, evaluation dates, contrary evidence and invalidation. Preserve the actual owner choice separately.
3. Match starting assets, cash flows and funding. Include assets sold to finance changes, cash yield, distributions, splits, costs and applicable taxes once. Mark eligible hypothetical trades at the same observable future convention. Keep actual fills distinct. If required marks or funding are missing, flag the comparison. Never manufacture a fill.
4. At maturity compare terminal net wealth differences, TWR, drawdown, concentration and loss against the risk limit. Show B versus A, C and D including bad warnings and missed upside. Record process errors separately from market uncertainty. Keep the original horizon after early exit. Each local contrast changes one assumption. Never sum overlapping contrasts. For combined impact replay one chronological funded path per alternative, rejecting unavailable capital. Without it report local effects only.

## Low-cost indicator review

Public references below require no new subscription for these checks. Inspect releases as available. Vendor history can change. Incremental predictive value remains unproven.

|Use|Observation and rationale|Limit and decision|
|---|---|---|
|Expectations and valuation|At filings compare required growth at current price across explicit margin, dilution and discount-rate assumptions with [reported facts](https://www.sec.gov/edgar/sec-api-documentation). Distinguish delivered results from the price hurdle.|Multiple assumption sets fit. Historical consensus unavailable means surprise unknown. Adapt for thesis review only. [Aggregate valuation evidence](https://www.nber.org/papers/w8221) cannot time a stock.|
|Trend and breadth|Daily total return versus broad and industry proxies separates participation from market direction. Equal vs cap weight highlights leadership.|Composition and reversal confound. Use as context only. Short windows do not replicate [French momentum](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_mom_factor.html).|
|Risk and sentiment|Daily realized dispersion informs size. [VIX](https://www.cboe.com/tradable_products/vix/) adds option-implied 30-day broad uncertainty.|Backward volatility lags. Risk premia and horizon mismatch preclude directional or issuer inference. [Sentiment effects](https://www.nber.org/papers/w10449) vary across firms. Reject headline polarity as a trade trigger.|
|Positioning and flows|[CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm) weekly futures crowding and [ICI](https://www.ici.org/research/stats/flows) weekly estimated fund demand might distinguish positioning from fundamentals.|Tuesday positions normally released Friday, hedges obscure intent, estimates revise and categories are broad. Defer ingestion until a live question needs it.|

**Historical sanity check, retrieved 2026-12-13 UTC.** [Yahoo chart example](https://query1.finance.yahoo.com/v8/finance/chart/SPY?interval=1d&period1=1704067200&period2=1797120000&events=div%2Csplits). Reindex adjusted closes to XNYS from 2024-01-02 through 2026-12-11. All 740 dates present for each series below. Use endpoint ratios minus one and [pandas fractional changes](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.pct_change.html) without filling. Volatility is sample SD of 63 daily returns times √252.

|Proxy|21 sessions|63 sessions|Annualized volatility|
|---|---:|---:|---:|
|SPY|−7.18%|−7.08%|20.77%|
|RSP|−4.82%|−1.07%|15.72%|
|QQQ|−7.21%|−9.58%|32.34%|
|XLK|−10.49%|−15.21%|40.93%|

RSP lost less than SPY despite both falling. Equal weight changes the concentration diagnosis but cannot count advancing stocks. VIX closed at 23.25. No directional forecast or point-in-time claim follows.

## Scope and stop rule

|Surface|Keep|Simplify|Pause|Remove from active work|
|---|---|---|---|---|
|Public application|Source versions, analytics, lifecycle, controls and failures|Collect independently, review only on decisions or material changes|Autonomous selection, new arms and complex instruments|Daily decision expectations and trade quotas|
|Private runtime|Pinned code, API guards, reservations and verified evidence|Manual authorized operations only|Paid inference, new schedules and connector development|Assumption that a chat grant transfers to a runner|

ChatGPT can read authorized private records for personal review. GitHub has no verified brokerage bridge. No credentials, case data or personal results in Git or CI. Verify permission, scope and byte-identical restoration before relying on any private handoff. Keep old records intact.

At day 30 count eligible and missed reviews, documented changes in reasoning, useful counterarguments, errors, matured comparisons, outstanding horizons, incremental cash costs and weekly maintenance minutes. Separate setup time. Compare with a short owner-only checklist. Keep only demonstrated benefits. If evidence is sparse, maintain collection and defer expansion. No inference of skill from one month.
