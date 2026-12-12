# External exporter · incumbents-v1
For a current plan use the [minimal snapshot](CURRENT.md). The joined contract below is optional historical input for the earlier joint evaluation.


**Recipient** — authorized private research runtime only. The director supplies read-only acquisition separately. No dependency on assistant context, broker sessions or Notion. No order operations. Never upload exports, paths, hashes, profiles, positions, identifiers, credentials or private reports to Git, Actions, issues or logs.

Deliver one complete UTF-8 JSON [Export](Export.schema.json) and an independently authenticated SHA-256 over the exact delivered bytes. This is a joined snapshot. A trusted private assembler may obtain the market portion from a separate authorized source. [Synthetic example](../../src/inv/daily/synthetic.json) and [pins](../../src/inv/daily/pins.json) exercise two fictitious incumbents, a holiday and an early close. Only the synthetic example uses origin `synthetic`. The `actual` tag on its mock books tests the incumbent role inside this isolated fixture. Never relabel example data as actual investment evidence.

## Wire fields

The generated schema fixes types, literals and optional fields. Unknown fields are rejected. No duplicate keys. Use finite JSON numbers, no formatted percentages, decimal strings or null observations. Provide UTC RFC3339 instants with Z. Use opaque non-identifying instrument aliases stable across both portfolios. A version denotes a series definition, never a customer or account.

| Field | Required content |
|---|---|
| schema_version, origin | `incumbents-v1`, `private` |
| profile | currency `USD`, nonempty mandate description, nasdaq_applicable boolean and nonempty risk_match_method identical to the frozen profile. No personal identifiers. |
| close, generated | Last fully reconciled regular XNYS close including early closes, then file assembly time after all inputs became available. |
| sources[] | Exactly one row per input role with role, revision (nonsecret source/vintage code), available (latest component publication or first observed timestamp), sha256 (lowercase digest below). Require close ≤ available ≤ generated ≤ decision time. Preserve underlying vendor vintages, first-seen records, source hashes, revisions and permissions privately for audit. No revised record may masquerade as the original vintage. |
| ibkr, robinhood | Two distinct Book objects. role matches field, scope `actual`, version pinned by study, currency USD, basis `net_total_return`. Omit optional core and risk_match_method or set null. Never normalize in exporter. |
| Book.nav | Parallel closes and values arrays of every session from frozen opening close to close inclusive, strictly positive USD NAV after flows. At least three marks. |
| Book.holdings.snapshots[] | One per close in the same order. at, cash ≥ 0, holdings array of unique {asset,value} positive USD market values, cost ≥ 0, traded ≥ 0, actions_reconciled true. Opening mark has zero cost and traded. Empty holdings means all cash. Cash plus asset values must equal NAV within relative 1e-10. No leverage or shorts. |
| Book.external.flows[] | Complete signed external {at,amount} pairs at matching closes after inception. Positive deposit, negative withdrawal. Use [] if none. Opening funding is already in first NAV. |
| market[] | Each Index has binding {role,version}, currency USD, basis `total_return`, nav with identical timestamps and positive **wealth levels**. Require sp500_tr and cash, also nasdaq100_tr exactly when profile indicates. Document licensed series identity, gross/net dividend convention and accrued cash source in the private definition. No price-only series, yield quotes, proxy substitutions or invented marks. |

## Accounting boundary

Daily cost is total recognized execution expense already reflected in NAV. Traded is gross absolute purchases plus sales in USD, excluding external funding and mechanical corporate actions. Do not charge again. Record embedded slippage separately in source workpapers. Use common tax conventions. Unsupported currencies, intraday external flows, unresolved actions, stale marks, missing prices or unknown flows must stop export. Never forward-fill. The engine cannot detect a vendor carrying an old price with a fresh timestamp.

Value entitlement once at ex-date via a receivable, replace by cash on payment, adjust quantity and price inversely for splits, reconcile merger and spin-off consideration and any cash in lieu. Dividends, interest, taxes, costs and corporate actions are internal. Include externally transferred assets at fair value. Post signed flows immediately after valuation. Return uses (ending NAV − flow) / prior NAV − 1. Same-close transfers between accounts are opposite-signed flows that net in the combined book. Reconcile transfers in transit before export. The engine constructs combined-v1 before scaling.

## Conformance

Use the locked Python runtime as the reference serializer. For each nested Book or Index, parse with its class from inv.performance.contracts and take `component.digest()`, i.e. SHA-256 of UTF-8 `component.model_dump_json()` with default fields and model declaration order. This digest includes the whole normalized component, excluding its Source wrapper. Do not hash pretty-printed JSON for this inner digest. Hash the final **file** bytes separately including any final newline. A digest detects change, it cannot authenticate origin.

```python
from inv.daily.pipeline import validate_export
validated = validate_export(raw_bytes, authenticated_file_digest)
```

This in-memory check covers schema, publication ordering, roles, hashes, aligned XNYS sessions and valuations. It does not assert freshness relative to the current clock. The private host calls `private_daily(absolute_path, authenticated_file_digest, study, frozen_plan_digests, prior=prior_ledger, receipts=verifier)` from inv.daily.pipeline. It checks the latest completed session and requires invocation before the next open. File owner must be the process user, directory 0700 outside Git, file 0400 or 0600, no hardlinks or symlink components. No public CI. Return five records only in memory. The trusted private host handles confidential persistence, locking and receipt storage. Never log validation tracebacks or pass private inputs to the demo renderer.

The exporter does **not** supply research approvals or model fills. The research runtime separately provides a [Study](Study.schema.json), with three externally frozen [plans](../../src/inv/daily/plans.json) and simulated books. All use the same profile, inception, ending close, candidate, scope and versioned benchmark sources. B requires matching its primary incumbent, C requires matching the combined portfolio and no-intervention control. Use the [performance conventions](../PERFORMANCE.md). If books cannot meet all matching conditions, block the joint study. Do not change investor data to force a match. For forward evidence supply authenticated prior ledger and verifier for every plan. No production verifier or private source is included.
