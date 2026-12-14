# Private operation

Use the [five questions](AGENTS.md#five-decision-questions) in both modes. The operator handles public evidence. Only authorized ChatGPT handles private account reads and personal judgment. No account inputs in either repository.

## A · Proactive daily review

No owner proposal required. On the existing authorized private host with the reviewed checkout and its Python environment, outside CI and Git storage, use the existing owner-only root. The operator checks the XNYS calendar and completed records by session and phase first. Skip holidays and completed phases. Never repeat an existing scheduled capture. For a missing phase within the authorized window only, use the corresponding line.

```bash
export PYTHONPATH=src
ROOT="$HOME/investment-pit"
python -m inv.ingest.point collect "$ROOT" --controls
```

Start at 08:40 New York and require completion before 09:00 for premarket eligibility. Keep delayed observations interim. Use the newest successful information packet by validated cutoff in ROOT/information, excluding partial journals. Set PACKET to its absolute information_packet.json path and PIN to the matching digest from the collection receipt. Compare against the sibling information_packet.sha256 before use.

```bash
python -m inv.daily.brief --root "$ROOT" --packet "$PACKET" --pin "$PIN"
```

Independently after official close plus publication lag (normally 16:15 New York) run only the outcome phase, even if morning collection or reasoning failed.

```bash
python -m inv.ingest.point outcome "$ROOT" --controls
```

Check actual session, timestamps, missing fields, distributions and hashes. Preserve partial attempts and record gaps. Never backfill an eligible freeze. The separate [relative comparison](research/DAILY-INTEL-01.md) requires its own timely seal, independent receipts and all six closes. It never gates either collection.

## B · Owner-requested review

Freeze the original wording, funds, reason and fallback privately before advice. Use the latest verified pair no later than the cutoff. Record gaps if it is stale or missing. Follow the same handoff below, with the specific question instead of an open review.

## Private handoff for both modes

1. The authorized operator compares both printed SHA-256 values with the files in the printed folder. In the existing unshared Drive date partition 01_DAILY/YYYY/MM/YYYY-MM-DD, use a private subfolder named `Market brief YYYY-MM-DD HHMMSS UTC · status · first-eight-JSON-digest` using the cutoff. Upload the two files unchanged. No personal attachments. Reopen by folder ID, download raw bytes, verify both hashes against the host receipt and confirm the JSON digest inside Markdown. Resume a missing file only. Quarantine a mismatch. Keep the sole good copy. Send the owner the verified folder link and both digests privately.
2. In authorized ChatGPT the owner opens that link or selects the newest verified “Market brief” pair by cutoff from connected Drive. Grant personal read consent only if prompted. Ask ChatGPT to read **both** originals, verify raw file hashes against the receipt where available and report cutoff, packet digest, stale fields and missing items. If bytes cannot be verified there, mark independent verification pending. Do not treat a search result, generated summary or latest upload time as verification.
3. Owner prompt for A — “Use the verified pair and the personal brief template. Read IBKR and Robinhood positions, account values, settled cash, transactions and available lots read-only through my connected accounts. Read prior private decisions, compare changes and apply the two mandates. No proposal from me. Identify unsupported conclusions.” For B append the already frozen question instead of the no-proposal sentence. Supply the [template](templates/personal-investment-brief.md) as text if the chat cannot open the repository.
4. ChatGPT records connector observation times, coverage, currency and reconciliation gaps. Do not transfer credentials, export statements to GitHub or use buying power as cash. Ask only for missing material owner facts such as confirmed contributions, tax jurisdiction or liquidity constraints. Without a verified account, withhold its personalized conclusions. Store the completed report only in the owner's private workspace. No code in this checkout reads these accounts.

### Complete the two private comparisons

- For IBKR verify the amount, date and posted status of the next confirmed contribution. Reconcile earlier contribution allocations with current look-through and recent exits. Compare the existing contribution policy with redirecting the same cash toward a less overlapping exposure, a broad comparator and retaining cash at its actual yield. Contrast valuation and growth requirements. Leave unposted money conditional. Prefer continued ownership unless the full defensive and reentry comparison passes.
- For Robinhood start with the actual incumbent and settled cash net of commitments. Review prior exits, leverage and proceeds reuse. Compare no action, cash only and the best supported replacement using the same resources and horizon. Include the full forgone return, sale timing, spread, settlement, liquidity and explicit lot-based tax scenarios. No extra funding. If no credible candidate clears the hurdle, explain why waiting deserves consideration.
- Verify the returned report separately. Check the cited packet and cutoff, reconcile snapshot totals and history, repeat the funding and hurdle math and check no unsupported recommendation survives missing facts. Save the actual private judgment before outcomes. An unverified handoff leaves this step pending.

### Fictional output example · no owner information

1. Combined · Fictional 2026-01-05 14:00 UTC. Strategic USD 1,000 including 100 settled, broad fund 900. Finite snapshot unavailable. Combined risk, overlap and changes unknown.
2. Strategic · No confirmed new flow, so no funded allocation. Obtain dated constituent weights before adding overlapping growth exposure. No corroborated defense case.
3. Finite · Unknown inventory, cash and settlement. Withhold replacement and position-size advice.
4. Developments · Fictional sector rebound over five sessions conflicts with weaker monthly relative returns. No issuer evidence of improved economics.
5. Patience · Investigate overlap. No transaction proposed. Actual owner choice unknown.
6. Next · Revisit after constituent disclosure and account reconciliation, before the next confirmed contribution.

## Funding checks

The authorized reviewer can follow [the worked tests](tests/test_allocation.py) with fictional numbers via `python -m pytest -q tests/test_allocation.py`. Personal calculations stay in the authorized private session. Use [the comparison functions](src/inv/performance/allocation.py) as the arithmetic reference.

- Contribution example in USD. Asset 60 and cash 100 already include 40 settled and posted. Buy 37 with friction 1 and scenario reserve 2. Remaining cash 60, settled 0, assets 60 and 37 over 157. Look-through fractions 50% and 25% add 9.25 of covered exposure. Compare against the funded opening book before deployment. Missing weights remain uncovered.
- Finite example in USD. Sell 60 with costs 1 and scenario tax 2. Fresh book after settlement has 157 cash, 97 settled. Buy 56 plus fee 1. Cash 100 remains. With hypothetical incumbent +10%, replacement +20%, zero cash yield and one additional terminal tax dollar, hold ends at 166 versus 166.20. Break-even replacement return is 11/56. Increase incremental terminal tax to 2 and switching trails by 0.80. Assume unchanged marks through settlement and unchanged outside assets. Never use forecast returns as known inputs.

## Journal and outcome

Use [one private form](templates/decision-journal.md) per event. The owner need only confirm actual choices when known. In authorized ChatGPT save each completed form as a separate owner-only dated file with case ID, UTC timestamp and evidence links. Where secure write access is unavailable retain privately and mark sync pending. Never pass account records to a GitHub runner. Keep an independent digest receipt outside the mutable workspace.

On an authorized private host for non-account research, use the existing archive as demonstrated in [the synthetic journal check](tests/test_brief.py). Set day, kind, policy, opportunities (case ID), cutoff and note. Call archive.publish once per record. Save the returned digest independently. Use archive.retrieve by opportunity and original digest, compare downloaded bytes, and reject altered parents. A digest alone proves neither receipt time nor authorship.

Example for a fictional, non-account note on the same private host. Use a new timestamp and record for each independent follow-up.

```bash
python - "$ROOT" <<'PYTHON'
import sys
from pathlib import Path
from inv.daily.archive import publish, retrieve
from inv.ingest.point import now
root = Path(sys.argv[1])
at = now().isoformat()
record = dict(day=at[:10], kind="synthetic-review", policy="example",
              opportunities=["example-proactive"], cutoff=at, at=at,
              intent=None, model="unavailable", judgment="wait", actual=None)
pin = publish(root, record)
assert list(retrieve(root, packet=pin)) == [record]
print(pin)
PYTHON
```

At the frozen trigger, separate information completeness, reasoning against the evidence then available, feasibility and discipline of the actual decision, and incremental after-tax wealth net of operating costs versus waiting and existing policy. Unknown inputs leave economic value unknown. For an informal note do not claim authenticated forecast evidence. Then independently collect the relevant release or close, record missing or pending if unavailable and compare against the original reference. Append a separate outcome citing the parent digest. Keep actual action distinct from review, and compare identical funded paths net of costs or report local contrasts only. Qualitative notes need no paper registration. For actual numerical forecasts use the existing [lifecycle](research/LIFECYCLE.md) at their own maturity, including after exit. Do not relax registration, timing and receipt controls for formal experiments.

## Continuity pending owner approval

Keep the two existing Dec 14 one-time tasks unchanged. After approval only, check for equivalent active automations before using the existing task mechanism. Start Dec 15 on weekdays in America/New_York at 08:40 and 16:15. Require the existing private host, no paid resources, confirmed XNYS session, no completed duplicate and the authorized private folder. Morning uses mode A through market brief only. Afternoon captures independent outcomes even if morning failed. Validate official close including half days and preserve actual receipt times. Save partial failures, skip a missed prospective window, and resume only missing transfers. Verify first real runs and raw readbacks before describing unattended operation. No brokerage or paid reasoning steps.
