# OPS-01 • operating check, 12 December 2026

## Frozen before proxy scoring

Use [ECON-01](ECON-01.md) common period, warmup, total-return calculation, primary VTI comparison and 10 bp entry. Compare [MGC](https://investor.vanguard.com/investment-products/etfs/profile/mgc), [MGK](https://investor.vanguard.com/investment-products/etfs/profile/mgk) and [XLG](https://www.invesco.com/us/financial-products/etfs/product-detail?audienceType=Investor&ticker=XLG) as implemented mega-cap, mega growth and top-50 exposures. Also compare with QQQ. Retain all failures. Require split and distribution reconciliation. Exclude TOPT for insufficient common history. No alternative leadership cutoff or new ranking backtest.

Hypothesis for descriptive triage only, already seen market history. Does narrower exposure improve CAGR at similar risk? Use synchronized resampling of each pair's daily log gross returns for the geometric gap, 21-session circular blocks, 2,048 draws, seed zero, original elapsed years. Also measure execution difference for buy-once controls with no sales. No selection for promotion.
