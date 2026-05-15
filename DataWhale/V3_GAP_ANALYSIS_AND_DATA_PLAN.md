# DataWhale V3 Gap Analysis & Data Plan

Status: PM/architecture review
Date: 2026-05-15

## 1. Summary

V3 is a useful step, but it is still not the full system described in the original framework documents.

The biggest gap is not UI or scoring logic. The biggest gap is **data coverage and data quality**:

- "Full market" currently means all local parquet files, not all listed US equities.
- Fundamentals, valuation, earnings, and news are only available through on-demand yfinance snapshots.
- Social media heat is not implemented.
- Institutional flow is only a local volume/price proxy, not real institutional flow.
- Strategy validation is still basic and not yet batch-governed across the full universe.

GitHub/open-source projects can help with adapters and parsers, but reliable data still requires either official free endpoints with limits or paid data vendors.

## 2. Original Framework vs V3

| Area | Original Target | V3 Status | Gap |
| --- | --- | --- | --- |
| Today workflow | Market regime, top opportunities, risk alerts, action review, data freshness | Mostly present | Needs action queue, data freshness by source, report scheduling |
| Single Stock | Chart, factor breakdown, thesis, setup, benchmark, fundamentals/news | Present with on-demand snapshot | Needs cleaner factor attribution, earnings dates, SEC filing context, social/news sentiment trend |
| Portfolio | Current holdings, target allocation, exposure, drawdown, optimizer, rebalance | Basic target/rebalance present | Needs sector/theme exposure, drawdown by portfolio, PyPortfolioOpt/Riskfolio adapter |
| Strategy Lab | Registry, backtest, walk-forward, parameter sensitivity, retirement decision | Present at single-ticker level | Needs batch validation across universe and strategy retirement report |
| Execution | Paper/live modes, broker status, preview, risk checks, audit | Paper preview/audit present | Needs paper broker ledger, positions, fills, P/L, broker health; live remains intentionally disabled |
| System | Config, data cache, dependency health, jobs, Git/version, export/import | Partially present | Needs source health, cache freshness, job queue, export/import |
| Data Layer | price, fundamentals, news, options adapters, data quality | Local price + yfinance snapshots | Needs formal provider adapters and full-market universe/data ingestion |
| Research Layer | indicators, factors, theme scoring, strategy library | Basic technical + multi-factor composite | Needs theme/sector model and robust factor definitions |
| Backtest Layer | vectorized backtests, walk-forward, benchmark, retirement | Simple internal backtest | Needs VectorBT adapter, fees/slippage, batch results |
| Portfolio Layer | ranking, allocation, risk model, optimizer | Score-weighted capped allocation | Needs optimizer and risk contribution |
| Execution Layer | paper, IBKR, preview, kill switch, audit | Preview + audit only | Needs persistent paper account and kill switch |

## 3. V3 Data Reality

### What V3 Has

- 138 locally scorable symbols from copied parquet files.
- Daily OHLCV and derived indicators.
- Optional yfinance fundamentals/news snapshot per ticker.
- Cached external snapshots.
- Composite score from:
  - technical score
  - valuation score
  - fundamentals score
  - earnings score
  - news score
  - local flow proxy

### What V3 Does Not Really Have Yet

- True all-US-listed stock universe.
- Reliable full-market fundamentals.
- Reliable earnings calendar and earnings surprise data.
- True financial statement history.
- True news sentiment history.
- Reddit/StockTwits/Twitter social heat.
- Real institutional flow.
- Insider transactions and Form 4.
- 13F institutional holdings changes.
- FINRA short interest.
- Options flow/unusual options activity.
- Dark pool or off-exchange flow.

## 4. How To Solve Full-Market Data

### 4.1 Universe Master

Recommended order:

1. **NASDAQ Trader Symbol Directory**
   - Use for active traded symbols across exchanges.
   - Good for daily listed-symbol universe.
   - Source: Nasdaq Symbol Lookup / FTP.

2. **SEC `company_tickers.json`**
   - Use for ticker-to-CIK mapping.
   - Necessary for SEC filings and company facts.
   - Does not solve historical ticker reuse by itself.

3. **Local Universe Cache**
   - Store `symbol`, `name`, `exchange`, `asset_type`, `cik`, `sector`, `industry`, `active`, `last_seen`.
   - Refresh daily or manually.

Important: all screening should use this cached universe. The UI should never query a remote universe on every page load.

### 4.2 Price Data

Options:

