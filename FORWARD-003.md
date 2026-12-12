# Core v1 · prospective observation protocol

Frozen before the first hosted observation. Research only. No live promotion criterion or scheduled trigger. Compare the two EXP-003 candidates with the 60/40 incumbent on the same observed net returns, with secondary comparisons to cash, passive SPY and a daily marked portfolio that allocates the tactical risky fraction equally across all four ETFs at rebalance. This matches target exposure, not beta or volatility. All six start with simulated USD 1,000. No private portfolio inputs.

Use the prior XNYS session's validated ETF distributions, split checks and cash series after today's close. Freeze before the next session opens. Model fills at that next close, two sessions after signal data. The historical one-session rule remains a separate experiment. Initial targets use the most recent complete month. Rebalance at subsequent month ends under the same two-session delay. SPY buys once. Cash earns the seven-day delayed DTB3 proxy. No late substitution, fabricated marks or retroactive trade generation. Record receipt times, pending weights, daily dollar sleeves in SPY/EFA/IEF/GLD/cash order, cumulative paid costs and exit-cost-adjusted NAV. Counts reflect validated distributions since the start of data.

Submit an on-demand observation after each close before the following open. The decision is eligible only if the initiating workflow succeeded and the receipt and commit precede its deadline. Settlement becomes observable after the following session's close because of the publication lag. Missing a required daily mark blocks continuity. Keep the history and review gaps before creating another version. A green freeze alone proves no performance.

Log all observed paths including failures. First descriptive checkpoint after twelve complete observed months. Use the preregistered pair of comparisons and block-based inference only after sufficient independent observations and reviewer agreement on power and risk limits. Treat correlated sleeve switches as dependent. Report distinct opportunity months separately. No approval to trade and no automatic promotion.

## R0 hold before launch

The hosted workflow can observe only the cash, SPY and 60/40 benchmark pilot. No candidate targets are computed by this path. The full six-book protocol is synthetic-test only until review. Any subsequently approved comparison must start all six together under a separate version. Do not compare candidate returns to the earlier pilot as if synchronized.

## Benchmark-v1 operator guide

The [phone controls](README.md#phone-control) select this pilot explicitly. Each book starts with USD 1,000. Only the following public controls were frozen. The freeze on Dec 11 used validated inputs through Dec 10. The first target is Dec 14, 2026 at the NYSE **close**. No open price or intraday fill is assumed.

| Book | Initial allocation | Later decisions |
| --- | --- | --- |
| cash | 100% delayed bill proxy | Accrue the proxy, no security trades |
| spy | 100% SPY | Hold, reinvest distributions, no tactical exits |
| core | 60% SPY and 40% IEF | Rebalance to target after completed month ends under the frozen lag |

No discretionary stop or profit target applies. A data failure quarantines the result. It never orders a liquidation. The mark reserves 10 bp on risky holdings for a hypothetical exit. NAV already reflects actual modeled costs of 10 bp per side. Never deduct the reserve twice. With flat prices a fully invested initial mark is 1000 × 0.999 / 1.001 ≈ 998.00. This is an opening cost effect. Holding returns start with the second mark.

### First sessions (US Eastern time)

| Run observe-benchmarks after close | Latest input expected | What to verify |
| --- | --- | --- |
| Mon Dec 14 | Fri Dec 11 | Pending targets, no mark |
| Tue Dec 15 | Mon Dec 14 | First modeled allocation and costs only |
| Wed Dec 16 | Tue Dec 15 | First close-to-close holding interval |

Finish before the next session opens. After each successful publication run review. If feeds lag, retry within the window. Inspect the attempts on failure. A missed required mark blocks continuity. Preserve the failed version. Never reconstruct a forward result. The review checks the latest receipt after CI checks the linked record chain. It does not independently replay vendor data.

### Evaluation before adding a challenger

* Pre-register source cutoff, eligible instruments, trigger, entry time, target size, risk budget, expiry, exit and conflict rules, corporate actions, fees and primary comparison. If only daily closes are available, do not assume an intraday stop price. An absent exit signal needs a defined hold or review rule. Record WAIT and rejected opportunities.
* Launch fresh synchronized books. Compare an AI overlay to the identical rule without AI, with risk, cash and market controls. Keep actual-account comparisons separate. A model freeze requires verified model identity and a timely receipt. No approval is implied by this checklist.
* Daily check integrity first, then costs, NAV, drawdown and net gaps. Closed pilot returns since funding equal NAV / 1000 − 1. A return gap is a percentage-point difference. External flows need the [separate evaluator](research/PERFORMANCE.md). Weekly separate data failures from investment outcomes. Monthly use mature observations and frozen criteria only. Never change a running version or count the pilot as evidence of AI skill.
