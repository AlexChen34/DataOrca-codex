# DataWhale V5.2 Quality Gates

V5.2 adds confidence and decision gates beside the composite score.

## Added Fields

- `confidence_score`: 0-100 estimate of evidence quality.
- `decision_gate`: action category.
- `missing_factors`: unavailable or neutral factors.
- `quality_flags`: risk or data warnings.

## Decision Gates

- `ACTIONABLE_WATCHLIST`: strong score with enough supporting evidence.
- `WATCHLIST`: useful candidate, but not ready for full action without review.
- `RESEARCH_REQUIRED`: score may be interesting, but evidence is incomplete or flagged.
- `PASS`: weak or insufficient setup.

## Inputs

The gate uses:

- Price history length, freshness, and liquidity.
- External fundamentals, valuation, earnings, news, and institutional ownership.
- Social heat coverage.
- Technical/fundamental agreement.
- Risk flags such as high volatility, RSI extension, stale data, low liquidity, weak earnings, or valuation risk.

## Latest Verified Run

- Scorable symbols: `163`
- Screener rows: `161`
- Actionable watchlist in top set: NVDA, AVGO, AMAT, ADI, TSM, MRVL, CSCO.
- Latest report: `runs/reports/daily_report_20260515_162006.md`
