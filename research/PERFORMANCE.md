# Relative portfolio evaluation · R0 decision register

2026-12-11 UTC, methodology review only. Question — does the intervention improve net wealth relative to a feasible alternative at acceptable risk? No new signal, parameter search, empirical alpha or claim of GIPS compliance.

| Search and primary source | Evidence and decision |
|---|---|
| Asset owner benchmark, valuation and external flow provisions · [GIPS handbook](https://www.gipsstandards.org/standards/gips-standards-for-asset-owners/gips-standards-handbook-for-asset-owners/) §§21.A, 22.A | Adopt ex ante mandate alignment, total return and geometrically linked flow-adjusted valuations. Price-only indices omit income. Standalone guidance, firms page and Nasdaq versions PDF access failed (403). Require verified return series metadata, never silently substitute ETF closes. |
| Institutional attribution · [CFA Institute 2026](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/portfolio-performance-evaluation), [Lu & Kane 2013](https://journal.r-project.org/articles/RJ-2013-025/RJ-2013-025.pdf) | Separate measurement, attribution and appraisal. Brinson allocation/selection/interaction needs consistent group weights and group returns. Reject sector or causal attribution from NAV. Use a matched intervention control and reconcile observed fee contribution plus residual. |
| External flows · [Portfolio Performance](https://help.portfolio-performance.info/en/concepts/performance/time-weighted/), [PyXIRR 0.10.8](https://github.com/Anexen/pyxirr) (Unlicense) | Daily start-in/end-out assumptions can distort large intraday flows. Restrict v1 to exact close flows. Reuse ACT/365F dated IRR, suppress ambiguous sign patterns. Investor timing can reverse a TWR ranking. |
| Active risk · [PerformanceAnalytics](https://github.com/braverock/PerformanceAnalytics/blob/master/R/TrackingError.R) (GPL), [Empyrical Reloaded 0.7.3](https://github.com/stefan-jansen/empyrical-reloaded/blob/main/src/empyrical/stats.py) (Apache 2), [QuantStats](https://github.com/ranaroussi/quantstats/blob/main/quantstats/stats.py) | Adapt sample tracking error, specify arithmetic active numerator to avoid mixing compounded and arithmetic conventions. Reuse Empyrical for linked returns, drawdown, ratios and empirical tail. Explicit cash hurdle and calendar avoid inferred resampling. No source copied. |
| Dependent observations · [arch bootstrap guide](https://arch.readthedocs.io/en/latest/bootstrap/timeseries-bootstraps.html) | Adapt circular blocks to paired daily active returns with fixed seed. Short series, structural breaks and multiple comparisons limit inference. One primary contrast per plan, descriptive secondary metrics. Cross-version searches still require separate multiplicity control. |

These open references define methods, not implementable index licenses, brokerage data access or evidence that a challenger wins. Strategy R0 remains pending independent review.

## Architecture and launch contract

The evaluator consumes immutable observations. Existing execution engines, pilot receipts and negative controls stay frozen. It neither simulates fills nor reads a broker. [Typed contracts](../src/inv/performance/contracts.py) → [providers](../src/inv/performance/providers.py) → [evaluation](../src/inv/performance/evaluation.py) → private Report.

1. Before launch record the complete Plan JSON and its SHA-256 from `plan.digest()` in independent, append-only private storage. Pin code revision, environment locks, source definitions, availability rules, corporate action treatment and approved risk limits alongside it. Version IDs must identify immutable policies and data definitions. A digest alone proves neither time nor authenticity. A revised plan starts a separate experiment.
2. InvestmentProfile specifies the mandate, Nasdaq applicability and a passive risk method fixed from information available at inception. Require its exact method on the passive Book. Independently review its target, inputs and feasibility. Identical labels or equity fractions alone cannot establish a volatility match.
3. PortfolioDataProvider supplies the candidate Book. BenchmarkDataProvider resolves each frozen role/version to a Book or a total-return Index. Require S&P 500 TR, cash or an accrued T-bill wealth index, risk-matched passive and Nasdaq-100 TR when applicable. Include previous AI when a predecessor exists. Yield quotes, price-only indices and reconstruction of missed decisions are invalid. Require source verification outside the evaluator.
4. Keep each simulated version independent. Scale opening wealth to USD 1,000 and cash flows by the same constant. Unscaled actual histories remain private. Never pool scopes, reset a losing path or rank different windows together.

| Level | Primary and matching rules |
|---|---|
| A | Standalone vs a preselected TR market or passive control. Passive and previous-version paths require identical normalized flows. Index MWR projects the candidate flows at the same closes. |
| B | Challenger vs actual IBKR, Robinhood or combined incumbent. Require initial per-asset weights including implied cash and every normalized net external flow to match. |
| C | Core plus intervention vs without AI. Both share the pinned core policy and match the combined opening book and flows. The provider must replay identical non-intervention instructions. An active difference alone cannot prove causation. |

Combine simultaneous actual books **before** scaling with `combined()`. Sum values, costs, gross trades and cash by close, merge common assets and net opposite simultaneous transfers. Reject unequal aggregates when both components are present. Reconcile asynchronous transfers separately before ingestion. Other unmatched incumbent references are descriptive. Their MWR uses their own flows.

## Measurement conventions

- USD long-only v1. Require every XNYS close including early closes, aware timestamps, positive NAV and pre-flow values, cash plus position values reconciled to NAV. HoldingsHistory, CashFlowHistory and NAVHistory cover the same window. Opening NAV includes inception funding. No initial trade or fee. Reject missing marks and intraday flows. No stale forward fills.
- Providers must reconcile dividends and splits before marking actions reconciled. Include accrued dividends once as an asset at entitlement, replace receivables with cash on payment, and adjust units and price together for splits. Never add distributions to total-return levels. Net realized costs once in NAV and itemize included expenses. Report common tax, withholding and FX assumptions. No raw transaction reconstruction here.
- Daily return = (post-flow NAV − signed external close flow) / prior NAV − 1. TWR links daily growth factors. Wealth excludes deposits. MWR solves dated investor cash flows with terminal liquidation, ACT/365F. Report period MWR as (1 + XIRR)^(days/365) − 1. For windows without intermediate flows use the direct growth factor. Suppress annual MWR until the first calendar anniversary. Ambiguous sign patterns or unreliable roots return null.
- Relative excess is the difference in cumulative TWR. Tracking error is sample active volatility times √252. IR uses annualized arithmetic active mean. OLS regresses daily candidate excess over cash on reference excess over cash. Alpha is 252 times intercept. Annualized model coefficients and risk statistics are diagnostics, never realized investor returns. Sharpe and Sortino use synchronized daily cash and 252 sessions. Undefined ratios are null. Drawdown and 5% expected shortfall are signed, with Empyrical averaging the worst floor((n−1)×0.05)+1 days.
- Gross turnover sums traded notional / prior NAV. Exposure averages opening noncash weights. Costs are scaled dollars. Index costs and turnover are unavailable. Link each daily explicit fee-rate difference (reference minus candidate) using earlier candidate and later reference growth. Fee contribution plus residual reconciles to cumulative excess. Implicit spread, market and selection effects remain in residual.
- Primary screen requires minimum length, excess strictly above a nonnegative floor, defined IR meeting its floor, positive lower 95% bound and tracking error, drawdown loss and tail loss within caps. Use 2,048 paired circular bootstrap replicates, seed 0, preregistered block size, annual arithmetic active mean. No default investment limits. A passing screen is descriptive only. **No promotion path.**

## Reproducibility and confidentiality

Python 3.12, from repository root

```sh
python -m pip install -c research.lock -c performance.lock -e '.[dev,performance]'
python -m pytest -q tests/test_performance.py
python tests/private_runtime_check.py
```

The last command is local only. It creates disposable synthetic data outside Git and checks replay, altered digest, permissions, links and schema errors. Public CI runs synthetic tests only for this module. The [fixtures](../tests/test_performance.py) use tiny artificial limits solely to exercise branches.

Private runtime pattern after independent registration

```python
from inv.performance.contracts import Plan
from inv.performance.providers import private_snapshot
from inv.performance.evaluation import evaluate

plan = Plan.model_validate_json(trusted_plan_bytes)
bundle = private_snapshot(absolute_path, trusted_bundle_sha256)
report = evaluate(plan, registered_plan_digest, bundle, bundle, receipts=trusted_verifier)
```

Use a trusted POSIX host, an owner-only 0700 directory outside Git and a 0400 or 0600 single-link regular Bundle JSON. No symlinks. Keep plans, pins, provider data, exception details and reports private. No CI, uploads, account identifiers or credentials. OS file guards and SHA-256 do not provide encryption, backup or protection from a compromised runtime.

Historical replay uses historical simulations. Actual investor reports are level A and never qualify, with a historical passive counterfactual labeled separately. B/C measure simulated interventions against explicitly tagged actual references. A forward report requires an independent ReceiptVerifier to authenticate registration before the first open and bind all decision receipts and resulting books to the evidence digest. Each decision must freeze after or at close and be accepted before next open. A synthetic verifier only tests this interface. No authenticated adapter for these new cohorts is connected. Never relabel the legacy pilot or backfill. No verified new forward or investor results.


### Independent return check · 2026-12-12 UTC

[GIPS Asset Owners Handbook §22.A.9](https://www.gipsstandards.org/standards/gips-standards-for-asset-owners/gips-standards-handbook-for-asset-owners/) gives a dated synthetic example. Scale by 1/1,000. An opening 1,000 on September 1, 2020, 75 contributed on September 10 and terminal 1,100 on September 30 produce a raw annualized XIRR of 34.411035% but a 29-day return of 2.377476%. Reproduced the published 2.38% after rounding. A separate two-year case with a midpoint contribution verifies 21% period and 10% annual MWR. These are arithmetic controls only.

### Low-cost review loop
Use the existing evaluator and [daily command](daily/README.md). Each new report includes the eight individual checks behind criteria_met. Archived reports may omit them. Daily feedback shows net TWR difference, linked fee contribution and unexplained residual in percentage points. A negative spread can coexist with PENDING sample and confidence checks. UNDEFINED IR means insufficient active variation. Actual investor results are EXCLUDED from eligibility. A PASS permits human review only.

Weekly on demand, inspect missing observations and receipt failures first. Quarantine integrity errors. Review observed risk breaches even during warmup. Defer inference for immature horizons. Compare mature decisions with the locked control including abstentions. Do not attribute the residual to model skill. Monthly, consider a new preregistration only for a documented hypothesis. Preserve the old version. See [worked historical example](../EXP003.md#historical-feedback).

## Closed tactical cycles vs IBKR

Use [Backtrader Trade](https://www.backtrader.com/docu/trade/) semantics. One USD 1,000 sleeve, one version and one instrument. Begin flat. BUY increases a long. SELL reduces it. SHORT requires explicit enablement and available borrow. COVER reduces a short. Never cross zero in one action. Only a return to zero completes the cycle. Preserve partial exits and open risk. Include flat WAIT and HOLD observations. No inference from a single win.

For a private, offline diagnostic call `inv.performance.cycles.private_review(absolute_path, trusted_sha256)`. Use the existing owner-only exporter restrictions. Obtain the exact JSON contract from `ReviewInput.model_json_schema()`. Use an immutable Tape with consecutive XNYS closes, previous-close to pre-open decision timestamps, positive execution prices, nonnegative filled units and explicit USD costs. Supply reconciled split-consistent units and prices without dividend adjustment. Credit distributions to prior signed units and provide explicit daily borrow cost for every short holding interval. No assumed borrow, collateral reuse, margin calls or intraday stops. Idle cash earns zero here. Insufficient entry capital or nonpositive NAV blocks the review.

Bind the aggregate authorized IBKR actual Book by version and identical dates. Compound its flow-adjusted returns **after** the entry close through the exit close. Score net cycle P&L over the entire capital available immediately before entry, including idle cash and both fill costs. A tie or worse is NOT_AHEAD. Missing benchmark gives NO_IBKR. A mismatched book is rejected. IBKR is the primary opportunity-cost hurdle for these cycles. A recurring passive contribution plan needs its own instrument, dates and matched deposits. It cannot be inferred from IBKR results.

The report is offline only. Declared timestamps do not authenticate decisions. Signed positions remain separate from the long-only daily exporter and the receipt-gated pilot. Reconcile the whole strategy including open drawdown, inactive periods and risk before drawing conclusions from closed trades.
