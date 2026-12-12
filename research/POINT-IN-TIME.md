# Point-in-time investment dataset v1

**Collect even on a BLOCKED decision day.** No model, strategy approval, brokerage login or paper ledger is required. A frozen observation means the collector saw it by the stated time. It does not certify that a feed was complete or that a publisher was correct.

## First run and daily operation

Use the [development environment](../README.md#development-checks) on a private host with an accurate clock. From the checkout root, choose an absolute, owner-only directory outside all Git trees. Keep the same root across runs. Do not run from public CI. Operation is manual.

```bash
ROOT="$HOME/investment-pit"
python -m inv.ingest.point collect "$ROOT"
```

This prints the packet path and SHA-256. Preserve the digest separately in a trusted private log. For an optional authorized [Current](daily/CURRENT.md) file add `--portfolio /absolute/private/current.json`. No account IDs. The input must pass the existing local read protections and be observed since the previous close. Missing or stale inputs leave a gap. Any packet containing that record must remain entirely private.

| New York | UTC winter / summer | On-demand action |
|---|---|---|
| 08:40–09:00 | 13:40–14:00 / 12:40–13:00 | Start collection at 08:40. Freeze strictly before 09:00. |
| After freeze, before 09:30 | before 14:30 / 13:30 | Review coverage, select one immutable pin and submit the same input to each version. No approval means no eligible decision. |
| After official close and publication | typically 21:15 / 20:15 | Run outcome independently. For early closes use actual XNYS close plus publication delay. |

For **Monday Dec 14, 2026**, start 13:40 UTC. Previous nominal boundary is Fri Dec 11 14:00 UTC. Include weekend developments. The actual capture cutoff may be earlier than 09:00. News after that instant belongs to a subsequent packet. A discretionary refresh before the deadline creates another pin. Choose the last complete eligible freeze before inference and never select by return. If the run crosses the deadline, use it for research only. The exchange calendar handles weekends, holidays, DST and early closes. Outside the collection window the label is **interim**, including Saturday. No retrospective promotion.

Scheduling proposal only, **disabled**. On a private host use America/New_York, weekdays at 08:40 with an XNYS session-day guard, then one independent close-plus-15-minute trigger. Check delays manually. Do not install timers or use a public artifact store. No uptime or off-host recovery guarantee.

## Research and replay

Substitute the printed path and independently retained pin. Replay is diagnostic even when the input was originally prospective.

```bash
python -m inv.daily.packet replay "$FILE" "$PIN" "$ROOT/decisions"
python -m inv.daily.packet replay "$FILE" "$PIN" "$ROOT/decisions" --policy approved-v2.md --version AI-v2
# Only for an eligible packet before that session opens
python -m inv.daily.packet research "$FILE" "$PIN" "$ROOT/decisions"
```

The CLI validates one input and writes a **BLOCKED** request without an authenticated provider. It does not call a model. [research()](../src/inv/daily/packet.py) accepts an independently verified runtime, passes a serialized packet, policy prompt and optional prior paper state, and returns the log and any pending ledger. Use trusted policy text only. The runtime must have no tools, network retrieval, later outcomes, previous answers or shared conversation memory. Mount only the selected input in inference. This is a deployment requirement, not a sandbox implemented by the module. Preserve the returned record privately including actual model and effort, answer, timestamps, reviewed universe, rejected ideas and abstentions. A response cannot register or settle itself. Require [Paper v2](PAPER-V2.md) approval, policy binding and independent receipts. A newer model may know later history. Never report diagnostic replay as unseen evidence.

## Close and feedback

```bash
python -m inv.ingest.point outcome "$ROOT"
```

This records the latest completed session, even without a decision. It never opens a portfolio. A weekend outcome for Friday is independent of the packet for Monday. Keep incomplete attempts. Recollect if the source has not yet published. Do not infer an unavailable price. [factors and advance](../src/inv/daily/observed.py) join a pinned outcome to the existing settlement path only with a verified prior return panel, eligible pending ledger, Plan pin and external trust provider. Use the approved 252-session history, including the chosen instruments. Check ex-dividend adjustments, quarantine unreviewed actions and accrue lagged DTB3. Keep the prior panel, original sources and day-specific receipt together. Missing data or approval blocks settlement only.

## Evidence and limitations

* Separate information, decisions and outcomes directories. Timestamped subdirectories contain compact JSON and SHA-256. The manifest embeds permitted values and source metadata for offline replay. Response hashes cover received bodies, content hashes cover canonical selected observations. Full publisher articles, SEC submission archives and brokerage data are not mirrored. Do not redistribute restricted content. Files are exclusive-create and read-only. This detects edits with a trusted external pin but cannot prevent an administrator replacing both files. Partial journals are never model inputs.
* Identity, URL, topic, retrieval, first observation of the content version, publication if supplied, prior hash and change flag travel with the record. Missing timestamps stay null. SEC acceptance, price date, FRED observation date and HTTP modification are distinct from publication. A changed extract may reflect parsing, adjustment or data revision. Inspect original and later versions before calling it an issuer correction. Old snapshots remain unchanged.
* Start with the prior session's actual premarket cutoff when present, otherwise its nominal deadline with a coverage gap. Carry newly observed in-window items that rotated off feeds. Older context is retained. News feeds are capped at 60 entries each, submissions at 12 relevant forms per issuer since ten days before the boundary. A missing session or a rapidly rotating feed can leave gaps. No historical completeness, social representativeness or intraday sentiment score is assumed.
* [Source list and parsers](../src/inv/ingest/point_sources.py) cover 50 prior-close instruments and S&P TR, 1/5/21-session adjusted returns and volume, Cboe VIX, FRED bill/yield/credit observations, Treasury bills, Fed, BLS, NY Fed research, EIA, market headlines, limited Hacker News discussion, Nasdaq earnings calendar, SEC submissions and selected earnings guidance excerpts. Premarket probes are indicative SPY, IWM and NVDA only. Sparse timestamped quotes may be delayed. SEC access is sequential and throttled. HTTP 429 pauses that host. Recheck provider terms before unattended use.
