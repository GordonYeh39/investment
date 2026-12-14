# Prior-art research gate — v0.1
2026-12-12. Owner requirement: do not invent arbitrary strategies and run arbitrary tests. Reuse public evidence, data and code before new research. This initial catalog is a starting point, not an exhaustive survey or investment recommendation.

For active decision procedures use [PLAYBOOK-01](research/PLAYBOOK-01.md) and the [source register](research/INTEL-01.md#source-choice). [Earlier register](PRIOR_ART_REGISTER.md) dates and scope remain unchanged.

## Gate R0 (mandatory before new hypothesis or parameter search)
1. Specify portfolio objective, constraints, decision frequency, investable universe, capacity, data availability and risk. Separate strategic core from tactical overlay.
2. Search primary academic literature, institutional public research, published index methodologies and mature open-source implementations. Log query, date, source/version, coverage, access/license, empirical evidence, costs, timing, implementation details, limitations, conflicting evidence and reproducibility. Include null results and failure to replicate. Do not claim exhaustive coverage or access to proprietary alpha.
3. For each candidate, extract an implementable rule or declare insufficient disclosure. Distinguish published result, exact replication, adaptation and genuinely novel hypothesis. Identify whether public data and user constraints support it. Review publication bias, multiple testing, turnover, tax/cost, crowding/decay, and out-of-sample evidence.
4. Choose reuse > adapt > build. If existing evidence already answers the question, do not repeat a full study merely for activity. Perform minimal independent replication/accounting check only when needed, then test incremental applicability to actual constraints. Record why each test is necessary.
5. Produce a decision table ADOPT_AS_BASELINE / REPLICATE / ADAPT / DEFER / REJECT with citations, rationale, data requirements and open questions. Freeze evaluation plan, metrics, baseline, risk and search budget before experiments. No strategy deployment or promotion.
6. Treat R0 as incomplete until the source register and decision table are reviewed. Continue source discovery until key strategy families and contradictory evidence are covered, recording remaining gaps. Do not block independent safety, data or infrastructure repairs.

## Initial verified resource map (seed, not completed R0)
| Source | Research opportunity | Caveat |
|---|---|---|
| [AQR bibliography](https://www.aqr.com/insights/research/bibliography) | Trend, cross-sectional momentum, value, carry, defensive | Read papers and opposing evidence, not product claims |
| [AQR factor timing study](https://www.aqr.com/insights/research/journal-article/how-do-factor-premia-vary-over-time-a-century-of-evidence) and [monthly data](https://www.aqr.com/Insights/Datasets/Century-of-Factor-Premia-Monthly) | Century-long six-asset-class factor evidence; timing often fails after lags/cost | Public evidence not proprietary strategy or guaranteed tradability |
| [AQR trend following](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) | Long-horizon time-series momentum | Futures/multiasset implementation may not transfer to cash-only equities |
| [BlackRock systematic](https://www.blackrock.com/institutions/en-global/investment-capabilities/strategies/systematic-investing), [GTAA](https://www.blackrock.com/institutions/en-us/investment-capabilities/strategies/global-tactical-asset-allocation) | Factor and macro tactical portfolio design | High-level descriptions, not exact internal rules |
| [Vanguard model portfolio framework](https://corporate.vanguard.com/content/corporatesite/us/en/corp/articles/framework-behind-vanguards-model-portfolios.html), [rebalancing](https://investor.vanguard.com/investor-resources-education/portfolio-management/rebalancing-your-portfolio) | Strategic core, allocation, costs, rebalancing | Proprietary forecasts not available; extract public principles |
| [Kenneth French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) | Factor return controls, attribution, momentum and risk-free series | Check units, release dates, construction and licensing |
| [QuantConnect Research](https://github.com/QuantConnect/Research), [LEAN](https://www.quantconnect.com/docs/v2/lean-engine/getting-started) | Existing research notebooks, portfolio and execution models | Check exact strategy evidence, runtime and data licensing before adopting |
| [Microsoft Qlib](https://github.com/microsoft/qlib) | ML pipelines, risk and portfolio optimization, RD-Agent | Open-source capability is not proof of alpha; avoid complexity without need |

## Discovery backlog
Search Dimensional/Fama-French, MSCI/S&P DJI/FTSE Russell index methodology, JPMorgan/Goldman Sachs public asset allocation research, Research Affiliates, Robeco, Man Group, academic replication datasets and independent papers. Cover passive core/rebalancing, value/profitability/quality, momentum/trend, defensive/low volatility, macro regime, volatility targeting, seasonality and event-driven effects; assess tactical candidates against passive and risk-matched controls. Include rejection reasons. Review leverage/options separately only if research constraints allow; no real execution.
Existing SPY drawdown/VIX 5/20-day rules are negative controls, not privileged candidates.

## Source register schema
ID | citation/URL | date/version | institution/authors | strategy family | exact rule available? | dataset/code/license | empirical scope | cost/lag assumptions | contradictory evidence | transfer constraints | disposition | necessary incremental test | reviewer.
Keep generic public citations only here; private portfolio relevance and account data stay private. No secrets or proprietary documents in public Git.

## Research supplements

Read the [initial decision register](PRIOR_ART_REGISTER.md) with the [cross-source evidence and review questions](research/R0-evidence.md). The latter resolves selected access gaps including the Nasdaq methodology and independent volatility-management critiques. R0 is pending independent review. No new allocation test is approved.

The [ETF convention check](research/R0-fund-conventions.md) compares issuer reports to existing inputs, with a specific SPY exception and decision implications. [Index adjudication](research/T06-source-review.md) documents the unresolved 50-year quarantine. These are data and methodology checks only.

[Relative evaluation methods](research/PERFORMANCE.md) record institutional standards, attribution limits, library selection and numerical conventions.

[Daily R0 register](research/daily/R0.md) adds fundamental and event-driven implementation constraints, liquidity counterevidence and five decision families.

[Current review](research/daily/CURRENT.md) narrows R0 to observable exposure, documented allocation gaps and cash opportunity cost.

[Blind decision audit](research/BLIND.md) distinguishes data publication, model contamination and independent prospective validation.

[US equity brief](research/US-2026-12-12.md) and [MSCI minimum volatility replication diagnostic](research/USMV-01.md). Dec 12 direct issuer, filing, macro and institutional queries. Reuse the fund methodology. Reject adoption on the historical screen. This focused review remains subject to independent R0 acceptance.

[Discovery v1](research/DISCOVERY-01.md) · industry persistence, reversal risk, monthly ranking and investable ETF restrictions, with [current filings, issuer multiples and a dated EIA counterthesis](research/discovery/2026-12-12.md).
