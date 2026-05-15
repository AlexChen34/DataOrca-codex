# DataWhale V5.5 Weekly Rank Snapshot Backtest

V5.5 adds full point-in-time weekly rank snapshots to avoid using today's rank,
labels, gates, or weights in historical tests.

## Why

Using the current top list to look backward creates hindsight bias. Even labels
such as `rank`, `ACTIONABLE_WATCHLIST`, or `confidence_score` become biased if
they were generated today and then applied to past dates.

## Method

For each weekly snapshot date:

1. Use only price data with `date <= snapshot_date`.
2. Recompute price-only technical/liquidity score.
3. Save one row for every expected local working-universe ticker.
4. Save `as_of + ticker + rank + rank_bucket + score + suggested_weight`.
5. Mark invalid rows with `eligible = False` and a `coverage_reason`.
6. During backtest, each rebalance date uses only the latest snapshot available
   on or before that date.
7. Portfolio returns use shifted weights, so same-day labels do not trade on
   same-day returns.

The snapshot intentionally excludes:

- today's Screener rank
- today's `decision_gate`
- today's `confidence_score`
- current fundamentals/news/social heat
- any future prices

## Latest Verified Monthly Rebalance Result

| Name | Total Return % | CAGR % | Annual Vol % | Sharpe | Max DD % |
|---|---:|---:|---:|---:|---:|
| Weekly Rank Portfolio | 101.51 | 26.33 | 23.19 | 1.13 | 27.10 |
| Universe Equal Weight | 190.49 | 42.72 | 18.46 | 2.03 | 23.01 |
| SPY | 81.15 | 21.92 | 15.17 | 1.39 | 19.00 |
| QQQ | 120.26 | 30.13 | 19.71 | 1.44 | 22.88 |

The weekly-rank portfolio beat SPY but did not beat QQQ or the equal-weight
universe. This is more conservative and more honest than V5.4's static current
basket check.

## Latest Snapshot Coverage

- Rows: `25,591`
- Weeks: `157`
- Tickers: `163`
- Expected universe match: `0` missing and `0` extra in the latest coverage check.
- The System page now shows snapshot rows, weeks, tickers, latest date, missing count, and extra count.

Rows that cannot be traded still remain in the snapshot with `suggested_weight = 0`.
Examples include `no_history`, `insufficient_history`, `below_min_price`, and
`below_min_liquidity`.

## Remaining Bias

The local universe is still the current available universe, so survivorship bias
may remain until delisted symbols and historical universe membership are added.
