# ECON-01 • cost-first comparison lock, 12 Dec 2026 UTC

Before scoring. The champion candidate is low-maintenance broad US total return. An active alternative needs roughly five **percentage points per year after incremental costs** at comparable risk to matter to the owner. No leverage, target optimization or automatic promotion. Already-viewed history is exploratory.

## Largest company hypothesis

Does concentration in current US leaders improve geometric return against total US and S&P 500 TR enough to offset single-name and sector risk? Register separate top 1, 3, 10 equal-dollar studies. Freeze a US-domiciled NYSE/Nasdaq/NYSE American primary common-equity universe including REITs, excluding funds, ADRs, preferreds, OTC and partnerships. Use membership on the observation date. No screen by today's survivors. Group by issuer, sum class-specific unadjusted closing price × contemporaneous outstanding shares (full cap, not float). Use class filings and acceptance timestamps actually captured before cutoff. Adjust shares for intervening capital actions only once. Map economically equivalent unlisted classes at disclosed conversion ratios. Require manual reconciliation for other unpriced classes. Choose the most liquid listed class by trailing 20-session median dollar volume. Tie break on stable issuer ID.

Annual reference last May session, rebuild after June's third Friday, freeze before next XNYS open using only verified May information. Reinvest cash distributions, track splits, mergers and delisting proceeds. Drop disappeared names to bills until next review. Missing consideration, identity or rankings blocks the affected cohort. Sell reductions first, buy from settled cash at the following eligible close. 10 bp each side, stress 25. Single-name mandate deliberately exceeds portfolio stock limits for top 1 and 3. Isolated observation only pending explicit independent risk review. No exception for an existing arm. Record issuer weight, sector exposure and drawdown. Public rankings are discovery snapshots only. No historical leader simulation until point-in-time data clears this gate.

## Low-maintenance comparison

Use calendar 2018 as common warm-up. Fund each arm independently with $1,000 at 2018-12-31 close, through 2026-12-11. No external flows. Monthly signals use prior completed month end, execute next session close. Trading friction 10 bp per side, repeat at 25 bp. Bills use the existing lagged DTB3 proxy. No tuned parameters or survivor substitution.

- L0 VTI primary, SPY, QQQ (investable Nasdaq proxy), frictionless S&P 500 TR, bills, monthly 60% SPY / 40% IEF. Actual matched DCA requires the same dated contributions on both sides. No assumed private cash flows.
- L1 SPY trend versus its trailing 10 month-end average, based on [Faber](https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf). Use cumulative reinvested prices, hold SPY above, bills below, retain on equality. Also buy and hold MTUM, QUAL and IWD as published factor implementations.
- L2 equal thirds MTUM / QUAL / IWD, finite shared capital, annual January rebalance. No switching between ex-post winners.
- Compare annual compound return gap, paired uncertainty, drawdown, volatility, beta, tail risk, utilization, turnover and expenses. Lower-risk trend is defensive. No return-only rejection. No statistical release from this sample. L3 and L4 remain independent challengers under the same future clock.

## Review after the lock at a7894f6

Keep passive exposure as the default. QQQ led this sample, beating VTI by 5.15 percentage points of CAGR but the index by 4.56. Annual volatility rose from 19.74% for VTI to 24.23%, with market beta 1.16. Even the unadjusted interval for the **arithmetic** annual mean advantage over VTI spans zero and five points. No comparable-risk superiority established. Trend reduced drawdown at substantial opportunity cost. MTUM lagged despite high risk. Retain the factor controls, prior [sector](DISCOVERY-01.md) and [low volatility](USMV-01.md) results without retuning.

### Historical only • 1,998 intervals, no investor flows

USD net NAV from $1,000. Returns, volatility, worst drawdown, annual gross traded dollars / NAV and maximum instrument weight in percent. Gap in CAGR points against VTI. Fees in dollars including proxy friction. Sharpe over bills. Weight measures fund concentration, underlying issuer concentration unavailable.

