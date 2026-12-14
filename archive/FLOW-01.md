## Evidence gate and one historical question · 13 Dec 2026 UTC

Does deferring only new money during an established defensive signal retain more spendable wealth than selling accumulated shares? Existing [EXP-003](../research/../EXP003.md) and its timing audit found smaller drawdowns but weaker wealth and sensitivity to execution. [ECON-01](../research/ECON-01.md) trend lagged. Neither resolves recurring inflows and tax deferral. All history was accessible before design. This is exploratory, with no untouched test or release claim.

|Prior work reviewed|Decision|
|---|---|
|[Vanguard cash-flow rebalancing](https://investor.vanguard.com/investor-resources-education/portfolio-management/rebalancing-your-portfolio) and [Schwab timing scenarios](https://www.schwab.com/learn/story/does-market-timing-work)|Adopt flow-first review and continuous investment as default comparator. Idle cash risks missing recoveries. Neither supplies an individual optimum.|
|[Moehle et al.](https://web.stanford.edu/~boyd/papers/tax_aware_portfolio.html) lot-aware optimization and [cvxportfolio costs](https://www.cvxportfolio.com/en/stable/costs.html)|Adapt realization, basis and proportional costs. Defer optimization without lots, jurisdiction and risk inputs.|
|[Faber](https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf) and [time-series momentum evidence](../research/../PRIOR_ART_REGISTER.md)|Reuse ECON-01 month-end rule only as an established defensive comparator. Multi-asset futures results do not transfer directly. Reject short moving-average retuning and unvalidated legacy signal thresholds.|
|[Indicator review](../research/PERSONAL-V2.md) and [point-in-time limits](../research/POINT-IN-TIME.md)|Monitor relative breadth for narrow leadership and spreads for financing stress. Volatility and trend share price information. Liquidity, macro revisions and earnings expectations lack consistent vintage data here. Positioning and sentiment are indirect and lagged. Defer challenger and composite indicators.|

## Frozen comparison · flow-01

- Restore EXP-003 SPY and DTB3. Warm up from Dec 2004. Start with USD 1,000 cash at last 2005 close. Add 100 immediately after each subsequent completed month-end mark through October 2026. First XNYS close of each month Jan 2006 through Nov 2026 executes using only prior month-end reinvested SPY vs ten completed month ends. Above invests all available, below defensive, equal keeps state. Cash earns existing lagged bill proxy. No same-close reuse of sales.
- A always buys. B defers new purchases in defensive months, keeps existing shares and invests accumulated cash on return. C exits fully on defensive, reinvests all on return. C is a stress comparator only. No grid or fourth arm. All liquidate Nov 30 2026. Charge 10 bp per side, fractional shares, reinvest net distributions at ex-close. Hypothetical flat 0% and 20% on distributions, interest and positive realized gains net of fees, no loss credits. Track basis including reinvestments. No claim of personal tax law.
- Primary terminal dollars after liquidation. Compare contribution-adjusted TWR, daily drawdown, worst 5% mean daily return, gross turnover, costs, taxes and underinvestment. Major event = first −20% SPY total-return crossing from running high until recovery. Match at most one crossing to each defensive interval from modeled exit close through reentry close (exclude exit-day return). Count unmatched completed alarms, uncovered crossings and lead sessions. Show delay from lowest close within defensive window to reentry, positive SPY rebound forgone vs bills across profitable risk-on alternatives, and unresolved intervals separately. Contrast days inside peak-to-recovery episodes with ordinary days descriptively. No hindsight signal.
- Defer any override without robust after-cost benefit at accepted risk. Drawdown relief alone cannot justify timing without an explicit risk preference. No causal or prospective attribution.

## Results · exploratory, design e81df4b

Run `PYTHONPATH=src python research/flow_01.py` with the two pinned files in .research/core restored per [EXP-003](../research/../EXP003.md). Compare stdout with [aggregate results](../research/flow-01.json). Uses core.fund, cash, trade, ECON-01 targets and Empyrical. Contributions total $26,000 including seed. Wealth includes final sale. TWR removes external flows. Drawdown and mean worst 5% daily return use the linked return path. Turnover sums gross traded dollars divided by contemporaneous pre-trade wealth.

|Scenario|Terminal USD|TWR|Max DD|Tail mean|Turnover|Fees USD|
|---|---:|---:|---:|---:|---:|---:|
|A hold 0%|124,191|740.0%|−55.1%|−2.95%|4.64×|150|
|B defer 0%|125,617|798.8%|−44.3%|−2.71%|4.52×|152|
|C exit 0%|65,892|385.5%|−26.5%|−2.07%|35.80×|1,030|
|A hold 20%|101,484|568.7%|−55.3%|−3.00%|4.67×|144|
|B defer 20%|102,607|616.5%|−44.5%|−2.75%|4.54×|146|
|C exit 20%|51,736|250.5%|−30.8%|−2.14%|35.85×|879|

C was out for 1,027 return intervals beyond the common initial cash day. All three crossings followed exits (133, 8 and 29 sessions ahead in 2008, 2020 and 2022). This measures threshold lead, not anticipation of the peak. All 16 windows closed. Median low-to-reentry lag was 23 sessions. SPY beat bills in all 13 windows without crossings, by up to 11.70 points before fees. Untaxed C compounded +397.8% on ordinary days versus A +744.6%, and −2.46% inside crisis episodes versus −0.54%. Episode membership uses hindsight solely for attribution, excludes the recovery close and never informs a decision.

**Reject mechanical liquidation as the default. Defer mechanical contribution timing.** B finished $1,426 ahead before tax, but independent deposit-by-deposit reconciliation attributes +$2,319 to the July 2009 reentry and −$893 combined to all 15 others. The hypothetical 20% gap was +$1,123. Retain C's lower drawdown as real counterevidence for owners who prioritize loss limits. No independent confirmation, no new strategy search. Results depend on initial wealth relative to contributions. Historical revised data, immediate reinvestment, bill accrual through settlement and a uniform tax stress are approximations. No tax advice, household return or evidence of five annual points.
