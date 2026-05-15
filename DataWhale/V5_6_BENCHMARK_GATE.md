# DataWhale V5.6 Benchmark Gate

V5.6 prevents an unproven strategy from being treated as a primary portfolio.

## Rule

A strategy or portfolio process must pass benchmark gates before it can be
treated as deployable.

## Current Gates

- Beat SPY CAGR.
- Beat QQQ CAGR.
- Sharpe >= 0.60.
- Max drawdown <= 35%.

## Status Labels

- `APPROVED`: all gates pass.
- `PROBATION`: risk gates or non-core gates fail.
- `RESEARCH_ONLY`: QQQ benchmark gate fails or metrics are unavailable.

## Current Weekly Rank Strategy Status

The latest full weekly rank snapshot backtest:

- Beats SPY.
- Does not beat QQQ.
- Is therefore marked `RESEARCH_ONLY`.

The rank system remains useful as a signal and research layer, but it should not
replace buy-and-hold QQQ until it passes the benchmark gate.
