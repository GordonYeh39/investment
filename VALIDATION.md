# On-demand evidence protocol

## Two separate timelines

* Historical runs read market snapshots. They can reconstruct signals and trades on every date but have no write path to the prospective ledger. The original EXP-001 and EXP-002 modules remain frozen for regression and recovery. Every earlier paper field is classified as a reconstruction. Do not combine it with the new series.
* A phone-triggered Actions run after the latest XNYS close validates that day's data, records UTC, source hashes, normalized history hash, code version, decision, next session and opening deadline. Both books start in cash with $1,000 each. A decision becomes eligible only when committed and the initiating workflow completes successfully before the next open. No same-run fills. A green job may mean waiting, not an observation.
* The next separate run after the target close checks the prior file's commit parent, author email, originating workflow ID and attempt, branch, SHA, timestamps, source history and logic version. GitHub Actions and trusted branch writers are the trust boundary. Protect branch history. This is an audit trail without cryptographic attestation. Missing receipts or changed prices block evaluation. Never edit a decision to recover.
* A missed entry expires. A skipped interval with a position stops processing for review. Restart under a new cohort ID if continuity is lost. A missed run never creates a reconstructed fill. Runs during market hours and repeats cannot add a second mark. Require every trading day for continuous evidence. Full-history downloads and strict checks favor abstention over coverage.

## Shared model and external check

The active simulator and prospective path both use inv.kernel.signals, Book.decision, Book.settle and Book.nav. They consume the same validated SPY reinvestment series and SPX/VIX inputs from inv.history. At a signal close SPX must be at least 10% below its inclusive 75-session high and VIX above 30. Enter next close, exit 5 or 20 intervals after entry, and ignore entries while invested. Holdings are fractional, unleveraged and marked net of modeled liquidation cost. Impact, taxes, funding and actual broker fills are unknown.

The [Backtrader reference](https://www.backtrader.com/docu/cerebro/cheat-on-open/cheat-on-open/) uses its own simulated broker and [percentage commission](https://www.backtrader.com/docu/commission-schemes/commission-schemes/). Synthetic OHLC fields equal the execution close. Only sizing uses the new bar's price. The entry predicate is independently computed from the preceding 75 rows. A 1e-12 cash reserve avoids rounding rejections. No broker integration is loaded. Ordered fill indices and sides must agree exactly. Daily liquidation values must agree within $0.000001. This checks accounting, not source accuracy. The frozen older simulator must separately reproduce its original result and agree on ending cents and fill counts.

[State Street's SPY page](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-sp-500-etf-trust-spy) displayed the December 10, 2026 30-day median spread as 0.00% after rounding. That does not establish zero execution cost or historical spreads. We retain the earlier conservative 10 bp per side (2 spread allowance plus 8 slippage) and stress alternative costs. No empirical historical calibration is claimed.

## Chronological evidence

[Full results](evidence/validation-2026-12-10.json) cover 6,776 actual sessions. The [legacy input manifest](evidence/spy-2026-12-10.json) identifies the exact snapshot. Backtrader matched 192 and 75 fills respectively across 6,701 marks per strategy. Maximum absolute daily error was below $0.000001.

Use only 2000–2019 to fix each control's daily equity weight from the fraction of closes invested. Restart at $1,000 with trailing signals available on the first 2020 session. Evaluate through December 10, 2026. Charge turnover and liquidation costs on each constant-weight mix. The separately reported realized exposure mix uses test exposure in hindsight and serves only as a diagnostic. Cash earns zero, so Sharpe also uses zero. No thresholds or horizons were selected on the test segment.

| Test portfolio | Ending USD | Maximum drawdown | Sharpe |
|---|---:|---:|---:|
| Cash | 1,000.00 | 0% | undefined |
| Buy and hold | 2,378.22 | 33.70% | 0.72 |
| Five sessions | 1,202.95 | 26.51% | 0.28 |
| Twenty sessions | 1,119.39 | 28.30% | 0.19 |

Training-weight mixes ended at $1,075.10 and $1,121.24. Both had higher Sharpe ratios than their paired strategies. Monthly executed entries averaged 0.274 and 0.107 across 84 months including the partial last month. These measure executable entries under the holding rules, not every flagged day. The research objective remains 2–3 tactical opportunities per month. Never require a trade or fit thresholds to that count.

The split is out of sample for control estimation only. Prior research already examined the test years. Following [Bailey et al., The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf), treat the entire exercise as exploratory. Only future observations can supply new prospective evidence.

## Storage and failures

The mode-0600 archive in ignored .research/history survived a workspace restart. Restoring into a separate empty directory with a new Python environment reproduced the report byte for byte offline. This verifies local persistence and independent environment replay on the same host. The archive is neither encrypted by this code nor sent to remote storage. Keep an authorized private backup for machine loss. Public CI performs fresh retrieval only. Its temporary snapshots expire with the worker. A public hash cannot restore a revised source.

December 11 data failed local validation on incomplete Cboe coverage. The [hosted attempt](https://github.com/GordonYeh39/investment/actions/runs/48885482284) recorded a stale FRED cutoff and stopped before creating any book or signal. Retry only while the next session is still unopened. Synthetic parity tests cover complete observations and gap handling. No genuine prospective performance is claimed.

[Independent GitHub runner audit](https://github.com/GordonYeh39/investment/actions/runs/48885727542) fetched all five series on a separate machine, reproduced the normalized history and the legacy result, replayed from its ephemeral snapshot and passed the Backtrader and control comparison. The original ZIP stayed private. This is independent acquisition plus replay, not a transfer of private snapshot bytes.

## Relative evaluation overlay

Apply [the comparison protocol](research/PERFORMANCE.md) to new evaluations. Preserve original ledgers. Record each source scope and digest privately. Use the primary contrast and risk caps frozen at launch. No screen can authorize promotion. Actual investor outcomes, historical simulations and receipt-backed prospective evidence each retain separate provenance.
