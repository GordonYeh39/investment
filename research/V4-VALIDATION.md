# V4.2 · private validation interface

The six IDs describe records within the [two existing workflows](../AGENTS.md). They do not authorize agent execution, account ingestion on the collection host, or autonomous portfolio selection. [PERSONAL-V3](PERSONAL-V3.md), [PLAYBOOK-01](PLAYBOOK-01.md), the [journal](../templates/decision-journal.md) and formal receipt gates still apply. A1 is a normalized check of a selected prior-close quote, not a replacement market brief. A2–A6 remain private. A5 expresses a comparison for review only. No automated private handoff, receipt authority or investment edge is established.

## Use

Install the existing research, performance and dev extras. Run from the checkout with PYTHONPATH=src. The contracts module exports the 4.1 financial profile. The 4.2 companion models and registration each export model_json_schema(). Strict JSON decoding and the Pydantic financial validators enforce additional constraints.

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

- One window per frozen decision. Independently retain the original date, run IDs, commit, schedule tolerance, artifact IDs, schema versions and exact byte SHA-256 pins. Window.scheduled must contain every agent_run_id and its UTC time from independent dispatch records. No self-reported fallback. Window.expected contains one Ref per role, including expected missing deliveries. The trusted custodian must preserve earlier pins when adding later evidence. Never derive trust from an agent's PASS, a timestamp it supplies or a hash beside its output. Window.as_of is the replay cutoff. Validation time is recorded separately. Invalid trust configuration raises and must stop processing.
- Supply blobs as a list of (artifact_id, bytes) pairs so duplicates survive ingestion. Supply Window.sources from independently reviewed source records including actual availability and the sources dictionary keyed by raw SHA-256. Market, snapshot and independent outcome bytes are normalized Quote, Portfolio and Outcome JSON respectively. Keep the original packet, positions, corporate actions and historical case references privately. Support and history bytes are checked for provenance and timing only. A human must verify relevance, independence and claim support. Do not copy the output as its own source.
- A1 intelligence and A2 portfolio feed A3 beta and A4 alpha. A5 decision needs all four. A6 economic evaluation binds the original A1–A5 and separately observed outcome. A6 daily review has a distinct result and needs no outcome. The graph records actual input edges. Missing deliveries block use. A consumer must reference the expected inputs, emit BLOCKED and null result on rejection. Keep missing counts distinct from incorrect outputs. Unsupported schemas fail closed. One cohort uses one trading date even for a later A6. This profile covers premarket XNYS data and same-session pre-close judgments. It does not score other venues or event-only judgments.
- Persist original bytes using inv.v4.storage.persist(store, raw, trusted_pin). Local requires a private absolute root outside Git and CI. Store.create must create exclusively or raise FileExistsError, download must independently read remote bytes. No platform credentials are included. Paths use 01_DAILY, 02_PORTFOLIO, 03_RESEARCH, 04_DECISIONS, 05_EVALUATION or 06_SYSTEM, then YYYY/MM/YYYY-MM-DD/workflow_run_id/agent_run_id and the role filename or digest receipt. A storage PASS certifies only readback. Keep malformed originals quarantined separately.
- Serialize each Receipt with model_validate(report["receipts"][role]).model_dump_json().encode() on the Receipt class. Persist using receipt=True. Deliver receipt SHA-256 independently through the trusted private handoff. verify_receipt(raw, trusted_pin, ref, window) checks the binding. Require a PASS for the requested role and no unexpected records. Hashing provides integrity, never independent authentication. Retrieve only the receipt and relevant evidence, not the entire private book.

## Daily and mature reviews

Use [the synthetic integration test](../tests/v4/test_integration.py) as a runnable example. The new types are in inv.v4.research. A1–A5 keep their 4.1 payloads. Choose exactly one A6 per registration.

- **Daily operations** use DailyReview (4.2). Preserve operational_findings and the original A1–A5 references. With no research yet, both digest fields are null. Receipts derive checks independently. A6 may report missing or failed inputs without adopting their conclusions. Even if this audit runs successfully, use the workflow status and inspect upstream receipts.
- **Independent semantics** use Research (research-4.2) with the five exact refs, original A5 cutoff, multiple source-linked observations and opportunities. Each opportunity uses strategic or finite, explicit A/B/C/D (A null when absent), favorable/base/adverse scenarios, counterargument, uncertainty and follow-up. Only the original selected funded comparison is eligible for the financial validator. Semantic (semantic-4.2) is separate, pinned to the research bytes. Verify independent reviewer identity outside the software. The custodian registers independent_reviewer and semantic_pin only after checking authorship, review time and separation from producers. A label alone proves nothing. Use primary documents available at the decision cutoff for the research. Attach independent finding evidence available by review time. Do not add later outcomes as original evidence. Check semantic_verdicts by case. The summary gives precedence to FAIL then BLOCKED then PASS. Unreviewed cases are NOT_APPLICABLE. Receipt integrity PASS can coexist with a negative semantic finding.
- **Mature path** uses a new A6 run with a fresh registration, same cohort and preserved A1–A5 pins, no companion fields and the 4.1 Evaluation. Preserve the daily registration and receipts. Until that path exists evaluate_case returns pending or missing for answered judgments. Never pad the daily report with returns. Keep semantic verdicts separate from economic attribution.
- **Coverage** uses Window.gaps keyed by run ID and exact missing item. Unknown severity defaults to critical. Critical blocks that artifact and reliance on it. Material limits the named conclusion, optional records coverage only. Register affected opportunities explicitly in case_gaps by case ID. Critical and material case gaps withhold that case verdict without invalidating unrelated cases. Missing required inputs, cited documents and bad hashes can never be waived by severity. Inspect receipt gaps before use. Scorecards preserve incomplete coverage and severity counts.

