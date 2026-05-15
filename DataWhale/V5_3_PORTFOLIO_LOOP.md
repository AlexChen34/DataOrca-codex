# DataWhale V5.3 Portfolio Loop

V5.3 connects the gated watchlist to portfolio construction.

## Added

- `build_watchlist_portfolio()` converts Screener candidates into target weights.
- Portfolio construction uses:
  - `decision_gate`
  - `confidence_score`
  - `composite_score`
  - recent realized volatility
  - max single-position weight
- Portfolio page defaults to `Gated Watchlist` construction.
- Daily reports now include target weights, estimated annual volatility, and average correlation.
- Pipeline summaries now include a `portfolio` section.

## Current Verified Target Portfolio

| Ticker | Target Weight |
|---|---:|
| NVDA | 15.3% |
| AVGO | 13.4% |
| AMAT | 10.6% |
| ADI | 15.2% |
| TSM | 12.5% |
| MRVL | 7.7% |
| CSCO | 14.1% |
| BIIB | 11.1% |

Expected annual volatility: `23.7%`

Average correlation: `0.31`

## Guardrails

- `RESEARCH_REQUIRED` and `PASS` are excluded.
- `WATCHLIST` can enter, but the plan warns that not all holdings are actionable.
- If the selected holding count makes the max-weight constraint impossible, the effective cap is adjusted and surfaced in warnings.
