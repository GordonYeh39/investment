# Current portfolio review · 2026-12-12 UTC

A point-in-time snapshot supports concentration and liquidity research. A return, attribution or timing claim needs separate evidence. The daily question is whether a known risk or opportunity merits action after costs, liquidity needs and existing exposure.

## Minimum R0 decision

- **Reuse** [FINRA concentration guidance](https://www.finra.org/investors/insights/concentration-risk). Rank direct positions by NAV weight and report single-line sensitivity. ETF names are not underlying issuer exposures. Inspect overlap before adding similar exposure. No universal concentration threshold.
- **Adapt** [Vanguard rebalancing](https://investor.vanguard.com/investor-resources-education/portfolio-management/rebalancing-your-portfolio). Direct new flows to documented underweights before considering taxable sales. Assess drift only against owner targets. No invented strategic mix.
- **Reuse** [Treasury daily bill rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) for a cash opportunity screen. Compare the 13-week coupon-equivalent yield to a verified marginal cash rate for the same period. Allow for costs, maturity and liquidity. [IBKR cash conventions](https://www.interactivebrokers.com/en/accounts/fees/pricing-interest-rates.php) depend on balance, segment and NAV. Do not assign the headline rate to all cash. Annualized reference yield is neither a realized return nor a firm execution price.
- **Defer** trend, volatility timing, stock selection and earnings signals per [prior review](R0.md). No new search, parameter choice or investment approval. Revisit only with an investable exposure match, timely event or price inputs and independent review.

On 2026-12-12 UTC Treasury XML for Dec 11 reported 4.26% discount and 4.36% coupon equivalent. FRED DTB3 ended Dec 10 at 4.25% discount. Do not compare unlike dates or rate conventions. Regular-session equity bar endpoints differed from last trades while official closes were a session behind. No cross-source close substitution. These are public input checks, never performance evidence.

## Minimal private input

In the locked Python 3.12 environment run `python -m inv.daily.current /absolute/private/today.json` after the latest XNYS close and before next open. Use a different name per observation. Owner-only 0700 directory outside Git, regular 0600 or 0400 file, no links or CI. The command requests only public Treasury XML for the session year. The private report is a new 0600 sibling ending in .review.md. No account details go to stdout. Keep both files private.

Use one current USD snapshot per scope. [Current](../../src/inv/daily/current.py) requires only these JSON fields.

| Field | Meaning |
|---|---|
| observed | Timezone-aware ISO timestamp when current broker values were read. Never timestamp a stale statement as fresh. |
| currency | USD |
| nav | Positive broker net liquidation value |
| cash | Signed reported cash, excluding margin buying power |
| holdings | Array of unique asset labels and positive USD market values, each object with asset and value. Empty for cash only. No shorts or derivatives. |
| reserve, marginal_cash_pct | Optional liquidity floor in USD and verified marginal annual interest rate in percentage points. Unknown means no sizing. |

Use a trusted read-only export. Do not supply credentials, account IDs, transactions or prices relabeled as settled marks. Reconcile positions and cash to NAV. Keep unresolved differences visible and exclude the snapshot from return calculations. This indicative review intentionally permits a WAIT plan with a partial market feed or missing historical data. No automatic sale or investment follows. The private host controls retention.

## Independent feedback

Use [run_cohort](../../src/inv/daily/pipeline.py) once per frozen experiment, supplying its Plan, separately trusted plan digest, own tuple of Paper books and only the Index and actual Book references named by that plan. A requires no incumbent, B needs its chosen incumbent, C needs combined plus the no-intervention paper arm. In all cases include the passive book, cash and total-return market references plus the applicable Nasdaq and prior version. Use separate version IDs, opening states, $1,000 books, authenticated prior ledgers and receipt chains. A missing input blocks that cohort only. No requirement for different portfolios to share a starting allocation.

Each call returns its own Result and Ledger. Historical runs do not add future intents. Forward calls accept one already modeled, authenticated increment during its decision window and append a pending HOLD or WAIT. The existing [pilot](../../FORWARD-003.md) remains separate. Authenticating receipts, supplying eligible simulated marks and keeping private history are responsibilities of the trusted host. Neither the point-in-time input nor a missing observation can initialize a retrospective forward track. The earlier joint study is retained only for compatibility.
