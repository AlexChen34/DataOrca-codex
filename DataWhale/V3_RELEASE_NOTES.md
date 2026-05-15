# DataWhale V3 Release Notes

## PM Goal

Add a usable full-market screener and connect technical, fundamental, valuation, earnings, news, and institutional-flow style evidence without slowing the app.

## Added

- New `Screener` page.
- Screens all local parquet symbols by default.
- Optional `Sidebar universe` mode.
- Optional yfinance enrichment for top N candidates.
- Cached external snapshots in `runs/fundamentals_cache.json`.
- Multi-factor scores:
  - Technical score
  - Valuation score
  - Fundamentals score
  - Earnings score
  - News score
  - Flow score
  - Composite score
- Single Stock external snapshot:
  - Market cap
  - P/E
  - Forward P/E
  - Price/book
  - Revenue growth
  - Earnings growth
  - Profit margins
  - Debt/equity
  - Target mean price
  - Recommendation key
  - Recent headlines
- Local institutional flow proxy:
  - Volume ratio vs 20-day average
  - 5-day price return
  - Positive/neutral-negative proxy label

## Important Boundary

`Full-market` currently means the complete local DataWhale parquet universe. True all-listed-US-market screening requires a full market data vendor or an OpenBB/data-provider adapter.

## Performance Rule

External fundamentals/news are loaded only when the user requests enrichment. Navigation remains local-cache based.
