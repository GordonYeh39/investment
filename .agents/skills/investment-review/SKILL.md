---
name: investment-review
description: Review a change to this repository before merging, especially financial calculations, experiment evidence, public documentation and data boundaries.
---

# Review one change

1. Follow [the operating contract](../../../AGENTS.md). Fetch the target branch and read the three-dot diff. Separate unrelated changes and avoid reformatting frozen engines. Check whether the source hash is part of a running experiment.
2. Explain one behavior with a concrete before/after example. Use typed inputs and small named calculations. Document units, sign, availability time and the reason for any non-obvious convention.
3. For financial changes, trace a frozen decision through its receipt, fill and next mark. Check a hand-computed example with fees and a cash flow. Test rejection of a late or inconsistent observation. Use the same dates and cost model for controls. Keep historical, actual and forward results distinct.
4. Run the [local checks](../../../README.md#development-checks). For schema changes run `python research/daily/schemas.py` and inspect the diff. Use synthetic inputs only in CI. Inspect staged files for secrets, private snapshots and raw vendor data.
5. Update the relevant reader guide, STATE and REVIEWS. Record failures, evidence and the next open gate. In the PR specify scope, verification and limitations. Confirm green checks on the exact reviewed head before a separately authorized merge.
