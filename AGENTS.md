# Agent operating contract

## Current authority

Start and resume by reading this file, [PLAYBOOK-01](research/PLAYBOOK-01.md), [PERSONAL-V3](research/PERSONAL-V3.md), PLAN, STATE and REVIEWS. Repeat after compaction and before handoff. Fetch both remote heads, inspect local changes, CI and PRs. Preserve other work and report any inaccessible revision. Read VALIDATION and HISTORY before touching financial semantics.

1. Philosophy governs the choice of work. Maximize sustainable combined after-tax wealth within the owner's limits. No quotas, unsupported five-point claims or automatic signals.
2. Apply the V3 mandate and a named playbook procedure. Strategic beta prioritizes confirmed contributions and full reentry analysis. Finite alpha requires displaced-asset opportunity cost and settled funds. Separate capital pools. The owner decides.
3. Maintain [point-in-time collection](research/POINT-IN-TIME.md), [source checks](research/INTEL-01.md) and independent outcomes regardless of model status. Keep xlk-relative-01 under [DAILY-INTEL-01](research/DAILY-INTEL-01.md). Record unavailable models separately from explicit abstentions.
4. Freeze intent, assumptions, counterevidence, alternatives, horizon and applicable receipts before outcomes. Keep information quality, judgment and funded economic value separate. Follow [evaluation](research/EVALUATION-AUDIT.md), [performance](research/PERFORMANCE.md) and [lifecycle](research/LIFECYCLE.md). No revision erases earlier evidence. Do not infer a cause from a loss.

PLAN is the only active work queue. Dated notes, discovery rules, AI mandates, fixed target files, synthetic reports and old research instructions apply only within their original scope. Preserve all frozen contracts, pilot capital, registrations and receipts. A code change cannot approve an experiment.

## Authority and scope
- Human owner sets goals, risk limits and release authorization. The research reviewer may propose corrections; Codex implements and verifies them. Repository documents capture shared, non-sensitive engineering instructions. Private governance and financial context remain in the owner's private knowledge store. Do not assume access to it or copy its content into this public repository.
- RESEARCH / READ_ONLY. No real-money execution, brokerage write calls including previews/staging/submission/amendment/cancellation, transfers, permission changes or automatic promotion. Future micro-live is blocked pending explicit separate authorization and feasibility review.
- Use the development branch research/experiment-runner, no automatic merge to main, no force push. Do not activate recurring schedules or add paid infrastructure without explicit approval. On-demand tasks are allowed.
- Never commit secrets, private holdings, transactions, account identifiers, raw vendor payloads or private research artifacts; do not expose them in public CI logs, issue bodies or artifacts. Generic code, synthetic fixtures and approved non-sensitive aggregate evidence only.

## Evidence-driven development
1. Pick the highest-priority unblocked task from PLAN.md and review open items in REVIEWS.md. Inspect existing implementations and credible primary literature before designing; reuse > adapt > build. Record why a new implementation is justified.
2. Define a falsifiable hypothesis, input/output contract, frozen configuration, acceptance criteria and benchmark BEFORE running a new experiment. Record data availability, timestamps and search space. Never tune against viewed holdout data and call it unseen.
3. Make small reversible changes, use typed modular Python for deterministic computation. Independently validate important financial math against mature libraries. Use the strongest available reasoning for consequential research; never claim unavailable model capabilities.
4. Execute tests, real-data probes, replay and failure injection as relevant. A green unit-test run is not evidence of valid market data, alpha, prospective execution or remote backup. Record commit, run ID, source hashes, dates, metrics, limitations and all failed attempts.
5. On failure: contain affected experiment, identify earliest divergent step, distinguish process defect from adverse market outcome, record expected/actual, evidence, root cause (or unknown), minimal corrective action, regression test and replay. Do not silently interpolate or fabricate data/fills.
6. Update STATE.md and REVIEWS.md at each meaningful checkpoint and before ending a session. Keep historical evidence; do not rewrite failed results. Continue to the next unblocked task without requiring a human to say continue; stop only for genuine external blockers, bounded task completion or runtime limits. Report blockers and exact resume step rather than promising background work.


## Research and release gates

Use the [review skill](.agents/skills/investment-review/SKILL.md). Complete [R0](RESEARCH_PRIOR_ART.md) before any new strategy or tuning. One strategy investigation at most. Require a material decision need, transfer limits, simpler alternative and observable test. Record the earliest gap, evidence, exception and next independent review. Default to deterministic Python. Verify the strongest owner-approved reasoning model for consequential judgments or mark them blocked. Never substitute a model silently. Paid calls require separate approval.

Keep [runtime controls](research/runtime/README.md), private handoff restrictions, immutable pins and single-use reservations. Chat access never grants runner access. Public CI uses synthetic inputs only. No new paid data, infrastructure, schedules or launches by implication. Verify required local tests, replay and CI on the exact head. Record PASS, FAIL, BLOCKED and PENDING. Open a scoped PR. Do not merge without required approval.
