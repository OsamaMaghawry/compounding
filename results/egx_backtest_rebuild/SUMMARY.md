# EGX seasonality backtest - rebuild with baselines (2019-01 -> 2026-11)

Script: `egx_backtest_rebuild.py`. Data: EODHD daily, the scanner's Drive ticker list (196 stocks with data), 29,278 bad rows cleaned.
Rules as in the earlier backtest: scan day X, buy next day's close, 21 trading days, 5% stop on daily close (sold at that close),
back-to-back cycles, median over the 21 possible start days. All results: `all_results.csv`; every daily scan: `scans_all_days.csv.gz`.

## Same rules, different stock picks (Jan-Mar pause + 12% money market + keep overlap + 10M EGP + 5% stop)

| Picks | 0% slippage | 1% slippage | 2% slippage | Max DD (1%) |
|---|---|---|---|---|
| Seasonality top 10 (the scanner) | 28.3%/yr | 20.6%/yr | 13.2%/yr | -27% |
| Placebo: LOWEST seasonal score | 29.4% | 20.1% | 11.4% | -28% |
| Random 10 (median) | 26.5% | 17.4% | 8.9% | -26% |
| All liquid stocks, equal weight | 29.8% | 23.7% | 17.8% | -24% |
| EGX30 buy & hold | 18.6% | | | -43% |

Plain rules (no pause, no money market, no keep): seasonality 17.9%, placebo 19.9%, random 16.8%, equal weight 18.3% (0% slippage).

## Findings
- The seasonal ranking adds nothing measurable: the worst-ranked stocks do as well as the best-ranked ones.
- What beats EGX30 is the framework: holding EGX stocks with a 5% stop, money market on idle cash, and the Jan-Mar pause.
  Random picks get +10 points a year from it (16.8% -> 26.5% before costs).
- Costs: each 1% of round-trip slippage costs about 7-8 points a year.
- Caveats: today's ticker list (survivorship), EODHD adjusted prices, the >60% jump exclusion uses the cycle's own future
  prices (applied the same to every strategy and baseline).
