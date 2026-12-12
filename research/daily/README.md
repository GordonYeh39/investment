# Daily Investment Pipeline v1
For current decisions use the [single-snapshot workflow](CURRENT.md). The joint study below is the archived integration fixture.


Python 3.12 from the repository root. Once per environment install with `python -m pip install -c research.lock -c performance.lock -e '.[dev,performance]'`.

```sh
python -m inv.daily --synthetic
```

No network or private account required. On a phone open the development branch Actions baseline **Summary** for the synthetic review. A normal development push runs the fixture. The existing manual research dispatch is separate and can attempt an observation. No schedules.

## Run contract

One immutable directory under `.research/daily/synthetic/<run_id>/` contains five typed JSON records plus a mobile view in summary.md. Each has schema_version daily-v1, mode, as_of and the same run_id. Identity binds observation time, source bytes, plan pins, study, registry, prior ledger, implementation files, validation stage and evaluation digests. Repeat the identical frozen inputs in the locked environment to verify bytes. Never overwrite a conflict. BLOCKED exits 2, with empty new decisions, ledger and results and a sanitized reason. Keep the last successful ledger. A completed review can still show underperformance.

| Record and schema | Required interpretation |
|---|---|
| [InvestmentPlan](InvestmentPlan.schema.json) | One next-close intent per version, USD change, entry and exit conditions, evidence, alternative and exposure. Current R0 permits only HOLD or WAIT. BLOCKED produces no intent. |
| [Ledger](Ledger.schema.json) | Independent USD 1,000 paper books with cash, positions, costs, NAV, frozen decisions and matched modeled fills. The last decision is pending. |
| [PerformanceReport](PerformanceReport.schema.json) | Frozen A market, B primary incumbent and C combined intervention comparisons. All secondary benchmarks retained. A positive return may underperform. REVIEW never authorizes promotion. |
| [Registry](Registry.schema.json) | [Current definitions](../../src/inv/daily/registry.json), disposition and validation. Resolve evidence labels against [R0](R0.md) and the repository studies. Only comparator policies are eligible. |
| [Feedback](Feedback.schema.json) | Current intent digests, prior outcomes, fee attribution, unmet inputs, failure stage and corrective action. Keep failed attempts and investigate the first divergent input. |

[Exporter specification](EXPORTER.md) · [Measurement methods](../PERFORMANCE.md) · [Synthetic source](../../src/inv/daily/synthetic.json). Regenerate JSON schemas with `python research/daily/schemas.py`. Run `python -m pytest -q`. Run `python tests/private_runtime_check.py` separately on an isolated POSIX host outside CI.

## Evidence boundaries

The offline fixture replays four illustrative initial allocations through inv.core.trade using a modeled TR proxy plus cash, 10 bp per traded dollar, and hold thereafter. Candidate, passive and no-intervention target 60%, previous version 40%. This intentionally tests a tie and profitable underperformance over four returns. The fictitious incumbent books are provider fixtures. No actual trade, alpha finding, strategy approval or forward observation follows.

The private workflow consumes an already marked simulation from a trusted engine. It checks each new mark against the prior ledger, decision timestamps, exact prior prefix, fills and costs before appending a next intent. At most one aggregate asset fill per book per close in v1. No ad hoc reconstruction, same-run settlement or automatic first forward launch. ReceiptVerifier must independently authenticate the plan and evidence, and verify_prior must authenticate the full previous ledger and every pre-open decision. Pre-register the sequence of daily evaluation windows. Missing receipts stop the update. Legacy pilot and archives are untouched. The private host must serialize runs per session and reuse the accepted run on duplicate requests. There is no hosted private store.

Daily after validated close, inspect status, NAV and primary gaps. Weekly inspect missed observations, paired outcomes, research revisions and root causes. Monthly compare the frozen horizons, drawdowns, costs, uncertainty and opportunity counts. For material events review publication time, issuer revisions and portfolio exposure before any change. These are manual reviews. Two to three monthly opportunities remain descriptive. Never re-freeze an existing decision after new information.

## Verification record · 2026-12-12 UTC

- Base 1eb1678 passed 98 tests. [Hosted c35823e](https://github.com/GordonYeh39/investment/actions/runs/48928066377) passed 113 and generated the synthetic review. An adverse test then demonstrated an asset substitution could pass when only the decision digest, side, time, cost and amount were checked. BUY/SELL now require a nonempty asset and positive USD ceiling. The modeled fill must match that asset. No-op intents have zero size and null asset.
- Corrected local run `115d8d099c107fe655ebc86e18baa4e9af74ccf2a24ed7c854845420de4d0ca6`, 114 tests passed. Two invocations produced identical summaries and verified existing artifact bytes. [Input and plan digests](../../src/inv/daily/pins.json). 2024-11-25 to 2024-12-02 includes Thanksgiving and an early close. Candidate +0.571% vs S&P role +1.500%, IBKR role +1.000%, no-AI +0.571%. The screen did not pass. All are invented fixture values for regression.
- Isolated synthetic private file transport, repeated in-memory evaluation with fixed clock and permission rejection passed. Live exporter, licensing, signed receipts, private storage and actual outcomes remain outside this verification.

### Reading one session of feedback

Each new performance result includes `latest`. It links the candidate decision at the preceding target close to the following close, including HOLD and WAIT. The decision at the ending close is identified by `pending_digest`. It has no subsequent mark yet. Older reports can omit this field group.

Read `excess` as candidate net return less the primary benchmark return over that interval. Both use the existing close cash-flow convention. Entry fees at the starting close are already reflected in starting wealth. Costs at the ending close reduce ending wealth. The gap describes portfolio experience, not the isolated effect of one trade. Use full-period TWR and the frozen checks for evaluation. Never sum daily gaps into TWR or relabel history as forward.

In the synthetic example, Friday Nov 29 HOLD through Monday Dec 2 trails the market by 0.186 percentage points. The four-session gap is −0.929 points. These observations share an endpoint and are not independent trials.
