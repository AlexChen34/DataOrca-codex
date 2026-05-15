# DataWhale V5.4 Portfolio Backtest

V5.4 validates the V5.3 target portfolio against SPY, QQQ, and equal weight.

## Method

- Static target-weight backtest.
- Default window: 3 years.
- Benchmarks: SPY and QQQ.
- Comparison: V5.3 target weights vs equal-weight basket.

This is not yet a rolling rebalance simulation. It answers whether the current
target basket has historically beaten major benchmarks when held with today's
weights.

## Latest Verified Result

| Name | Total Return % | CAGR % | Annual Vol % | Sharpe | Max DD % |
|---|---:|---:|---:|---:|---:|
| Portfolio | 288.56 | 57.59 | 29.16 | 1.70 | 31.27 |
| Equal Weight | 281.89 | 56.68 | 29.95 | 1.65 | 33.07 |
| SPY | 82.37 | 22.31 | 15.18 | 1.39 | 19.00 |
| QQQ | 120.01 | 30.24 | 19.72 | 1.44 | 22.88 |

## Interpretation

The current basket beat SPY and QQQ over the 3-year static test, but it is still
a high-volatility growth portfolio. The 31.27% max drawdown means position size,
rebalance discipline, and risk limits matter.

## Next Needed Improvement

V5.5 should test rolling monthly/quarterly rebalances so the system validates the
actual process, not only today's static basket.
