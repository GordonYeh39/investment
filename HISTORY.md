> Archived experiment. All index cohort and paper fields below are retrospective. See [current protocol](VALIDATION.md).

# SPY dividend study · 2000 to December 10, 2026

[Machine-readable results](evidence/spy-2026-12-10.json) · [Hosted portfolio verification](https://github.com/GordonYeh39/investment/actions/runs/48883897720)

This is a historical robustness check on the two frozen rules. It does not replace the registered index cohorts or reset their $1,000 balances.

| Starting with $1,000 | Five sessions | Twenty sessions | Buy and hold |
|---|---:|---:|---:|
| No cost | $1,137.80 | $1,441.41 | $7,849.93 |
| 10 bp per side | $939.03 | $1,335.92 | $7,834.25 |
| 25 bp per side | $704.05 | $1,191.99 | $7,810.78 |
| CAGR at 10 bp | −0.24% | 1.10% | 8.05% |
| Maximum loss from peak at 10 bp | 53.99% | 39.93% | 55.20% |
| Exposure at 10 bp | 7.16% | 11.24% | 100% |

The five-session strategy lost money after 10 bp despite winning 58% of closed trades. Both rules lagged the benchmark in all three separate windows beginning in 2000, 2010 and 2020. Each window restarts in cash and uses trailing observations for signals. These are retrospective diagnostics, not unseen test sets. Cost levels are sensitivity scenarios. No actual execution cost was measured.

## Data contract

* Require all XNYS sessions from January 2000 through the requested cutoff. Exclude non-session Cboe rows. This run covered 6,776 sessions, excluding one SPX and 35 VIX rows. The first 75 observations warm up the drawdown rule.
* Use Cboe SPX and VIX for signals. Require FRED SP500 and VIXCLS since January 2020 and reject differences over 0.10 index points. The largest differences were 0.07 and zero across 1,745 sessions. A wider probe found a 7.89 point SPX discrepancy on February 28, 2019, outside the verification interval. Pre-2020 values have weaker assurance. Fail closed on outages or disagreement. Never silently splice sources.
* Use Yahoo daily SPY close and 108 distributions. Require adjusted daily returns within 0.00001 of close divided by previous close less the distribution, minus one. Reject split events pending explicit review. Independently compute fractional reinvestment at the ex-date close using (close + distribution) / previous close. This approximates total return without payment delays, taxes or cash interest. Close signals fill next session at the close. Entry and liquidation frictions apply to strategy and benchmark.
* CAGR uses 252 sessions per year. Sharpe and Sortino assume zero cash return and annualize by square root of 252. Calmar divides CAGR by absolute maximum drawdown. Exposure counts closes invested. Profit factor divides summed realized gains by absolute realized losses. Undefined ratios are null.

## Reproduction and recovery

Use the pinned README installation and Python 3.12. The first command independently downloads all five inputs and compares the entire result to the reference. The next commands create and preserve a new private experiment.

```bash
python -m inv.history_verify evidence/spy-2026-12-10.json --fresh
python -m inv.history --end 2026-12-10
# Replace RUN with the first manifest filename printed by the preceding command.
python -m inv.history --replay .research/history/runs/RUN.json
python -m inv.history_verify .research/history/runs/RUN.json --backup .research/history/private.zip
```

Raw data stays under ignored .research/history/raw. Each run writes a manifest with source hashes and a result or failure stage. The backup command verifies the original, creates a new ZIP exclusively, then restores to an empty temporary directory and replays offline. Store backups privately under applicable vendor terms. No external backup service is configured. A fresh fetch may differ after revisions or FRED window expiration. For offline recovery, unpack your trusted backup into an empty private .research/history directory and replay its manifest.json with the recorded revision. The published JSON contains metadata and aggregate outcomes only.

## Engineering log

The Stooq probe returned HTML and the Cboe SPTR probe returned HTTP 403. Yahoo range=max returned coarse bars, so explicit epoch boundaries and a daily granularity check are required. The first audit attempted a date-index operation on a Series. Converting to a DatetimeIndex fixed it. The initial disagreement fixture lacked the pre-2020 history and correctly failed the coverage check first. Extending it exercised the intended disagreement path.

Repeated Yahoo queries produced adjusted closes differing by up to $0.000214. Rebuilding returns from closes and distributions removed that instability. Separate downloads matched the normalized data hash and all trajectories. The private ZIP also passed an isolated restore and replay. Synthetic progression tests cover repeated cutoffs, skipped days and both exit horizons. No new real forward session had elapsed at verification.
