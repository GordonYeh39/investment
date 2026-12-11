> Archived experiment. All index cohort and paper fields below are retrospective. See [current protocol](VALIDATION.md).

# Research architecture and evidence

## EXP-001 · event study

The baseline [failed](https://github.com/GordonYeh39/investment/actions/runs/48880005168) in the network probe with httpx.ConnectTimeout. The 41 baseline tests passed locally. A separate calendar defect rejected holiday boundaries because the requested start could precede the first session. Using the constructed calendar's sessions fixes it. SPY adjustment semantics remain unresolved. Keep this optional exploratory path separate.

```bash
python -m inv.event_data exp001 --start 2010-01-01 --end 2025-12-31
python -m inv.event_study exp001/aligned.csv exp001/result.json
```

Use a fresh directory. Never publish the downloads. During provider checks Yahoo returned a rate limit and Cboe returned HTML on one request. A direct Cboe sample also succeeded. These endpoints are unsuitable as required offline test dependencies.

## EXP-002 · fixed daily rules

[SP500](https://fred.stlouisfed.org/series/SP500) and [VIXCLS](https://fred.stlouisfed.org/series/VIXCLS) from FRED both passed a coverage check from 2017. VIX includes some equity holidays, so project it onto XNYS dates. The experiment starts January 2, 2020 and stops at the last session before today's New York date to avoid partial bars. HTTPX and Tenacity bound retries. Pandas and exchange_calendars validate unique dates and finite positive prices for every expected close. Missing sessions fail the run. No interpolation. FRED's rolling SP500 window will eventually drop the start date. Preserve private snapshots for long-term replay.

The small state machine in inv.experiment uses the baseline 75-session inclusive high. A close at least 10% below that high with VIX above 30 signals entry at the next session's close. Invest all cash fractionally and exit five (v1) or twenty (v2) close-to-close intervals later. Ignore signals while invested. No leverage, taxes, interest or dividends. The matched benchmark buys on the first eligible valuation date. Both models assume zero commission plus 2 bp half-spread and 8 bp slippage per side. These are illustrative friction assumptions, not measured fills. Open positions are marked net of exit costs. The index is a price-only proxy and cannot itself be purchased. The study uses current historical observations and assumes signals available before the next close. It does not reconstruct publication vintages.

[First hosted run](https://github.com/GordonYeh39/investment/actions/runs/48882033217) matched local source hashes and trajectories through December 10, 2026. Across 1,670 valuation sessions v1 ended at $1,265.84 (34 fills, 6.41% maximum drawdown), v2 at $1,285.72 (15 fills, 9.36% drawdown), and buy-and-hold at $2,569.83. Both underperformed. This is exploratory in-sample evidence only.

## Registry and recovery

Each version starts with $1,000 on its first successful registration date. No historical profit transfers. Only subsequent session closes count. Runs are on demand. Missed days are simulated on the next invocation from available history. The original anchor and a hash of all validated prior input guard against accidental resets and revisions. Recomputing from inception reconstructs open positions, prevents duplicate fills and checks the previous paper trajectory. A second pass compares the entire result including daily NAV and fill hashes. Successful primary records are checkpoints. Replay records never advance them.

JSON records include UTC, Git commit, engine and source SHA-256 hashes. Local snapshots use content-addressed files under .research/raw. Records are atomically renamed. Hosted workers are ephemeral and publish only public simulation metadata. A fresh checkout can refetch and verify the normalized slice while available. For byte-level recovery retain the private cache and use the recorded code revision and dependency constraints. Keep the frozen module unchanged for these cohorts. Introduce a separately named module and new version IDs for changed logic.

- For network or stale data failures, inspect the failed stage and Actions log. Retry from the latest branch after publication. A failed acquisition cannot advance a portfolio.
- For replay failures, suspend updates and compare the cached hashes and engine with the original record. Restore a corrupt local cache from a trusted copy. Investigate source revisions before starting a new version. Never overwrite historical evidence.
- Actions serializes research jobs. A concurrent branch update can reject the evidence push. Check the branch and run again on its latest commit. Never force push. For interrupted jobs without a registry commit, Actions logs are the remaining evidence.
- Tests cover signal lag, transaction arithmetic, different exits, corruption, missing sessions, revision detection, open-position recovery and recorded replay equality. Hosted runs require no broker secrets or paid data subscription.

[Second hosted run](https://github.com/GordonYeh39/investment/actions/runs/48882420302) passed the 50-test suite, resumed both cohorts and verified identical trajectories and unchanged cash on the same cutoff. No forward session had elapsed.
