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