| Source | Pros | Cons | Use |
| --- | --- | --- | --- |
| yfinance/yahooquery | Free, easy, broad enough for MVP | Unofficial, rate limits, occasional breakage | Good fallback/MVP |
| OpenBB | Unified interface to many providers | Provider-dependent, heavier dependency | Good adapter layer |
| Stooq/Nasdaq/Alpha Vantage | Useful alternatives | Coverage and rate limits vary | Secondary fallback |
| Polygon/FMP/EODHD/Tiingo | Better production data | Paid/API keys | Recommended for serious full-market use |
| IBKR | Broker-aligned data | Requires TWS/session, not ideal for bulk | Execution/broker context only |

Recommended V4: build `market_data/adapters/` and support at least `local`, `yahooquery`, and `openbb` as provider names.

## 5. Fundamentals, Valuation, Earnings

### Best Open-Source/GitHub Helpers

| Need | Candidate | Role |
| --- | --- | --- |
| Unified financial data | OpenBB Platform | Adapter for equity screener, fundamentals, ownership, estimates, news |
| Yahoo fundamentals batch | yahooquery | Faster multi-symbol unofficial Yahoo data than one-by-one yfinance |
| SEC filings download | sec-edgar-downloader | Download 10-K/10-Q/8-K/Form 4 by ticker/CIK |
| SEC bulk filings | secedgar | More flexible EDGAR crawler |
| SEC analysis/parsing | edgartools / datamule | Better future layer for filings/company facts |
| Financial statements/earnings API | FMP wrappers | Practical if API key is acceptable |

### Recommended Implementation

Create:

```text
market_data/providers/
|-- universe_nasdaq.py
|-- sec_cik.py
|-- yahooquery_provider.py
|-- openbb_provider.py
|-- sec_filings_provider.py
|-- fmp_provider.py
```

Add local tables:

```text
runs/data_cache/universe.parquet
runs/data_cache/fundamentals.parquet
runs/data_cache/earnings_calendar.parquet
runs/data_cache/financial_statements.parquet
runs/data_cache/sec_filings.parquet
```

Use freshness policy:

- Prices: daily.
- Fundamentals: daily/weekly.
- Earnings calendar: daily.
- Financial statements: after filings/quarterly.
- SEC filings: daily monitor.

## 6. News Data

### Sources

| Source | Role | Notes |
| --- | --- | --- |
| OpenBB | Unified news provider if configured | Good adapter target |
| yfinance/yahooquery | Simple headlines | OK for single-name snapshot, weak history |
| Finnhub | Company news and market news | Requires API key for serious use |
| FMP | Stock news and earnings calendars | Requires API key |
| RSS feeds | Free fallback | Needs de-duplication and ticker matching |
| GDELT | Broad global news | Noisy but useful for macro/news volume |

### What DataWhale Needs

Do not just show headlines. Store structured news signals:

- headline
- source
- published_at
- ticker
- url
- sentiment score
- relevance score
- novelty/de-dup hash
- event type: earnings, downgrade, product, legal, M&A, macro, other

Recommended first step:

- Keep yfinance headlines for single ticker.
- Add OpenBB/Finnhub/FMP provider interfaces.
- Add local `news.parquet`.
- Add FinBERT/VADER scoring later.

## 7. Social Media Heat

### What Is Realistic

Social heat is useful as an **attention/risk signal**, not as a standalone buy signal.

Recommended sources:

| Source | Pros | Cons | Use |
| --- | --- | --- | --- |
| ApeWisdom API | Free/simple Reddit/4chan mention ranking | Not full raw data, sentiment is limited | Best first social heat adapter |
| Reddit API / PRAW | More control | Requires API credentials and ticker extraction logic | Later deeper adapter |
| StockTwits | Native cashtag community | API/access stability varies | Later adapter |
| X/Twitter | High value for momentum/news | API restrictions/cost | Defer |
| Google Trends | Attention proxy | Not ticker-native | Optional macro/attention signal |

### Required Anti-Spam Logic

Ticker social extraction must avoid false positives:

- Exclude common English words that are tickers: `A`, `ALL`, `FOR`, `ON`, etc.
- Require `$TICKER` or known company name match for ambiguous symbols.
- De-duplicate repeated users/posts.
- Track mention acceleration, not just raw mentions.
- Separate meme-risk from institutional-quality signals.

Recommended first signal:

```text
social_heat_score =
  mention_rank_score
  + mention_24h_change_score
  + upvote_score
  - spam/ambiguity_penalty
```

## 8. Institutional Flow

V3's current "flow" is not institutional flow. It is a volume/price pressure proxy.

Realistic institutional/flow proxies:

| Signal | Source | Notes |
| --- | --- | --- |
| 13F holdings changes | SEC EDGAR / OpenBB ownership | Delayed, useful for positioning not timing |
| Form 4 insider transactions | SEC EDGAR / OpenBB insider trading | Useful event/risk signal |
| FINRA short interest | FINRA | Official but delayed |
| Short volume / fails-to-deliver | FINRA / SEC | Useful risk/short squeeze context |
| Options open interest/IV/skew | IBKR / paid options data | Better for near-term positioning |
| Dark pool/off-exchange | OpenBB provider or paid data | Often provider-dependent |
| ETF ownership/flows | ETF providers/OpenBB | Useful for theme exposure |

