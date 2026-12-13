# Unified investment lifecycle v1

Applies to new `life-v1-*` policy IDs. Replaces only the single-instruction convention of [AI v1](AI-PORTFOLIO-1.md) and the associated receipt count in [Paper v2](PAPER-V2.md). Original studies and the one-order reader remain reproducible. No policy approved or funded here.

## Four clocks

- **Session** is an XNYS date, storage key and valuation point. Always [collect](POINT-IN-TIME.md) and observe the close. Missing valuation blocks that prefix. Preserve the failed observation and last valid mark. No carried price. An empty day with valid data still earns income and has NAV. A missing decision is not a deliberate HOLD.
- **Events** have independent timestamps. Link a batch to a packet by SHA-256. Record first discovery at the initial batch freeze and each new forecast at its own freeze. Archive before open and independently verify receipt. Sort by freeze and digest, then instruction order. Zero or more batches and zero or more instructions. Every eligible fill models the target close, even if several instruments trade. There is no intraday execution.
- **Investment** spans a thesis chain. Keep opportunity ID, ticker and parent thesis digest stable across revisions. Each version carries evidence for and against, scenarios, downside, inclusive entry dates, observed conditions, holding horizon, exit, invalidation, settled funding, substitute and an independent forecast. Unentered watches expire after the last eligible close. Rejected and invalidated ideas retain forecasts. Track active, partially exited and closed positions until flat. Closing requires a sell. Reopening requires a new ID.
- **Evaluation** starts at a declared close and ends at a later declared close. A price forecast uses reinvested total return over subsequent intervals. Numerical estimates and bands are optional. Record direction, signed error and coverage when specified. Fundamental and catalyst results require separately sourced observations inside the window. Missing evidence remains missing. Neither sale nor revision shortens a forecast. Never pool overlapping decisions as independent trials.

## Accounting and evaluation

[Batch, Thesis, Forecast and Instruction](../src/inv/daily/lifecycle.py) are the wire contracts. Check a buy cap against the **prior** observed close. Other qualitative conditions must be confirmed at decision time. Use fractional USD notionals at the next close with 10 bp per side. Only available opening cash plus accrued bills funds buys. Sale proceeds are available the following session. Reject opposite sides in one security, clip sales to the opportunity's inventory and keep all unfilled amounts with reasons. Cap new aggregate single-stock and sector exposure at 10% and 25% of a conservative NAV floor after maximum possible fees. Price drift alone does not force sales.

One average-cost lot per opportunity. Purchases include fees in basis. Sales release basis proportionally. Record net proceeds less released basis as realized. Reinvest verified dividends at close, increase basis and track income once. Use split-normalized prices and pause on unreviewed actions. Each day check cash + positions = $1,000 + bill income + sum of realized, unrealized and dividend income. Keep full precision.

1. **Portfolio** uses the [existing evaluator](PERFORMANCE.md), full NAV and TWR, drawdown, exposure, risk, fees and turnover. S&P TR is primary. Include monthly 60/40, lagged beta control and bills. Optional prior versions and normalized actual IBKR TWR use matched dates. The funded combined owner twins remain a separate experiment.
2. **Opportunity** matches each deployed dollar including fee and unwinds the same fraction on each sale. Compare net dollar P&L to index, bills, tradable SPY and available IBKR. Never average cycle returns. Net return uses cumulative purchase outlay. Contribution uses initial wealth. Compare selection to SPY, half sizing with the rest in bills, and entry or sale versus waiting one more close on the same capital. These local differences overlap. Never allocate hypothetical cash to unfilled ideas.
3. **Forecast** joins each prediction to the precise version, decision and packet. Pending, missing and matured are distinct. Report rejected and expired outcomes without granting a hypothetical fill.

## Operating sequence

