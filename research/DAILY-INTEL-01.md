# DAILY-INTEL-01 · incremental research value

Preserve [both mandates](PERSONAL-V3.md). Keep public observations independent of account state. Do not trade on this question. Each review needs a distinct frozen record. No daily inference requirement, paid authorization or recurring schedule.

## First question · xlk-relative-01

Does technology leadership persist over the next five close-to-close sessions despite weaker trailing-month performance? XLK versus S&P 500 total return tests a sector tilt relevant to the next contribution or a finite-capital replacement. Neither an individual semiconductor thesis nor a signal to rotate follows from one ETF spread.

1. Passive comparator is continued broad exposure. The simple Python forecast uses the sign of the trailing 21-session adjusted return difference at cutoff. It tests continuation over a month of context, without tuning. It is not a validated investment rule. Report the one- and five-session differences as counterevidence.
2. For an authorized, isolated model run, supply the same evidence, source times and omissions. Ask whether a recent reversal has a corroborated driver. Require a contrary reading, citation checks, uncertainty, invalidation and outperform, underperform, tie or abstain. Compare against the original Python sign. Unsupported narrative or restatement adds no value. Review issuer filings and dates before crediting expectation changes. Never treat commentary as consensus.
3. Starting at the target session close, compound five subsequent daily gross returns separately including distributions. Score the sign of XLK minus index total return. A positive XLK return can still underperform. Keep abstentions and absent requests separate. Report both-right, both-wrong, improved and worsened calls at maturity. Keep missing cases in the denominator for coverage, outside accuracy. Never infer wealth impact from forecast accuracy. Only a funded V3 comparison can address that.

## What actually works

[Collection](POINT-IN-TIME.md) → [validated evidence and omissions](INTEL-01.md) → [question and local comparison](../src/inv/daily/relative.py) → independent outcome packets. Reuse archive.publish/retrieve, Forecast dates, Finding citations and observed.factors checks. Lifecycle.score scores absolute direction, so do not feed relative forecasts to it. Keep existing accounting versions unchanged.

On the private host, select the reviewed packet and independent digest from collection with controls. For an eligible pre-open question run the following with ROOT, PACKET and PIN already set.

```bash
python - "$ROOT" "$PACKET" "$PIN" <<'PY'
from pathlib import Path
import sys
from inv.daily.relative import seal
print(seal(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]))
PY
```

For a weekend rehearsal only, pass interim=True. Rehearsal cannot accept a forward answer. No inference is invoked. Each approved answer must link the original question and exact context. The optional attach function checks model settings, request times and cited observation IDs. It does not prove authentication, entitlement, source support or receipt. Keep raw request and response separately. Never count unverified local records as independent evidence. No active forward task exists in the sealed API runtime. INTEL-01's legacy diagnostic prompt is not a new model authorization.

Collect outcomes with `python -m inv.ingest.point outcome "$ROOT" --controls` after each close independently. Retrieve the original via `case, = retrieve(root, packet=question_pin)`. Call `record_result(root, case, outcomes, answer=None)` with ISO date → (Path, pinned digest) for all six closes. Use the separately restored answer only if one exists. Do not substitute later revisions or use an incomplete subset. Before maturity return pending. Missing sessions remain missing. Late packets, corporate action exceptions, discontinuities and invalid pins block scoring. Existing observed.factors also requires bill and reference inputs. Retain failures for review. Sync privately and verify downloads separately.

Check data freshness and factual omissions daily. Use 1–5 sessions for event reactions, 5–21 for leadership, 1–3 months or a specified filing for durable theses. Freeze each separately. Do not recycle an overlapping sample as independent confirmation.

## Dec 13 UTC · interim evidence only

Weekend packet targeting Dec 14, closed at 22:44:14 UTC. 102/104 feeds, 362/364 slots, 317 projected rows. No private portfolio or indicative premarket quote. All 46 new identities and five changes were RSS. One newly covered item predates the window. No new issuer financial results established. Continue [CRM](LOOP-01.md) until comparable disclosure. Latest paired Dec 10 yield/spread changes were both positive, no new divergence inference.

Python baseline negative at this interim cutoff. Five-session spread positive. VIX and sector breadth provide context only. No consensus revisions, reliable positioning or flow attribution. Private packet, index, context and question downloaded byte-identically. No model call or forecast performance. Monday requires a fresh eligible packet. The two single-use collection tasks cover only one session. Later closes require independent on-demand collection. Sync remains manual.
