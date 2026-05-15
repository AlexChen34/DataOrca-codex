# DataWhale

DataWhale is a clean rebuild of DataOrca as a fast, semi-automated analysis and trading workflow.

The first version is intentionally lightweight:

- Uses local parquet market data.
- Keeps heavy quant frameworks optional.
- Does not connect to brokers on page load.
- Defaults to paper/preview execution.
- Organizes the app by professional workflow instead of research tabs.

## Run

```bash
streamlit run app.py --server.port 8527
```

Open:

```text
http://localhost:8527
```

## Pages

- **Today**: market regime, top opportunities, risk alerts.
- **Screener**: local full-market multi-factor ranking with optional fundamentals/news enrichment.
- **Single Stock**: ticker-level chart, score, setup, data quality, benchmark context.
- **Portfolio**: target weights, exposure, risk, editable current weights, rebalance delta.
- **Strategy Lab**: strategy registry, backtest, approval gates, walk-forward, parameter sensitivity.
- **Execution**: paper/live preview, guardrails, persistent paper audit.
- **System**: data, dependency, config, report files, audit files, and runtime health.

## V2 Additions

- Daily report generation from the Today page.
- Benchmark context for single-stock decisions.
- Rebalance delta from current weights to target weights.
- Strategy approval gates after backtest.
- Walk-forward validation.
- Parameter sensitivity checks.
- Paper order audit written to `runs/paper_audit.jsonl`.
- Recent reports and audit records visible from System.

Live trading remains disabled. DataWhale V2 is still a research and paper-trading workflow.

## V3 Additions

- Full-market screener across every local parquet symbol.
- Multi-factor composite score:
  - Technical analysis
  - Valuation
  - Fundamentals
  - Earnings growth
  - News/recommendation context
  - Institutional flow proxy
- Optional yfinance enrichment for fundamentals/news on selected top candidates.
- Single Stock page now has on-demand fundamentals, valuation, earnings, news, and local flow sections.
- Today page can reuse the latest Screener ranking.

External data is never loaded automatically on navigation. This keeps the app fast and prevents network failures from breaking the core workflow.

## V4 Additions

- Cache-backed universe layer that can refresh from SEC company tickers and Nasdaq Symbol Directory.
- Screener can use the V4 universe cache while still limiting analysis to symbols with local price data.
- Social heat adapter using ApeWisdom, loaded manually and cached.
- Clearer flow taxonomy:
  - `volume_pressure_score` for local price/volume pressure.
  - `institutional_flow_score` for reported institutional ownership context when available.
  - `social_heat_score` for social trend context when loaded.
- System page now shows universe cache, social cache, and local data coverage.

## V4.1 Additions

- Filtered tradable universe to avoid scoring the full 15,000+ symbol reference list.
- Default filters remove penny/illiquid/stale securities and low-quality structures such as warrants, units, preferred shares, and leveraged/inverse products.
- Social/theme exception candidates can be downloaded manually when a small or unknown symbol becomes relevant.
- Optional price download provider supports yfinance and manual IBKR/TWS historical bars.

## V5.1 Additions

- Market data pipeline available from the Today page.
- Pipeline can refresh social heat, prices, top fundamentals/news, screener ranking, and daily report.
- Pipeline runs are written to `runs/pipeline_runs.jsonl`.
- System page shows recent pipeline runs for operational review.

## V5.2 Additions

- Candidate confidence score beside the composite score.
- Decision gates: `ACTIONABLE_WATCHLIST`, `WATCHLIST`, `RESEARCH_REQUIRED`, `PASS`.
- Missing factor and quality flag columns in Today/Screener.
- Single Stock page includes a V5.2 quality gate table.
- Daily reports include confidence and gate context.

## V5.3 Additions

- Gated watchlist portfolio construction.
- Portfolio weights use composite score, confidence, decision gate, and realized volatility.
- Portfolio page defaults to the V5.3 gated workflow while preserving the older technical-score mode.
- Pipeline and daily reports now include target weights and portfolio risk context.

## V5.4 Additions

- Static portfolio backtest for the V5.3 target weights.
- Benchmark comparison against SPY, QQQ, and equal-weight basket.
- Portfolio page can run and chart the backtest.
- Pipeline and daily reports include backtest metrics.

## V5.5 Additions

- Weekly point-in-time rank snapshots.
- Rolling backtest can use full historical weekly rank labels instead of today's rank.
- Every expected local working-universe ticker gets a row every week, including ineligible zero-weight rows.
- Backtest avoids current `decision_gate`, `confidence_score`, fundamentals, news, and social heat unless point-in-time history exists.
- Portfolio page adds `Weekly Rank Snapshot` backtest mode.

## V5.6 Additions

- Benchmark gate for portfolio backtests.
- Strategies that fail QQQ are marked `RESEARCH_ONLY`.
- System page shows rank snapshot store status and coverage.
- Backtest/snapshot lookback range is user-adjustable from the Portfolio page.

## Design Rules

- No heavy compute on navigation.
- Explicit buttons trigger expensive work.
- Broker access is opt-in and guarded.
- Every strategy must be compared against benchmarks.
- Optional frameworks are adapters, not startup dependencies.
