# V4.1 · private validation interface

The six IDs describe records within the [two existing workflows](../AGENTS.md). They do not authorize agent execution, account ingestion on the collection host, or autonomous portfolio selection. [PERSONAL-V3](PERSONAL-V3.md), [PLAYBOOK-01](PLAYBOOK-01.md), the [journal](../templates/decision-journal.md) and formal receipt gates still apply. A1 is a normalized check of a selected prior-close quote, not a replacement market brief. A2–A6 remain private. A5 expresses a comparison for review only. No automated private handoff, receipt authority or investment edge is established.

## Use

Install the existing research, performance and dev extras. Run from the checkout with PYTHONPATH=src. The contracts module exports one draft 2020-12 schema with six discriminated definitions. Strict JSON decoding and the Pydantic financial validators enforce additional constraints.

```sh
python -c 'import json; from inv.v4.contracts import schema; print(json.dumps(schema()))'
python -m pytest -q tests/v4
```

Reproducible Python example using only synthetic inputs from the repository root with PYTHONPATH=tests:src.

```python
import json
from v4.fixtures import case
from inv.v4.audit import validate, evaluate_case, walk, parse
from inv.v4.report import incidents, scorecard

window, blobs, sources = case("multiple")
artifact = parse(blobs[0][1])  # structure only
report = validate(window, blobs, sources)
print(json.dumps({
    "receipt": report["receipts"]["A4"],
    "upstream": walk(report["graph"], "fileA4"),
    "impact": walk(report["graph"], "fileA4", downstream=True),
    "incidents": incidents(report),
    "scorecard": scorecard([report]),
    "outcome": evaluate_case(*case("loss"))
}, allow_nan=False))
```

Never print private results or exception inputs. Use a private authorized verifier only. ChatGPT scheduled tasks have no established local Python bridge. Without a separately trusted validator and readback, mark verification blocked. The synthetic builder makes its own pins solely for testing.

## Trust boundary

- One window per frozen decision. Independently retain the original date, run IDs, commit, schedule tolerance, artifact IDs, schema versions and exact byte SHA-256 pins. Window.expected contains one Ref per role, including expected missing deliveries. The trusted custodian must preserve earlier pins when adding later evidence. Never derive trust from an agent's PASS, a timestamp it supplies or a hash beside its output. Window.as_of is the replay cutoff. Validation time is recorded separately. Invalid trust configuration raises and must stop processing.
- Supply blobs as a list of (artifact_id, bytes) pairs so duplicates survive ingestion. Supply Window.sources from independently reviewed source records including actual availability and the sources dictionary keyed by raw SHA-256. Market, snapshot and independent outcome bytes are normalized Quote, Portfolio and Outcome JSON respectively. Keep the original packet, positions, corporate actions and historical case references privately. Support and history bytes are checked for provenance and timing only. A human must verify relevance, independence and claim support. Do not copy the output as its own source.
- A1 intelligence and A2 portfolio feed A3 beta and A4 alpha. A5 decision needs all four. A6 evaluation binds the original A1–A5 and separately observed outcome. The graph records actual input edges. Missing deliveries block use. A consumer must reference the expected inputs, emit BLOCKED and null result on rejection. Keep missing counts distinct from incorrect outputs. Unsupported schemas fail closed. One cohort uses one trading date even for a later A6. This profile covers premarket XNYS data and same-session pre-close judgments. It does not score other venues or event-only judgments.
- Persist original bytes using inv.v4.storage.persist(store, raw, trusted_pin). Local requires a private absolute root outside Git and CI. Store.create must create exclusively or raise FileExistsError, download must independently read remote bytes. No platform credentials are included. Paths use 01_DAILY, 02_PORTFOLIO, 03_RESEARCH, 04_DECISIONS, 05_EVALUATION or 06_SYSTEM, then YYYY/MM/YYYY-MM-DD/workflow_run_id/agent_run_id and the role filename or digest receipt. A storage PASS certifies only readback. Keep malformed originals quarantined separately.
- Serialize each Receipt with model_validate(report["receipts"][role]).model_dump_json().encode() on the Receipt class. Persist using receipt=True. Deliver receipt SHA-256 independently through the trusted private handoff. verify_receipt(raw, trusted_pin, ref, window) checks the binding. Require a PASS for the requested role and no unexpected records. Hashing provides integrity, never independent authentication. Retrieve only the receipt and relevant evidence, not the entire private book.

## Limits and interpretation

USD, positive long position values and signed exposure multipliers only. The checks use actual posted funds, outstanding debits and commitments. Buying power cannot fund an alternative. Input costs and reserves use AllocationReview. Optional cost scenarios test fixed fee plus traded notional times spread/slippage bps and positive realized gain times a supplied rate without loss credit. No jurisdiction or lot inference. Unknown tax facts remain unknown. Nonpositive or missing EPS requires unavailable P/E.

Evaluate one decision at a time. Freeze the opening capital, horizon and comparator before the first return. Each later XNYS session through the end must have matched net wealth including distributions and identical opening flows. TWR compounds wealth divided by prior wealth plus opening flow. Excess is the difference of compounded returns. Drawdown uses the return path, volatility and zero-rate diagnostic Sharpe use 252 sessions. Undefined statistics stay null. Costs already embedded in wealth are never deducted again. No aggregation of overlapping contrasts, no inference of funded alpha. Use the existing performance contracts for actual funded portfolio history. Qualitative cases stay in the journal. Abstention is NOT_APPLICABLE, unavailability, immature and missing observations remain separate blocked states.

Scorecards use one receipt per agent run. Execution and validation count runs. Calculation, dependency rejection and coverage count applicable checks, with missing runs reported. Resource data are agent-reported only. Supply independent ReviewLabels keyed by agent_run_id for false alarms and misses by run, exact confirmed check precision/recall, and recurrence among retested defects. Missing adjudication yields null rates. Impact denotes reachable descendants, not additional blame. A confirmed contract violation cannot diagnose motives. Source, delivery and schedule causes need investigation. No automated reasoning labels from returns.

## Synthetic verification history

Expected check IDs frozen in ba05b1d before evaluation. The first 25-test attempt had 14 failures from missing synthetic opening cost and traded fields, a sandbox Git mount blocking private storage and a mixed policy/arithmetic denominator. With explicit fixture fields and normal temporary storage, the only remaining failure was a valuation score of 2/3 instead of zero. Separate categories fixed it without changing the labels. The next 27 tests passed. These fixtures exercise contract enforcement, not general reasoning accuracy.
