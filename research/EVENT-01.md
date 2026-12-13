# EVENT-01 · What should survive financial news screening?

13 December 2026 UTC. Offline diagnostic. The [synthetic request](runtime/README.md) established connectivity only. No model ran on this set. No prospective evidence.

## One headline, different policy decisions

Two [Federal Reserve statements](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm) used the same headline. October 28 held the funds target at 3.75–4.00%. [December 9](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm) raised it 25 bp to 4.00–4.25%. The [projections](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209b.htm) were a distinct release on the same date. Deduplicate identical URL and content pairs across feeds. Keep distinct releases and changed content. The statement bodies were checked on December 13 after the original diagnostic cutoff.

Across Dec 8–10, [three-month bill discount rates](https://fred.stlouisfed.org/series/DTB3) fell 1 bp, [ten-year yields](https://fred.stlouisfed.org/series/DGS10) fell 8 bp and [high-yield spreads](https://fred.stlouisfed.org/series/BAMLH0A0HYM2) widened 16 bp. These series have different conventions. A higher policy target alone cannot establish an increase in long yields. Lower Treasury yields and wider spreads can give conflicting signals for refinancing risk. The window includes other news and does not identify a policy effect.

At the first common dated observation on or after December 14, check whether the ten-year yield remains below its Dec 10 level and spreads above theirs. Otherwise close the divergence watch. Wait for both releases. No position or change to the [issuer cash flow test](LOOP-01.md).

## Offline baseline

One deliberately difficult 19-record slice of a real weekend information packet. Cases cover announcements, guidance raised and reaffirmed, filings, splits, dividends, policy news, repeated releases, ambiguity and unrelated discussion. Cross-check filings against [EDGAR submissions](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) and named companies against [SEC tickers](https://www.sec.gov/files/company_tickers.json). This is an extraction test, not a point-in-time historical universe. The original evidence and later label checks stay separate.

|Measure|Python|Model|
|---|---:|---|
|Event class|17/19|Pending|
|Exact issuer ticker set, including empty sets|14/19|Pending|
|Material items routed away from review|1/13|Pending|
|Offset, digest and observation time preserved|19/19|Pending|

The rule missed a reaffirmation expressed as backing a revenue goal. Another headline named companies only to exclude them. Five issuer sets were incomplete. Median warm processing took about 0.096 ms for all 19 over 101 in-memory runs, excluding I/O. The rules and labels used the same examples. Independent label adjudication and unseen examples are required before any quality claim.

Keep structured filing types, actions, evidence pointers and exact duplicates deterministic. Compare one light-model batch on the same records only after label review and separate authorization. Require intact provenance, no additional material misses and better issuer identification. Recheck gains on later untouched data before recurring use. Human interpretation and ambiguous items must remain reviewable.

## Monthly planning only

With [published prices](https://developers.openai.com/api/docs/pricing), 4,448 estimated input tokens plus 2,048 output at $0.75/$4.50 per million cost about $0.0126 per batch. This excludes schema overhead. A proposed one-off test would cap at 6,000 input and 3,000 output, about $0.018 for generation. No funded slot. No extrapolation from the synthetic example.

A $5 monthly ceiling could allocate $0.50 to lightweight batches, $3.20 to at most five material research calls, $0.64 for one exceptional failure review and leave $0.66 unused. Trigger review on material guidance changes, conflicting primary evidence or a thesis threshold crossing. Repeated headlines alone do not qualify. Keep deterministic capture every session. Daily deep generation at the same $0.64 ceiling for 21 sessions would cost up to $13.44.

At $60 per year, five points of incremental return would require $1,200 of active capital merely to cover that expense. Include trading costs once in NAV. Track runner minutes, data, storage, subscription allocation and human time separately. Actual marginal charges and labor remain unknown. Do not enable monthly spending without explicit authority and persistent enforcement.

## Dec 13 follow-up · one blind batch

The sections above preserve the earlier offline checkpoint. Before viewing predictions, rechecked the frozen sample against actions, four SEC form/item records, Fed release identities and issuer mentions. No labels changed. Engineering adjudication only. The prompt gave category names and guidance on reaffirmations, but no gold rows. Same examples as development, no generalization claim.

|Frozen measure|Python|Mini|
|---|---:|---:|
|Class|17/19|13/19|
|Exact issuer set including empty|14/19|12/19|
|Material sent to review|12/13|11/13|
|Nonmaterial sent to review|0/6|2/6|
|Exact offsets, hashes and first observations|19/19|19/19|

Review rejects duplicate, price, commentary and unrelated labels. Ambiguity stays reviewable. One correctly preserved citation can still support a wrong answer.

* Both missed an implicit revenue target reaffirmation. Mini also discarded explicit unchanged guidance. Treat both as leads until confirmed by primary sources.
* Two duplicate policy releases passed Mini as new macro events. All five policy rows contained an institution in an issuer-ticker field. Keep deterministic identity and typed fields. Distinct statement dates still matter.
* An Item 2.02 filing retained the correct general form but lost its earnings subtype. Keep structured filing precedence.
* Both missed an unnamed target. Mini asserted an unsupported ticker there and another in place of two named issuers. On the five issuer sets Python missed, Mini recovered four. This post-hoc subset motivates checking an issuer alias map, without treating an inferred ticker as evidence.

One completed batch took 5.93 seconds at the API boundary, 4,569 input and 1,521 output tokens. Standard generation estimate $0.01027125 or $0.000541 per event. No measured incremental advantage for full-batch replacement.

### Next observation rule

Archive all permitted evidence first. Keep actions, filings, URL plus content identity and date/version checks deterministic. Queue guidance including maintained targets, conflicts, exclusions and unresolved names for source review. Never discard an item solely on a semantic label. On each new packet audit the smallest SHA-256 of packet digest plus record ID in each nonempty accepted and rejected group, independent of rule confidence. Log omissions against untouched evidence. No recurring model calls. Reconsider narrow semantic assistance only with new held-out labels and no additional material misses.

Deep research should require a thesis trigger, conflicting primary evidence or material guidance. A separate historical diagnostic exhausted its output allowance entirely on reasoning. There was no final answer to assess, no forecast and no action. Preserve the failed configuration. A future separately authorized question should narrow scope before increasing spend. Continue the paired rates/credit watch and [CRM test](LOOP-01.md) unchanged.

## Dec 13 · Monitoring beyond the benchmark

On the archived weekend packet, excluded the original cases and checked the lowest SHA-256 of packet digest plus content digest in each RSS routing group. Of 212 other title observations, 29 were retained and 183 filtered. The retained sample concerned Fed task-force organization, which alone establishes no policy-rate change. The filtered commentary identified Bloom Energy without a supplied symbol. Preserve these review leads for subtype and issuer checks. This is an audit of prior inputs, not a new session or held-out score. Leave all 19 gold rows and both predictions unchanged. Require newly observed, independently adjudicated examples for any new paid comparison.

## Dec 13 · A new headline can describe an old target

At 10:44 UTC an interim check of six rolling feeds recovered five usable responses, 70 unchanged items and 15 newly covered items. Discussion returned HTTP 200 with no usable parsed result. Rules routed three to earnings review and twelve to commentary. The hash sample from each group identified an earnings transcript and a retirement-contribution article respectively. Neither sample exposed the following failure. It surfaced through separate scrutiny of target language.

The frozen rule classified an issuer return-target increase as commentary. [KeyCorp's Dec 7 Form 8-K](https://www.sec.gov/Archives/edgar/data/91576/000009157626000026/key-20261207.htm) furnished [Exhibit 99.1, slide 2](https://www.sec.gov/Archives/edgar/data/91576/000009157626000026/goldmansachsconferencepr.htm). Management changed its Q4 2027 target for return on average tangible common equity from continuing operations from 15%+ to 17–19%. This is a forward non-GAAP operating target. The original disclosure predates the headline. No fresh catalyst, shareholder return forecast or verified deposit surprise follows from it.

At the next earnings disclosure, look for revised targets and separate recurring earnings from changes in tangible equity and selected items. Keep the original target until like-for-like Q4 2027 results. Retain this as a discovered failure outside the investment universe, excluded from independent test scoring. Leave EVENT-01 and the mandate unchanged.