|Arm|NAV|Net %|CAGR|Gap|Vol|DD|Sharpe|Turnover|Peak|Fees|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|VTI|3058.78|205.88|15.11|+0.00|19.74|-35.00|0.67|12.57|100.00|1.00|
|SPY|3158.25|215.83|15.57|+0.46|19.33|-33.70|0.70|12.57|100.00|1.00|
|QQQ|4331.73|333.17|20.26|+5.15|24.23|-35.12|0.77|12.57|100.00|1.00|
|MTUM|2798.89|179.89|13.83|-1.28|23.94|-34.08|0.54|12.57|100.00|1.00|
|QUAL|3035.55|203.56|15.00|-0.11|19.44|-34.06|0.67|12.57|100.00|1.00|
|IWD|2621.89|162.19|12.90|-2.21|18.48|-38.51|0.60|12.57|100.00|1.00|
|SP500TR|3187.18|218.72|15.71|+0.60|19.47|-33.79|0.70|0.00|100.00|0.00|
|bills|1252.64|25.26|2.88|-12.23|0.18|-0.00|–|0.00|0.00|0.00|
|trend|1880.07|88.01|8.27|-6.84|13.05|-26.50|0.46|213.85|100.00|23.38|
|balanced|2113.62|111.36|9.88|-5.23|11.49|-21.21|0.63|35.43|64.09|3.72|
|factor|2861.88|186.19|14.15|-0.96|19.32|-35.46|0.64|17.45|38.55|1.70|

[Aggregate results](ECON-01.json) include stressed wealth, daily expected shortfall, exposure, descriptive fund-spread loadings and comparisons against VTI, index, MTUM and trend. Paired circular 21-session blocks, 2,048 resamples, 95% intervals on 252 × daily mean difference. Shared exposures, overlapping histories, multiple comparisons and repeated inspection preclude confirmatory claims. Reserve a new window with fixed review dates and multiplicity adjustment before any release assessment. Test above zero separately from above five points.

