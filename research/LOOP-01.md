# LOOP-01 · What would change the Salesforce assessment?

12 Dec 2026 UTC. **Keep CRM on watch.** This is a later filing review of the [existing question](discovery/2026-12-12.md), independent of any model turn. The December 2 filing date does not make today's extraction part of the earlier compact input.

## Revenue growth held up better than cash conversion

Using [Salesforce's 10-Q](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000260/crm-20261031.htm) and [SEC company facts](https://data.sec.gov/api/xbrl/companyfacts/CIK0001108524.json), reconcile the three and nine months ending October 31 to the same periods a year earlier. USD millions. Free cash flow (FCF) equals operating cash flow less purchases of property and equipment.

|Measure|Quarter 2025|Quarter 2026|Nine months 2025|Nine months 2026|
|---|---:|---:|---:|---:|
|Revenue|10,259|11,630|30,324|34,108|
|Operating margin|21.33%|22.85%|21.31%|21.51%|
|Operating cash flow|2,316|1,634|9,532|9,604|
|Capital expenditure|139|168|453|484|
|FCF|2,177|1,466|9,079|9,120|
|FCF margin|21.22%|12.61%|29.94%|26.74%|

- **Sales.** Revenue rose 13.36%. Management attributes approximately $470m to Informatica (MD&A p.38), about 34% of the $1,371m increase. Removing that contribution leaves 8.78% growth, still exposed to currency and other acquisitions. Fully organic growth remains unknown.
- **Contrary evidence.** Quarterly FCF fell 32.66% while nine-month FCF rose 0.45%. Quarterly cash generation weakened even though reported operating margin improved. Working capital timing is plausible. The filing alone cannot establish persistence or explain the stock decline.
- **Reconciliation.** The year-over-year change in cash flow from unearned revenue was −$407m and prepaid/other assets −$242m. All other operating adjustments and net income together contributed −$33m. The resulting −$682m operating cash change plus $29m more capex reconciles to −$711m FCF. These are contributions to the difference, not separate causal effects. Stock compensation added back rose from $819m to $990m. Check dilution before treating cash flow as per-share wealth.
- **Next falsifiable check.** Retain the earlier rule. Reopen research only if FY27 Q4 revenue reaches $12.14bn and FCF exceeds $5,323m. Prior Q4 equals [FY26](https://www.sec.gov/Archives/edgar/data/1108524/000110852426000060/crm-20260131.htm) operating cash $14,996m less capex $594m less nine-month FCF $9,079m. Check both on the first comparable filing. Missing or restated data requires reconciliation. Even a pass only reopens comparison with QUAL. No automatic purchase or forecast of outperformance.

Reproduce with `python research/crm_bridge.py` using the authorized cached SEC CRM-facts JSON. The [script](crm_bridge.py) restricts issuer, accession, USD unit and reporting periods. Both quarters reconcile to the signed statement items. Full 10-Q retrieved Dec 12 20:23:29 UTC. Original local facts cache retrieval time unknown. Prior two packet cutoffs cover the **same** Dec 11 close. The private research revision links to both and preserves the earlier watch unchanged.

## Operating decision before the next observation

Daily collection, valuation eligibility and [source frequencies](INTEL-01.md) remain independent of model use. Reuse statements until a filing, amendment or material issuer correction. Refresh market-cap screens at new market observations, retain raw class differences. Borrow, financing and synchronized derivative quotes remain unavailable. No change to leadership ranks, strategy controls or December pilot.

Before observing future results, flag an event review when a covered issuer files a new 10-Q, 10-K, material 8-K or amendment affecting a watch, publishes changed guidance, or a verified policy or macro release contradicts a recorded assumption. Also flag data corrections affecting a decision. Check stable event ID, changed content, publication and first observation. Group related items in one review. Repeated headlines, changed metadata and first ticker coverage alone do not trigger research. These flags grant no inference allowance. Compare missed material evidence, citation validity, follow-up resolution and human effort at weekly review. Do not infer causal value from the number of alerts.

Two single-use task requests target Dec 14 13:40 and 21:15 UTC (08:40 and 16:15 New York). No recurring job. Requires a reachable private host, reviewed checkout, accurate clock, public network and authorized Drive. Use an owner-only root outside Git. Verify earlier history or log partial coverage. Run the [on-demand commands](INTEL-01.md) with --controls. Freeze strictly before 09:00 ET. Observe close independently after publication. Check distributions and splits. Keep partial attempts and hashes. Never recreate missed observations. A scheduled request cannot guarantee runtime access or punctual execution.

OPS-01 registration remains pinned to 3656379. A reviewer must independently sign the mandate and a trusted verifier must accept the registration before 09:30 ET on funding day. No verified disposition or authority located. Dec 14 can only be a funding mark if those gates pass. No marks, orders or outstanding forecasts are inferred from the unsigned package.

## Inference gate and unapproved alternative

Existing consent covers exactly one subscription-included 6.2 ultra diagnostic, no paid credits. [Official credit rules](https://help.openai.com/en/articles/12642688-using-credits-for-flexible-usage-in-chatgpt-personal-plans) allow automatic draws after included usage. Automatic reload controls purchases. An instruction cannot reserve allowance. No supported atomic included-only reservation established. Prior account reads failed. No new model call, output or quality measurement. An authenticated thread and token usage events cannot establish zero marginal charge in advance.

**Proposal only.** Separate diagnostic-api-63-v1, [gpt-6.3-astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) fixed max, Standard, [POST /v1/responses](https://developers.openai.com/api/reference/resources/responses/methods/create), restricted project bearer key in a private secret store with model and endpoint access. No verified API entitlement. Never reuse ChatGPT login credentials. One request, no tools or retries, store false, strict Research JSON schema, no extended cache retention, input preflight at most 30,000 tokens including schema, max_output_tokens 10,000 including reasoning. Reject a truncated result. This proposal leaves AI-v1 unchanged.

- 25,593 proxy tokens plus 470 schema tokens, excluding server framing. At $8/$40 per million, estimated input $0.209, maximum output $0.40. At 30k input the standard base estimate is $0.64 total. Allow for possible cache-write charges. Request at most **$1 once**, only if enforceable. [Key/project hard limits](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform) can lag, alerts only notify and [prepaid balances](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing) can overrun. Require an isolated key, confirmed model pricing and independently bounded request before use. No credits purchased.
- At 26,063 input and 10k output, illustrative $153.34 for 252 vs $14.60–21.91 for 24–36 calls annually, before special charges. No recurring spend approved. Under the earlier 16k output scenario, [economics](../src/inv/daily/economics.py) estimated $183.28/year more for daily versus 36 calls, requiring about $3,666 of active capital just to recover the difference at five points. Neither call frequency nor response quality has been established.
- Actual investment turns zero. No additional paid service ordered. Attributed subscription, usage bill, storage, data, compute, development hours and maintenance minutes remain unmeasured. Record one-time effort separately.

**Claim check for the first answer.** Reopen each cited packet row by digest and offset. Verify issuer, period, units, availability, signs, comparisons and counterevidence. Reject unsupported facts even with valid references. The frozen compact input lacks the full acquisition bridge. Its absence must lead to a question, never a claimed observation from that input. Retain raw output and independent review separately. No second call for a context comparison.
