# INTEL-01 · Research context and runtime

12 Dec 2026 UTC. **Collect regardless of model availability.** The previous [OPS-01](OPS-01.md) code, mandate and unsigned proposal remain pinned. The approved experiment is one included-usage diagnostic, never a forward action. The new reader has no outcome or account dependency.

## What the archive means

All paths below are private under the [point-in-time root](POINT-IN-TIME.md). Index by XNYS session in `01_DAILY/YYYY/MM/YYYY-MM-DD`. Timestamps are UTC. Saturday interim packets remain Saturday evidence.

|Layer|Canonical record and join|
|---|---|
|A Observations|Packet manifest retains permitted content or metadata, source, URL, response hash where available, first seen, retrieved and publication times. No claim of complete raw documents.|
|B Normalized facts|Validated manifest content with units in the projection. Index points to the exact packet digest and row offset. Prices and adjusted changes use the stated close session.|
|C Events|Index event ID hashes source identity. Same URL revisions retain parent content hash. Observation ref also binds content and retrieval. Multiple publishers may describe one event. Only exact repeats collapse.|
|D Indicators|Sector and selected-stock breadth reference every underlying daily return. Not whole-market breadth. Split-normalized return, volume, actions, VIX and rate observations retain their units.|
|E Research|Dated research-note records reference observations and opportunity IDs. Preserve contrary evidence and review trigger. For approved theses use [lifecycle parents and forecasts](LIFECYCLE.md). No automatic creation of predictions.|
|F Model|Immutable input bytes under input digest, separate diagnostic attempt referencing the projection. Runtime and raw answer fields are independent of source facts.|
|G Outcomes|Collect separately. Only verified marks, decisions and matured forecasts feed evaluation. No retrospective fills.|

Only source observations available at cutoff enter the projection. A publication date alone cannot advance availability. `new` refers to first coverage, `changed` to content revision. Neither necessarily implies a new economic event. Price history before the first observation remains retrospective. No authorized portfolio or active paper book in this diagnostic. Private content is excluded, so personal exposure, holdings and overlap are unresolved.

## Source selection and scope

Reuse [existing feeds](../src/inv/ingest/point_sources.py). No new subscription or paid request. Providers may restrict retention, redistribution and automation. Verify rights before expanding access.