1. Keep using the [independent capture and outcome commands](POINT-IN-TIME.md). The proposed 08:40 New York start, 09:00 deadline and close-plus-15-minute check remain disabled. Add no schedule. The packet CLI with `--version life-v1-...` prepares the batch schema. An authenticated caller supplies the prior candidate Book, policy and verified runtime to research(). Keep the full response log private. [freeze_batch](../src/inv/daily/archive.py) records each pending decision separately. Record the independent receipt binding the exact batch, model log, policy and packet.
2. On a registered host call [settle_lifecycle](../src/inv/daily/observed.py) with the pinned agent mandate using a new version, batches, packets, 252 gross factors ending on funding day, opening closes and ordered (path, pin) outcomes. The trusted verifier must validate original packet and market prefixes, timely acceptance, registration, model, policy and evidence for every session, including empty ones, via verify_inputs. Its verify method returns BatchProof with ordered batch digests, target sessions and receipts. Missing independent verification blocks forward output. Never fabricate a receipt. Persist returned daily records with publish. Save performance separately per prefix. The first interval has NAV, full statistics require two returns.
3. Private indexes in `01_DAILY/YYYY/MM/YYYY-MM-DD/` point to immutable packets and events. No duplicate raw dataset. Run locally only. Queries print private JSONL and must not go to CI. Combine filters as needed.

```bash
python -m inv.daily.archive "$ROOT" --start 2026-12-11 --end 2026-12-11
python -m inv.daily.archive "$ROOT" --start 2026-12-01 --end 2026-12-11 --policy life-v1-replay
python -m inv.daily.archive "$ROOT" --opportunity energy
python -m inv.daily.archive "$ROOT" --packet "$PIN" --cutoff "$EXACT_UTC"
python -m inv.daily.archive "$ROOT" --state pending
python -m inv.daily.archive "$ROOT" --state matured
```

Drive is the private archive. Within the verified unshared recovery folder use the same date hierarchy and upload timestamp-prefixed source files plus a manifest of filenames, hashes and gaps. Download to a separate location and compare bytes before marking complete. Keep local evidence on any failure. The connector is on demand, not a sync daemon. Git holds methods and aggregate findings. Notion is for navigation and governance only.

## Dec 12 operational evidence

Run `python research/lifecycle_v1.py "$REPLAY_ROOT"` in a separate private root with the [same market cache](PAPER-V2.md) and SPY, XLE, IWD prices. Inputs are reconstructed prior closes, never actual historical AI packets. [Script](lifecycle_v1.py) checks nine sessions after Nov 30 funding, a seven-session prefix, missing and inconsistent marks, independent share accounting and forecast joins.

Dec 2 had two batches, two fills and one price-ineligible SPY instruction. XLE added Dec 3, revised Dec 4, trimmed Dec 8 and closed Dec 9. IWD stayed open. Six batches, six instructions, five fills. Dec 11 NAV **$993.4164** = $849.1448 cash + $144.2716 IWD. XLE realized −$1.7227, open IWD −$5.8784 and bills +$1.0175. Costs $0.4486 already included. TWR −0.6584%, drawdown 0.6700%, exposure 18.76%. S&P TR $962.73, balanced $977.08, beta $997.50, bills $1,001.29.

Matched market P&L on XLE's staggered deployment was −$2.8964 versus −$1.7227 actual scripted loss. Its original positive direction still failed at Dec 11 (−7.57%). The unfilled SPY prediction also failed. Revised energy and original value forecasts remain pending. Two of four matured. These are scripted accounting diagnostics, no skill inference or investor result.

## Dec 13 evaluation erratum

See the [seven-layer audit](EVALUATION-AUDIT.md). With the corrected code pin, buy eligibility must hold under the thesis at instruction freeze and the final pre-open version. A revision cannot open an earlier instruction's window. Published events use a nonblank source, aware observed datetime and finite numeric level or explicit catalyst outcome. Unknown evidence remains missing. Retain the observation timestamp. Old runs remain bound to their original code.
