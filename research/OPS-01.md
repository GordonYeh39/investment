# OPS-01 • operating check, 12 December 2026

## Frozen before proxy scoring

Use [ECON-01](ECON-01.md) common period, warmup, total-return calculation, primary VTI comparison and 10 bp entry. Compare [MGC](https://investor.vanguard.com/investment-products/etfs/profile/mgc), [MGK](https://investor.vanguard.com/investment-products/etfs/profile/mgk) and [XLG](https://www.invesco.com/us/financial-products/etfs/product-detail?audienceType=Investor&ticker=XLG) as implemented mega-cap, mega growth and top-50 exposures. Also compare with QQQ. Retain all failures. Require split and distribution reconciliation. Exclude TOPT for insufficient common history. No alternative leadership cutoff or new ranking backtest.

Hypothesis for descriptive triage only, already seen market history. Does narrower exposure improve CAGR at similar risk? Use synchronized resampling of each pair's daily log gross returns for the geometric gap, 21-session circular blocks, 2,048 draws, seed zero, original elapsed years. Also measure execution difference for buy-once controls with no sales. No selection for promotion.

## Findings after lock 322d1fa

**Retain VTI as the broad US default and QQQ as a challenger.** No proxy has demonstrated five points of annual advantage at comparable risk. No need to operate all the proxies.

### Leadership evidence

- [S&P 500 Top 10](https://www.spglobal.com/spdji/en/indices/equity/sp-500-top-10-index/) and [Top 50](https://www.spglobal.com/spdji/en/indices/equity/sp-500-top-50-index/) use float cap within the parent, annual June review and quarterly share updates. [Methodology](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-us-indices.pdf) admits ranks 1–9 or 1–45 automatically, retaining incumbents through 11 or 55 respectively. Top 10 launched July 2023, earlier series backcalculated. Index levels carry no fund fee. XLG holds the Top 50 exposure at 0.20% today. Use realized ETF history including any old mandates.
- Vanguard MGC and MGK charge 0.05% each. MGC spans approximately the biggest 70% of US capitalization, MGK tilts to growth. Issuer snapshots reported 165 and 52 stocks respectively on Oct 31. Float-cap exposure subject to CRSP style and size reviews. CRSP methodology links redirected, so exact historical review timing remains unverified. [QQQ](https://www.invesco.com/qqq-etf/en/about.html) tracks 100 large non-financial Nasdaq issuers with modified cap weights, quarterly rebalancing and annual reconstitution. [Current fee](https://www.invesco.com/qqq-etf/en/home.html) 0.18%. No second expense deduction. Counts are concentration indicators, not portfolio beta.
- [iShares filing index](https://data.sec.gov/submissions/CIK0001100663.json) includes Sep 30 N-PORT records filed Nov 27. Fund holdings at delayed reporting dates cannot establish May issuer ranks. No verified complete annual vintage covers the eligible universe, share classes, exits and consideration. Exact supported years **zero**. Retain the frozen May/June rule. Await a verified panel and independent concentration mandate.
- Dec 12 15:13:09 UTC [dual screen](leadership.py), eleven candidates per source. Market cap estimates reversed Alphabet and Microsoft. [Alphabet 10-Q](https://www.sec.gov/Archives/edgar/data/1652044/000165204426000084/goog-20260930.htm) reports Oct 21 A/B/C counts of 5,888/827/5,579 million, accepted Oct 29 UTC. [B converts one-for-one into A](https://www.sec.gov/Archives/edgar/data/1652044/000165204423000016/googexhibit420q42022.htm). At Dec 11 closes, (5,888 + 827) × $268.85 + 5,579 × $264.80 gives $3.283T, above [Microsoft](https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json) Oct 22 shares × $439.91 or $3.267T. Both screens put Apple first. This resolves the class arithmetic only. A roughly 0.5% spread can be overturned by share changes. Counts predate prices, full membership and vendor independence are uncertain. No verified ranking or trade.

### Same 1,998 intervals as ECON-01

[Results](OPS-01.json) from actual US ETF prices and reinvested payouts. Net wealth per $1,000, percentage returns and risk. Interval in percentage points of **CAGR difference versus VTI**.

|Fund|USD|CAGR|Vol|Worst DD|Sharpe|95% geometric gap|
|---|---:|---:|---:|---:|---:|---:|
|VTI|3058.78|15.11|19.74|−35.00|0.67|—|
|SPY|3158.25|15.57|19.33|−33.70|0.70|−0.88 to 1.73|
|QQQ|4331.73|20.26|24.23|−35.12|0.77|−1.79 to 13.11|
|MTUM|2798.89|13.83|23.94|−34.08|0.54|−10.06 to 8.13|
|MGC|3302.66|16.23|19.72|−33.07|0.72|−0.96 to 3.12|
|MGK|3881.74|18.61|24.07|−36.02|0.71|−3.15 to 11.01|
|XLG|3371.91|16.53|20.48|−30.45|0.71|−3.25 to 6.04|

QQQ minus VTI geometric gap +5.15 points. Separately, 252 × mean daily difference +5.38 points, interval −0.55 to 11.28. Both include zero and five. Neither measures risk-adjusted alpha. Shared observations, multiple comparisons and retrospective selection preclude release. Review the fixed forward window as a family before drawing conclusions. No stopping on a good month.

QQQ terminal advantage $1,272.95 assuming identical operating costs. Charging only QQQ an illustrative extra 15 minutes/week at $50/h changes it to −$3,891.56 over 7.945 years. No such extra effort was observed. Setup, labor and shared expenses unmetered. Netting advantage exactly zero for one funded buy and no sales. Applying the lifecycle post-fee cap changes terminal values by less than $0.004 for each registration arm. No equivalence claimed for rebalancing strategies.

Reproduce with `python research/ops_01.py` and ECON-01 inputs plus matching chart files in `.research/econ/ops/{MGC,MGK,XLG}`. Reconciled split-normalized prices, MGK 5:1 Apr 21 2026 and XLG 10:1 Jul 17 2023. No retroactive current index composition.

## Model and cost disposition

Requested AI-v1 remains gpt-6.3-astra persistent. [Prior check](ECON-01.md) showed ChatGPT authentication and listed gpt-6.2-astra up to ultra. Neither current execution nor remaining allowance verified. Zero inference calls. No token bill or authenticated answer. Do not repeat the catalog check until access changes.

|Path|Incremental cash per decision / 21 / 252|Operations|
|---|---|---|
|[Codex subscription](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)|$0 only within confirmed included usage|CLI 0.172.0-alpha.2 supports ephemeral noninteractive JSON schema output. Quota read failed. SDK adds no entitlement.|
|[Standard API](https://developers.openai.com/api/docs/models/gpt-6.3-astra)|$1.62 / $34.04 / $408.43 at 16k output|Unattended possible. No key, project quota or authorized spend. Require hard per-run and cumulative limits first.|
|Manual ChatGPT|Conditional $0 within existing plan|Hands-on, context fit uncertain, no independent runtime proof. Diagnostic only.|
|Deterministic|$0 inference|No model quotas. On-demand packet, approval, settlement and upload still require operation.|

Actual Dec 12 14:37 interim packet 121,482 tokens, serialized AI-v1 request 122,596 using tiktoken 0.14 o200k_base proxy. Official tokenizer download denied, reconstructed vocabulary matched tiktoken's expected SHA-256. Server accounting and wrappers may differ. At $8/$40 per million uncached input/billed output including reasoning, 4k to 32k outputs imply $1.14–2.26 per call, $287–570/year. One full retry doubles cost, no retries or tools proposed. At the 16k assumption a five-point gross advantage breaks even at $8,169 active capital or $21,169 with 13 extra hours/year at $50. Exclude existing unrelated subscriptions. Actual incremental maintenance and setup unknown.

**Proposed diagnostic-62-v1 disabled.** One approved packet-only [App Server](https://learn.chatgpt.com/docs/app-server) turn with gpt-6.2-astra ultra, included usage only, no tools, network during reasoning, workspace context or retries. Verify allowance and isolate an empty read-only working directory before sending. Preserve server-selected settings, any model/rerouted event, thread/tokenUsage/updated, timestamps, request, schema-validated answer and digests privately. Reject rerouting or unverifiable settings. No self-identification, AI-v1 substitution or registration. [CLI](https://learn.chatgpt.com/docs/non-interactive-mode) and [SDK](https://learn.chatgpt.com/docs/codex-sdk) alone cannot resolve missing approval.

## Registration and operator steps

Proposal OPS-01. Four independent life-v1-hold arms SPY (investable market), VTI (total US), QQQ (Nasdaq proxy), MTUM (systematic). Separate $1,000 cash at the same funding close. One next-close $1,000 instruction clipped to settled cash and cost limits, 10 bp each way. Hold indefinitely, reinvest verified distributions, halt on fund change or unsupported action. No external flows, alternate instruments, leverage or resets. Compare from funding against S&P TR, beta-matched SPY, bills and monthly balanced. QQQ is a candidate against broad US wealth, no claim to exact Nasdaq TR tracking. Apply [Paper v2](PAPER-V2.md) receipt and risk checks. No AI dependency.

On the private host from the clean reviewed commit, use an owner-only ROOT outside Git. Keep registration output private. For a missed deadline use a newly reviewed future funding date.

```bash
python research/ops_rehearsal.py
python research/ops_rehearsal.py --package 2026-12-14 > "$ROOT/OPS-01-proposal.json"
python -m inv.ingest.point collect "$ROOT" --controls
python research/leadership.py "$ROOT"
# Only on eligible post-funding mornings, once per independently verified Book
python -m inv.daily.controls "$ROOT" "$PACKET" "$PIN" "$SYMBOL" "$PRIOR"
# Independently after close
python -m inv.ingest.point outcome "$ROOT" --controls
```

1. Independent reviewer must sign scope, conflicts, identity, disposition and time. Receipt authority must bind the proposal digest, code, mandate, all 252 reporting prefixes per arm and controls **before Dec 14 09:30 ET**. No registration from local files. No authority connected yet.
2. Start 08:40 ET (13:40 UTC), freeze strictly before 09:00. Choose the validated packet and SHA. Record blocked cases. At funding close verify prices, 252 warmup factors and $1,000 cash Book independently. First eligible target Dec 15. Before each open verify prior marked Book, exact control instructions including zero orders, packet and batch digests, independent acceptance time. Missing decision is a gap.
3. After official close plus publication delay, normally 16:15 ET, verify raw outcome, price continuity, actions and timing before next open. Use [settle_lifecycle](../src/inv/daily/observed.py) with signed prefix, batches, packets, warmup, opening prices, pinned observation sequence and external trust. Require verify_inputs for every mark including day one, BatchProof for reports. Archive daily rows, trusted Books, forecast states, reports and gaps via [date index](LIFECYCLE.md). Upload immutable files and manifest to the private session partition and verify downloaded SHA-256. No unattended connector.
4. Portfolio review at 252 returns, Dec 15 2027 on current calendar. Entry forecasts mature separately 252 sessions after first purchase. Descriptive checkpoints only. Stop on missing receipts, changed calendar or stale data for review. No AI package before verified inference.

**Rehearsal only.** Nov 30 funding through Dec 11, nine reconstructed sessions, one modeled buy then eight holds each. NAV SPY $953.48, VTI $955.14, QQQ $955.22, MTUM $963.25 versus index $962.73. Entry forecasts remain pending. No forward or investor observations.

## Dec 13 governance check · no launch

Formal registration is a project evidence rule. Consent to submit four mandates is on file. No independent reviewer or independent receipt authority has accepted responsibility. A reviewer must identify themselves, disclose conflicts, check the frozen risk, funding, evidence and control conventions and sign a dated disposition. A separate trusted verifier must bind the signed package, prior books, decision arrivals and observation hashes to independently recorded times. A local tag, this agent or code CI cannot supply that independence. Funding marks and warmup verification are future requirements, not evidence of a failed trade. If the registration window closes, retain the gap and prepare a new prospective start.

**Optional exploratory observation proposal, pending separate consent.** Authorize EXP-OBS-01 only, four $1,000 USD paper-only paths (SPY, VTI, QQQ, MTUM), with the same funding close, next-close sizing, settled-cash clip, distribution treatment, costs and references as OPS-01. Start at the first eligible session after consent and verified recording readiness. Before opening, publish the immutable plan and record server acceptance times privately. Record the starting cash and verified close independently. Freeze each later instruction including inactivity before open and preserve the separate after-close packet. Reject late or revised inputs, log gaps, never reconstruct an order. Retain every mark, loss and failed decision. Use the existing accounting kernel only for explicitly exploratory diagnostics. Keep a separate evidence namespace and never pass self-receipts into formal forward settlement. No conversion to registered results, even after later review. No new scheduling or model calls. Current formal engine requires external trust. This proposal would permit collecting unregistered observations and calculating diagnostic marks only.