|Purpose and affected research|Source and cadence|Reliability, vintage and gaps|
|---|---|---|
|Relative strength, liquidity, leadership and risk for passive, trend and factor controls|Daily ETF, equity and index closes, volume and distributions via Yahoo chart. [Cboe VIX](https://www.cboe.com/tradable_products/vix/vix_historical_data/) daily. Indicative bars only in window.|Secondary chart data can revise. Prior closes and actions require reconciliation. Daily bars cannot show executable spreads. Two [leader screens](ECON-01.md) are discovery only.|
|Earnings, fundamentals, per-share valuation and guidance for stock selection|[SEC submissions and XBRL](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) on filing, issuer release excerpts and Nasdaq earnings calendar premarket.|Filings are authoritative as filed. Only metadata and bounded excerpts here. Need as-filed period, accession, acceptance and units for revenue, cash flow, balance sheets and shares. No complete statements, analyst vintages or reliable surprise estimates.|
|Discount rates, credit pressure, growth and cash carry|[FRED](https://fred.stlouisfed.org/) DTB3, DGS10, high-yield spread and [Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates) daily. [BLS](https://www.bls.gov/schedule/) and [FOMC](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) calendars at capture.|Use actual publication lag. Calendar fragments are reminders. No full inflation, employment or GDP release vintages. Use [ALFRED](https://alfred.stlouisfed.org/) for vintage checks before historical macro tests.|
|Company, industry and policy catalysts, challenge existing theses|Fed, EIA, SEC, BLS, NY Fed, market and business RSS each session or on material events. Discussion feeds for leads only.|Agency statement, journalistic headline and unverified opinion carry different weight. Headlines may rotate, repeat or be corrected. Ticker extraction is tentative. No licensed consensus or quantitative sentiment signal.|
|Hedges, options and short feasibility|Event-specific authorized bid/ask, strike, expiry, IV, Greeks, volume, OI, deliverable, borrow and financing at proposed execution.|Isolated quotes in ECON-01. No verified continuous point-in-time chain or borrow. Block those arms.|
|Capital, cash, incumbent and funded intervention|Optional private snapshot each session, dated transactions and valuations for matched outcomes.|[Performance contract](PERFORMANCE.md). A missing history blocks affected comparisons only. No external model access to holdings.|

## On-demand workflow

On the private host with synced clock, owner-only absolute ROOT outside Git and pinned dependencies. Dec 14 start 08:40 New York (13:40 UTC), freeze before 09:00, obtain independent acceptance before 09:30. Use XNYS holiday, DST and early close conventions. No scheduling enabled.

```bash
python -m inv.ingest.point collect "$ROOT" --controls
# Use the exact reported path and SHA, pinned independently
python -m inv.daily.intelligence "$ROOT" "$PACKET" "$PIN"
python -m inv.daily.archive "$ROOT" --start 2026-12-14 --end 2026-12-14 --entity CRM --source release
python -m inv.daily.archive "$ROOT" --experiment INTEL-01 --policy context-v1 --cutoff "$CUTOFF"
# After actual close and publication, independent of every previous step
python -m inv.ingest.point outcome "$ROOT" --controls
```

Also filter by --category, --event, --model, --opportunity or --state. Model lookup includes blocked thread setups. Inspect status before counting runs. For recovery verify each manifest hash, load the original packet with its independently pinned digest, rerun project and compare both index and input digests. Publish new versions only. Upload private payloads then manifests and verify actual downloads. No automatic replication. Use [registered control procedure](OPS-01.md) separately. Keep the approved registration tree at 3656379 for review. A different engine requires a new signed package.

## One-call gate

[App Server](https://learn.chatgpt.com/docs/app-server) via existing [ChatGPT login](https://learn.chatgpt.com/docs/auth). Version 0.172.0-alpha.2. Python starts an ephemeral empty-directory read-only thread with shell, plugins, apps, memories, multi-agent, web search and unified execution disabled. Check the resolved provider, model, effort, sandbox and MCP inventory. Subscription-only diagnostic uses [gpt-6.2-astra](https://developers.openai.com/api/docs/models/gpt-6.2-astra) ultra per CLI availability. AI-v1 stays pinned to 6.3 persistent. CLI/SDK share entitlement constraints. No API fallback.

`--check-runtime` exercises only the authenticated setup and records the denial. Do not rerun without changed conditions. The separate research schema uses the existing generate(bytes) and verified_settings interface. After the host can independently confirm included-only billing, pass CodexDiagnostic(authorize=...) to diagnostic. The trusted callback must atomically reserve the single approved input digest and refuse any retry, credit draw or unknown overage. No local approval flag, provider self-description or model assertion proves billing. Timeout 30s setup, 600s turn. Reject reroutes, unexpected tools, mismatched turns, malformed JSON, absent fields and unknown or wrongly timed citations. Schema checks cannot establish semantic truth. Preserve raw output and hash, usage notifications and actual costs if supplied. No inference means no quality comparison.

Both account reads previously failed −32603. No supported per-turn $0 cap in installed schemas. [Plan terms](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) do not establish remaining allowance. Alternative [official API](https://developers.openai.com/api/docs/models/gpt-6.3-astra) requires authorized project key, exact model entitlement, persistent mode without fixed effort, explicit billing cap and separate approval. Published API context 1,050,000 with 922,000 input and 128,000 output maxima does not establish CLI limits.

## Operational evidence and limits

- Reprocessed 14:37:03 and 15:15:20 UTC weekend packets. Observed request slots 100/102 and 102/104 including two explicit gaps (portfolio and indicative bars). 314/316 and 316/318 manifest rows captured in 44.19s and 43.80s. Denominators reflect recorded slots, not a guarantee of publisher completeness. Five duplicate items each (1.58% and 1.57%). Feed counts, older FRED observations, redundant URLs and private fields stay outside the request. Retained 269 and 271 evidence rows including all unique headlines and full captured calendar snippets.
- All 634 row pointers resolved. Both CRM issuer records retrieved by event, date, company, category and cutoff. Watch question only. [Issuer filing](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000258/0001108524-26-000258.txt) raised the guidance midpoint while recent returns were negative. Check acquisition-adjusted growth, cash conversion and timestamped expectations before assigning cause. Neither the second capture nor its newly covered VTI/QQQ prices supply a second market session.
- SPY rose about 0.25% while only 13/30 selected stocks and 6/11 sectors rose. Check breadth again after the next verified close. No trade or statistical conclusion. No forward marks or signed receipts. Restored seven files plus two original packets from Drive and reproduced both inputs and indexes. Separate linked research note read back identically.
- 20:09:14 UTC authenticated OpenAI thread returned 6.2 ultra. BLOCKED before turn/start. Zero investment inference calls. Cost per useful model answer undefined. Full prior request 122,596 versus 25,593 projected tokens on the same packet (−79.1%, o200k proxy, different tasks, excludes schema overhead). Later projection 25,838. At illustrative $8/$40 per million plus 16k billed output, about $0.845 per run, $212.88 for 252 or $20.27–30.41 for 24–36 event-driven calls. Zero model cost for deterministic monitoring. No extra paid services. Actual subscription allocation, compute, storage and labor unknown. Keep setup separate in [economics](../src/inv/daily/economics.py). Shorter context has no demonstrated decision benefit. Compare omissions, contrary evidence, citation validity, reasoning and billed usage on the same packet only after authorization for matched calls.
