# Development state

Checkpoint 2026-12-12 (Asia/Taipei). Evidence anchor ddad648d8b95b02da8fba4cc10506078f1bad46d. This file describes verified evidence, not live status; refresh Git and Actions before resuming.

Mode: RESEARCH / READ_ONLY. No live authorization. No recurring schedule. Main remains untouched by this documentation update.

## Verified evidence
- [64 tests passed in 3.27s](https://github.com/GordonYeh39/investment/actions/runs/48886115070); latest workflow skipped historical/forward jobs on this docs/development commit.
- [Independent fresh-source historical audit succeeded](https://github.com/GordonYeh39/investment/actions/runs/48885727542); 6,776 sessions Jan 2000–Dec 10 2026; 108 distributions; cross-source overlap 1,745 sessions; Backtrader parity 6,701 daily marks per strategy.
- [Aggregate evidence](evidence/validation-2026-12-10.json), [protocol](VALIDATION.md), [historical report](HISTORY.md). 5/20-day rules underperform on risk-adjusted comparison; keep as negative controls. All previously viewed history is exploratory.
- Shared kernel for active historical and forward simulation, receipt-gated observations, no hindsight fills, no recurring trigger.
- Local private backup and offline restore reported by Codex in VALIDATION.md; independent hosted fresh-fetch audit verified, not off-host backup transfer.
- [Prospective attempt WAITING](prospective/attempts/48885482284-1.json): Dec 11 required, FRED through Dec 10. No valid prospective books or fills evidenced.

## Gates
E0 PARTIAL: runtime/mobile control/CI proven; off-host replay and full safety acceptance pending.
E1 PARTIAL: verified historical subset; 50-year target, availability and off-host snapshot outstanding.
E2 PARTIAL: accounting and exploratory historical metrics verified; hypotheses, robust inference and genuine holdout outstanding.
E3 BLOCKED: first valid prospective observation and matched controls outstanding.
E4 BLOCKED: no separate authorization.
E5 NOT STARTED: no real experimental outcome.

## Resume
T01 source availability and T02 private backup; if blocked, proceed with T04 cash yield or T05 candidate research and preregistration. See PLAN.md and REVIEWS.md. Do not edit frozen evidence. Refresh remote status before modifications. No automatic schedule.

## Checkpoint template (append or update current section, retain evidence)
UTC / task ID / branch and commit / exact action / expected vs actual / test or run IDs / source/config hashes / status PASS FAIL BLOCKED / limitations and RCA / next executable action. Keep private specifics out of public docs.

2026-12-11 UTC · T05 · a884afd frozen before ETF panel extraction. Reconciled ead1c34 after a non-fast-forward refusal. No results yet.

2026-12-11 UTC · T02 original ZIP recovered from owner-only storage and validated byte-identically in isolated environment under sandbox network restrictions. T06 FAIL on conflicting long-run price records. T07/T08 [EXP-003](evidence/exp003.json) used c589bc9 preregistration checkpoint and 5,513 sessions. Both candidate tests FAIL superiority vs 60/40. No threshold changes.

T01/T03 · prospective core-v1 launch protocol frozen before first run. Uses a fixed publication lag and separate ledgers. T02 EXP-003 second owner-only archive independently restored and replayed offline with identical results.
## Owner amendment
R0 PRIOR-ART GATE OPEN: initial public source map saved in RESEARCH_PRIOR_ART.md; systematic institutional/academic/open-source review, decision register and reviewer sign-off not completed. Next research task is R0/T05, not arbitrary strategy tests. Existing infrastructure/data fixes may proceed.

R0 timing · amendment e4949e6 fetched after preregistration and local evaluation. EXP-003 is exploratory, outside the newly required review. No candidate trial or tuning until source review.