Prior artifact bytes and frozen labels remain unchanged. Window now requires independent schedule anchors even for replay. If missing, retain legacy receipts as historical only. Do not reconstruct a schedule from producer timestamps. Delay uses the anchor, and any producer rewrite fails an independent equality check. These are validation inputs, never scheduling instructions.

## Private Drive handoff test

1. **Before execution** the owner or independent trusted custodian retains the expected roles, run IDs, UTC schedule and allowed delay from dispatch records outside producer control. Confirm an authorized private verifier can handle the data. Public CI, the market collector and Investment-runtime are ineligible. No authorization or connector is created here.
2. **Register** immutable ChatGPT output bytes in the existing dated private partitions. Retain unique Drive file IDs and independent downloaded hashes. The custodian validates producer identity, time, original primary sources and their availability, declared gaps and reviewer identity. Freeze Registration from inv.v4.storage with window, artifacts mapping artifact ID to storage key, and sources mapping every source and companion SHA-256 to its key. Use the existing date-first path for an immutable manifest under 06_SYSTEM. Send its exact downloaded byte hash to the verifier through an independent authenticated owner channel. Never accept a pin supplied only in the same producer folder.
3. **Verify** with verify_delivery(store, manifest_key, trusted_pin) in an authorized private Python session. For a manual bridge, the authorized connector downloads exact bytes into an owner-only Local root outside Git using relative keys from registration. Do not put account inputs on the collection host. A Store may instead map keys to immutable remote files with exclusive create and independent download. No direct Drive adapter or scheduled ChatGPT Python execution is assumed. Ambiguous registration, invalid pins, permission errors or readback differences stop delivery. Missing files block use of the affected results. Preserve failures, never substitute a different file with the same display name.
4. **Return receipts** only after checking workflow_status and individual statuses. The returned storage entries certify bytes only. With Local, transfer receipts unchanged to the dated 06_SYSTEM partition via the authorized connector and independently download and compare length and SHA-256 before claiming remote success. The trusted verifier delivers manifest pin, role, receipt key, receipt SHA-256 and workflow status separately to the owner-controlled channel. ChatGPT retrieves the exact registered receipt and checks against that channel. The verifier runs verify_receipt on redownloaded bytes, original Ref and registered Window. Without independent pin delivery, verified readback or trusted execution, mark handoff BLOCKED. No raw private inputs in logs. Correct errors in a new immutable run.

Run python -m pytest -q tests/v4/test_integration.py for the two-party synthetic store test, including tampering and missing evidence. No production access or economic validation follows from this test.

## Limits and interpretation

USD, positive long position values and signed exposure multipliers only. The checks use actual posted funds, outstanding debits and commitments. Buying power cannot fund an alternative. Input costs and reserves use AllocationReview. Optional cost scenarios test fixed fee plus traded notional times spread/slippage bps and positive realized gain times a supplied rate without loss credit. No jurisdiction or lot inference. Unknown tax facts remain unknown. Nonpositive or missing EPS requires unavailable P/E.

Evaluate one decision at a time. Freeze the opening capital, horizon and comparator before the first return. Each later XNYS session through the end must have matched net wealth including distributions and identical opening flows. TWR compounds wealth divided by prior wealth plus opening flow. Excess is the difference of compounded returns. Drawdown uses the return path, volatility and zero-rate diagnostic Sharpe use 252 sessions. Undefined statistics stay null. Costs already embedded in wealth are never deducted again. No aggregation of overlapping contrasts, no inference of funded alpha. Use the existing performance contracts for actual funded portfolio history. Qualitative cases stay in the journal. Abstention is NOT_APPLICABLE, unavailability, immature and missing observations remain separate blocked states.

Scorecards use one receipt per agent run. Execution and validation count runs. Calculation, dependency rejection and coverage count applicable checks, with missing runs reported. Resource data are agent-reported only. Supply independent ReviewLabels keyed by agent_run_id for false alarms and misses by run, exact confirmed check precision/recall, and recurrence among retested defects. Missing adjudication yields null rates. Impact denotes reachable descendants, not additional blame. A confirmed contract violation cannot diagnose motives. Source, delivery and schedule causes need investigation. No automated reasoning labels from returns.

## Synthetic verification history

Expected check IDs frozen in ba05b1d before evaluation. The first 25-test attempt had 14 failures from missing synthetic opening cost and traded fields, a sandbox Git mount blocking private storage and a mixed policy/arithmetic denominator. With explicit fixture fields and normal temporary storage, the only remaining failure was a valuation score of 2/3 instead of zero. Separate categories fixed it without changing the labels. The next 27 tests passed. These fixtures exercise contract enforcement, not general reasoning accuracy.

## Early platform dispatch (opt-in)

Keep max_early_seconds at zero unless independently registered before dispatch (integer 0–300). Preserve the original scheduled anchor. The trusted custodian must independently fetch observed UTC starts from platform history keyed by agent run ID into Window.dispatch_starts and pin the resulting manifest outside producer control. Never copy starts from the artifacts. Missing attestation cannot excuse an early start. Any supplied start must match exactly. The allowance only affects dispatch timing. Collection windows, source availability, dependency order, maturity, and late bounds still apply. A permitted early start may also finish before the anchor. Never apply this policy retroactively to an existing cohort. Legacy windows keep their original receipt digest.