Recommended first implementation:

1. Rename V3 flow to `volume_pressure_score`.
2. Add separate `institutional_flow_score`.
3. Initially compute institutional score from:
   - 13F trend if available.
   - insider buy/sell if available.
   - FINRA short interest if available.
   - options OI/IV if available.
4. If unavailable, show `missing`, not a fake score.

## 9. Can GitHub Solve This?

Partially.

GitHub/open-source can provide:

- data adapters
- API wrappers
- EDGAR downloaders
- parsers
- sentiment pipelines
- UI patterns
- caching patterns
- screening examples

GitHub cannot fully provide:

- licensed real-time full-market data
- clean survivorship-bias-free historical universe
- reliable institutional flow
- complete options flow
- Twitter/X firehose
- professional-grade news history
- normalized global fundamentals without vendor limits

So the right architecture is:

```text
DataWhale Core
  -> provider adapters
  -> local normalized cache
  -> scoring models
  -> UI
```

Not:

```text
UI directly calls random GitHub libraries on each page
```

## 10. Recommended Provider Stack

### Free / MVP

- Universe: Nasdaq Trader + SEC company tickers.
- Prices: yfinance/yahooquery/local parquet.
- Fundamentals: yahooquery + SEC company facts.
- Filings: sec-edgar-downloader or secedgar.
- News: yfinance/yahooquery + RSS fallback.
- Social: ApeWisdom API.
- Flow: FINRA short interest + SEC Form 4/13F delayed signals.

### Serious / Production-Like

- Universe/prices/fundamentals/news: OpenBB adapter backed by configured providers.
- Fundamentals/earnings/news: FMP/Finnhub/Polygon/Tiingo/EODHD.
- Options/market data: IBKR plus paid options provider if needed.
- Social: paid social sentiment API or dedicated Reddit/StockTwits ingestion.
- Flow: ORTEX/FINRA/SEC/13F/options provider.

## 11. V4 Build Plan

### V4.1 Data Provider Layer

- Add provider interface.
- Add local cache manager.
- Add universe refresh command.
- Add data freshness dashboard.

### V4.2 True Universe

- Fetch Nasdaq symbols.
- Fetch SEC ticker/CIK map.
- Merge and store `universe.parquet`.
- Let Screener use this universe.

### V4.3 Batch Fundamentals

- Add yahooquery batch provider.
- Cache fundamentals table.
- Replace V3 one-by-one yfinance calls for screener enrichment.

### V4.4 News/Social

- Add news table.
- Add ApeWisdom social heat table.
- Add headline de-duplication and ticker matching.

### V4.5 Flow

- Rename V3 flow proxy.
- Add FINRA short-interest adapter.
- Add SEC Form 4/13F adapter.
- Show real/missing status clearly.

### V4.6 UI

- Screener filters:
  - exchange
  - sector
  - market cap
  - liquidity
  - valuation
  - earnings date
  - social heat
  - short interest
- Single Stock evidence panels:
  - technical
  - fundamentals
  - valuation
  - earnings
  - news
  - social
  - flow
  - risks

## 12. PM Recommendation

Do V4 as a data architecture sprint before adding more strategies.

Reason:

The system's alpha quality is capped by data quality. More strategies on a weak universe/news/fundamental layer will look impressive but produce fragile signals.

Best next move:

1. Build the provider/cache layer.
2. Add true universe refresh.
3. Add yahooquery/OpenBB provider adapter.
4. Add ApeWisdom social heat adapter.
5. Rename V3 flow proxy and add real flow sources gradually.

Only after that should DataWhale promote multi-factor scores into portfolio allocation.

## 13. Sources Reviewed

- OpenBB Equity docs: https://docs.openbb.co/platform/reference/equity
- OpenBB screener docs: https://docs.openbb.co/odp/python/reference/equity/screener
- SEC company tickers: https://www.sec.gov/file/company-tickers
- Nasdaq Symbol Directory: https://nasdaqtrader.com/Trader.aspx?id=symbollookup
- FINRA short interest data: https://www.finra.org/finra-data/browse-catalog/equity-short-interest/data
- yahooquery GitHub: https://github.com/dpguthrie/yahooquery
- sec-edgar-downloader GitHub: https://github.com/jadchaar/sec-edgar-downloader
- secedgar GitHub: https://github.com/sec-edgar/sec-edgar
- ApeWisdom API: https://apewisdom.io/api/
- FMP API examples: https://github.com/FinancialModelingPrepAPI/Financial-Modeling-Prep-API