Reproduce from authorized private caches with `python research/econ_01.py`. Yahoo daily chart JSON (2018-01-02 through 2026-12-11 with actions) under `.research/disc/{SPY,IEF,MTUM,QUAL,IWD}` and `.research/econ/{VTI,QQQ,SP500TR}` (last symbol ^SP500TR), FRED [DTB3](https://fred.stlouisfed.org/series/DTB3) CSV under `.research/agent1/DTB3`. Compare panel SHA before comparing outputs. Vendor revisions possible. [XNDX](https://indexes.nasdaqomx.com/Index/Overview/XNDX) feed returned one observation. QQQ is a fund proxy only. Frictionless index earns first interval, investable controls earn bills until first modeled close. Kernel rebalances use simultaneous netting, a historical approximation distinct from prospective settled cash. No terminal liquidation or taxes. Published [momentum](https://www.ishares.com/us/products/251614/ishares-msci-usa-momentum-factor-etf) and [quality](https://www.ishares.com/us/products/256101/ishares-msci-usa-quality-factor-etf) reduce implementation burden. [Cross-asset trend evidence](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) cannot establish a single US timing premium.

### Leadership evidence and limits

- [Dimensional](https://www.dimensional.com/us-en/insights/large-and-in-charge-giant-firms-atop-market-is-nothing-new) found only 0.7 points annualized excess over the next three years for entrants into the US top ten in its 1927–2019 analysis, with underperformance over five and ten. Entry cohorts answer a different question from continuously owning the largest firm.
- [S&P methodology](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-us-indices.pdf) supports May reference and June review. Its [Top 10](https://www.spglobal.com/spdji/en/indices/equity/sp-500-top-10-index/) uses a restricted parent, float adjustment and incumbent buffer. Pre-launch backcalculation cannot verify our equal-weight portfolios.
- [French size portfolios](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_port_form_sz.html) lack named leaders. [QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/universes/equity/fundamental-universes) demonstrates selection, code alone supplies no vintage history. No verified [CRSP](https://www.crsp.org/research/crsp-us-stock-databases/) entitlement or independent historical snapshots covering issuer mapping, publication dates, membership and delistings. **No Top 1/3/10 backtest.**
- Dec 12 discovery archive started with 11 candidates each from [CompaniesMarketCap](https://companiesmarketcap.com/usa/largest-companies-in-the-usa-by-market-cap/) and [Stock Analysis](https://stockanalysis.com/list/biggest-companies/). Both put Apple first. [SEC](https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json) Oct 23 shares filed Nov 3 times Dec 11 close gives about $4.92T, a stale-share cross-check. Microsoft and Alphabet swap second and third across screens using different Alphabet classes. Same provisional top-three membership, unresolved class reconciliation and source timestamps. Archive observations, never treat the screens as verified rankings.
- Secondary feasibility only. One January SPY call and put observation each exceeded the paper budget at standard contract size and ask. No validated multi-leg fills or continuous quotes. Delayed chain probe denied (403). [Borrow](https://www.interactivebrokers.com/en/trading/short-securities-availability.php), financing and margin histories missing. Keep hedges, options and shorts blocked.

### One-call runtime gate • 2026-12-12 UTC

14:44:22.892593–14:44:23.381714, Codex CLI 0.172.0-alpha.2, authenticated ChatGPT. [App Server](https://learn.chatgpt.com/docs/app-server) complete model/list including hidden returned Astra variants gpt-6.2-astra and gpt-6-astra only, low through ultra (low, medium, high, xhigh, max, ultra). Plan unknown, rateLimits/read failed −32603. [Noninteractive CLI](https://learn.chatgpt.com/docs/non-interactive-mode) and [SDK](https://learn.chatgpt.com/docs/codex-sdk) support unattended workflows subject to [auth](https://learn.chatgpt.com/docs/auth) and [plan limits](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan). No verified included quota, overage terms or approved model on this path.

[API model card](https://developers.openai.com/api/docs/models/gpt-6.3-astra) lists gpt-6.3-astra with 1,050,000 context, 922,000 input, 128,000 output. Fixed efforts low through max. Omit effort for persistent reasoning, never send persistent as a fixed effort or infer that omission proves the mode. No configured project key, verified API entitlement or spending permission. Need a supported included runtime attesting exact model and mode with verified allowance, or separately approved capped API access and mode verification. No downgrade. Private diagnostic AI-v1 prompt, policy and packet hashes preserved. Zero inference calls, no request, output, validation, usage, cost receipt or prospective decision.

Standard API per million tokens $8 input, $0.40 cached, $40 output ($16/$0.80/$60 above 272k input). Illustrative 20k uncached plus 2k billed output, excluding writes, tools and retries, costs $0.24 or $60.48 for 252 calls. At five points gross advantage that alone requires $1,209.60 active capital to break even. Adding 15 incremental minutes/week at $50/h raises it to $14,209.60. On $1,000, break-even gaps are 6.048 and 71.048 points. Deterministic execution requires zero model calls. No new services purchased. Actual incremental labor, setup, subscription allocations and shared compute are unmetered. Record these separately per period in [Operations](../src/inv/daily/economics.py). JSON zero cost differences are scenarios of shared expenses, with extra labor charged only to the challenger. Avoid deducting NAV costs twice.

### On demand • private host only

Use [PIT](POINT-IN-TIME.md) root and [life-v1](LIFECYCLE.md) receipts. Dec 14 start 08:40 ET (13:40 UTC), finish packet before 09:00, accept decisions before 09:30. No timer.

```bash
python -m inv.ingest.point collect "$ROOT"
# Set PACKET and PIN from the trusted freeze. These two independent probes never authorize orders.
python research/leadership.py "$ROOT"
python research/runtime_check.py "$ROOT" "$PACKET" "$PIN"
# Only for registered arms, once per symbol with its own verified prior Book
python -m inv.daily.controls "$ROOT" "$PACKET" "$PIN" "$SYMBOL" "$PRIOR"
# Independently after official close + publication delay, normally 16:15 ET
python -m inv.ingest.point outcome "$ROOT"
python -m inv.daily.archive "$ROOT" --experiment ECON-01
```

Register life-v1-hold-SPY and life-v1-hold-MTUM first, QUAL and IWD secondary. Each starts with $1,000 at a synchronized funding close, buys once next session at modeled close subject to fees and available cash, then holds indefinitely with explicit zero-order batches. Suspend on closure or mandate change. Compare index, bills, balanced and risk-matched paths from funding. VTI and QQQ remain historical outside the locked universe. No registration yet. Dec 14 funding at earliest implies Dec 15 first purchase at earliest. Independent acceptance of the batch digest is required. Never retry a missed entry as original. Log gaps and blocked attempts privately. Use observed.settle_lifecycle with pinned outcomes and independent trust, publish daily marks even on inactive days. Check portfolio, cycles and matured predictions separately. Archive by session, download and hash-check each Drive copy. Experiment filter covers tagged records, use date queries for shared inputs and policy filter for batches.
