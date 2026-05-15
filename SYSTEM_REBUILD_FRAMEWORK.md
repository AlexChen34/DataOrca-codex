# DataOrca Automated Analysis & Trading System Framework

Status: draft for discussion
Goal: turn the current Streamlit research terminal into a clear, testable, semi-automated analysis and trading system.

## 1. Product Definition

DataOrca should become a professional workflow system with three modes:

1. **Research Mode**: collect data, discover ideas, compare strategies, inspect charts, and generate investment theses.
2. **Portfolio Mode**: rank opportunities, size positions, optimize risk, monitor exposure, and compare against benchmarks.
3. **Execution Mode**: paper trade first, then optionally route orders through IBKR with strict risk gates and audit logs.

The app should not be a collection of many labs. It should answer a trader's core questions:

- What is worth looking at today?
- What is the validated edge?
- How much should be allocated?
- What can go wrong?
- What order, if any, should be placed?
- Did the system beat the correct benchmark after costs and risk?

## 2. Current App Diagnosis

The current app has useful pieces, but they are not yet one system.

### Keep

- Local Yahoo Finance cache and indicator pipeline.
- Single-stock chart, signal, and trade review.
- AI theme universe and scoring modules.
- Multi-layer theme dashboard concept.
- IBKR/TWS integration, but only behind explicit user action.
- Lazy navigation work already added for speed.
- Local setup and sanitized GitHub backup workflow.

### Refactor

- Split `app.py` into smaller pages/services. It is too large for safe iteration.
- Move strategy logic out of UI blocks.
- Create one shared result schema for all strategies.
- Create one benchmark engine instead of ad hoc benchmark comparisons.
- Create one portfolio/risk engine instead of scattered metrics.
- Replace simulated/random model outputs in research tabs with clearly labeled placeholders or real calculations.

### Remove or Archive Unless Proven

Remove a strategy from the main workflow if it fails these gates:

- Does not beat buy-and-hold after fees/slippage over the same period.
- Has worse max drawdown with no compensating CAGR/Sharpe improvement.
- Fails walk-forward validation.
- Works only on one ticker or one market regime.
- Has parameters that cannot be explained in one sentence.
- Uses look-ahead data, same-day execution assumptions, or unrealistic fill logic.

Archived strategies can stay in a `research_archive/` folder, but should not appear in the main app.

## 3. Target System Architecture

```text
DataOrca
|
|-- Data Layer
|   |-- price cache
|   |-- fundamentals/news/options adapters
|   |-- data quality checks
|
|-- Research Layer
|   |-- indicators
|   |-- factors
|   |-- theme scoring
|   |-- strategy library
|
|-- Backtest & Validation Layer
|   |-- vectorized backtests
|   |-- walk-forward tests
|   |-- benchmark comparison
|   |-- strategy retirement rules
|
|-- Portfolio Layer
|   |-- ranking
|   |-- allocation
|   |-- risk model
|   |-- optimizer
|
|-- Execution Layer
|   |-- paper broker
|   |-- IBKR broker adapter
|   |-- order preview
|   |-- kill switch
|   |-- audit trail
|
|-- App Layer
|   |-- Today
|   |-- Single Stock
|   |-- Portfolio
|   |-- Strategy Lab
|   |-- Execution
|   |-- System
```

## 4. Proposed User Workflow

### Page 1: Today

Purpose: one page a trader can open every morning.

Content:

- Market regime: risk-on, neutral, defensive, risk-off.
- Top ranked stocks/themes.
- Existing portfolio exposure.
- Risk alerts.
- Actions requiring review.
- Last run status and data freshness.

### Page 2: Single Stock

Purpose: professional single-name decisioning.

Content:

- Price chart with trend, volume, volatility, and key levels.
- Factor score breakdown.
- Thesis summary.
- Trade setup: entry, stop, target, invalidation.
- Benchmark against SPY, QQQ, sector ETF, and buy-and-hold.

### Page 3: Portfolio

Purpose: allocation and risk.

Content:

- Current holdings.
- Target allocation.
- Theme exposure.
- Sector exposure.
- Drawdown and volatility.
- Optimized weights.
- Rebalance plan.

### Page 4: Strategy Lab

Purpose: research and validation, not daily operation.

Content:

- Strategy registry.
- Backtest runner.
- Walk-forward validation.
- Parameter sensitivity.
- Benchmark table.
- Retirement/approval decision.

### Page 5: Execution

Purpose: controlled order handling.

Content:

- Paper/live mode switch, default paper.
- Order preview.
- Broker connection status.
- Position/risk checks before order.
- Manual confirmation for live orders.
- Audit log.

### Page 6: System

Purpose: admin and reproducibility.

Content:

- Local config health.
- Data cache status.
- Dependency checks.
- Scheduled job status.
- Git/version info.
- Export/import settings.

## 5. External Repo Integration Plan

The goal is not to install every famous repo. The goal is to assign each tool one clear job.

| Repo | Recommended Role | Decision |
| --- | --- | --- |
| OpenBB | Optional data/research adapter for fundamentals, macro, news, screeners | Integrate later through a thin adapter, not as the app core |
| Microsoft Qlib | AI quant research, factor datasets, model experiments | Keep as research layer inspiration; avoid making Streamlit depend on full Qlib runtime initially |
| vn.py | Broker/execution framework, especially China/CTA/futures | Defer unless futures/China market live trading becomes a requirement |
| QuantConnect Lean | Institutional-grade multi-asset backtest engine | Defer; useful but heavy. Consider only if local backtesting cannot cover requirements |
| Backtrader | Classic Python event-driven backtesting | Archive/avoid for now if VectorBT covers current equity strategies faster |
| VectorBT | Fast vectorized backtests, parameter sweeps, signal validation | Strong candidate for core validation engine |
| FinRL | Reinforcement learning trading research | Research-only sandbox; do not use for live trading until heavily validated |
| Riskfolio-Lib | CVaR, risk parity, hierarchical risk parity, Black-Litterman | Strong candidate for portfolio optimizer |
| PyPortfolioOpt | Efficient frontier, expected returns, covariance models | Strong candidate for simpler allocation workflows |
| TA-Lib Python | Standard technical indicators | Use if install is stable; otherwise keep pandas-native fallback |

Recommended first integrations:

1. **VectorBT** for fast strategy validation.
2. **PyPortfolioOpt** for simple portfolio allocation.
3. **Riskfolio-Lib** for advanced risk allocation.
4. **TA-Lib** only as optional indicator backend.

Recommended deferred integrations:

- OpenBB, Qlib, Lean, vn.py, FinRL.

Reason: they are powerful but can make the app heavy before the core workflow is clean.

## 6. Strategy Governance

Every strategy should have metadata:

```python
{
    "id": "trend_pullback_v1",
    "name": "Trend Pullback",
    "asset_class": "US equities",
    "timeframe": "daily",
    "parameters": {...},
    "entry_rule": "...",
    "exit_rule": "...",
    "risk_rule": "...",
    "benchmark": ["SPY", "QQQ", "buy_hold"],
    "status": "approved | probation | archived",
}
```

Approval gates:

- CAGR > benchmark CAGR, or Sharpe materially better.
- Max drawdown <= benchmark drawdown, unless return/risk clearly compensates.
- Positive after fees and slippage.
- Walk-forward pass rate >= 60%.
- No more than one fragile parameter.
- Works across at least several tickers or clearly states it is ticker-specific.

Main app should only show:

- Approved strategies.
- Probation strategies with warning labels.

Archived strategies should not clutter the UI.

## 7. Benchmark Standard

Benchmarks must match the decision.

Single stock:

- Ticker buy-and-hold.
- SPY.
- QQQ.
- Sector ETF when available.

AI/tech themes:

- QQQ.
- XLK.
- SMH.
- Equal-weight theme basket.

Portfolio:

- SPY 60% / TLT 40%.
- QQQ.
- Equal-weight selected universe.
- Cash/T-bill proxy when risk-off logic is used.

Options:

- Underlying stock return.
- Stock position with same capital-at-risk.
- Option strategy P/L after bid/ask spread assumptions.

## 8. Automation & Trading Safety

Automation should be staged:

### Stage 1: Analysis Automation

- Refresh data.
- Run scoring.
- Generate ranked watchlist.
- Generate daily report.
- No orders.

### Stage 2: Paper Trading

- Paper broker only.
- Record intended orders and simulated fills.
- Track slippage assumptions.
- Compare paper trades against benchmarks.

### Stage 3: Assisted Live Trading

- IBKR connected.
- System generates order preview.
- User manually approves every live order.
- Hard risk gates enforced before order.

### Stage 4: Limited Automation

Only after paper/live-assisted record is strong:

- Whitelisted strategies only.
- Max position size.
- Max portfolio exposure.
- Max daily loss.
- Max order notional.
- No trading around known data failures.
- Kill switch always visible.

## 9. Risk Controls

Minimum controls before live trading:

- Position max weight.
- Sector/theme max weight.
- Single-day loss limit.
- Rolling drawdown limit.
- Volatility target.
- Liquidity filter.
- Spread/slippage filter.
- Earnings/event caution flag.
- Broker connection health check.
- Order duplicate protection.
- Audit trail for every decision.

## 10. Data & Config

GitHub should contain:

- Source code.
- Sanitized examples.
- Docs.
- Tests.

Local only:

- `config.json`
- `.streamlit/config.toml`
- Broker account IDs.
- API keys.
- Data cache.
- Any private reports.

The app should include a System page that shows:

- Whether local config exists.
- Which broker mode is active.
- Whether data cache is fresh.
- Whether all optional dependencies are installed.
- Which Git commit is running.

## 11. Suggested File Structure

```text
dataorca/
|-- app.py
|-- pages/
|   |-- today.py
|   |-- single_stock.py
|   |-- portfolio.py
|   |-- strategy_lab.py
|   |-- execution.py
|   |-- system.py
|
|-- core/
|   |-- config.py
|   |-- models.py
|   |-- cache.py
|   |-- logging.py
|
|-- data/
|   |-- adapters/
|   |-- quality.py
|
|-- strategies/
|   |-- registry.py
|   |-- base.py
|   |-- approved/
|   |-- archived/
|
|-- backtesting/
|   |-- engine.py
|   |-- vectorbt_adapter.py
|   |-- benchmarks.py
|   |-- validation.py
|
|-- portfolio/
|   |-- optimizer.py
|   |-- risk.py
|   |-- allocation.py
|
|-- execution/
|   |-- paper.py
|   |-- ibkr.py
|   |-- orders.py
|   |-- guardrails.py
|
|-- reports/
|   |-- daily.py
|
|-- tests/
```

## 12. Implementation Roadmap

### Phase 0: Design Lock

- Review this framework.
- Decide target asset classes: US stocks only, options, ETFs, crypto, futures.
- Decide live trading scope: paper only or IBKR assisted live.
- Decide must-have external libs.

### Phase 1: Make Current App Clean

- Split `app.py` into pages.
- Create strategy result schema.
- Add benchmark engine.
- Add strategy registry.
- Hide/archive weak strategies.
- Keep existing features working.

### Phase 2: Validation Engine

- Add VectorBT adapter.
- Standardize fees/slippage.
- Add walk-forward validation.
- Add strategy approval/retirement report.

### Phase 3: Portfolio Engine

- Add PyPortfolioOpt for simple allocation.
- Add Riskfolio-Lib for advanced risk.
- Add portfolio diagnostics page.

### Phase 4: Daily Automation

- Add daily run command.
- Generate watchlist/report.
- Add data freshness checks.
- Add local audit logs.

### Phase 5: Execution

- Add paper broker.
- Add IBKR order preview.
- Add guardrails.
- Add manual live approval.

### Phase 6: Optional Advanced Research

- Add Qlib experiments.
- Add OpenBB data adapter.
- Add FinRL sandbox.
- Consider Lean/vn.py only if the trading scope expands.

## 13. Open Decisions

We should decide these before writing the new app:

1. Primary market: US equities/options only, or include China/futures/crypto?
2. Live trading: never, paper-only, or IBKR assisted live?
3. Data vendor: Yahoo only for now, or add OpenBB/fundamentals/news?
4. Strategy standard: strict benchmark retirement from day one?
5. UI style: keep Streamlit, or rebuild with a backend plus React/desktop UI later?
6. Automation schedule: manual run, daily scheduled run, or intraday monitor?

## 14. Recommended Direction

Build the next DataOrca as a **semi-automated US equity/options portfolio system**:

- Streamlit remains the UI for speed of development.
- VectorBT becomes the fast validation engine.
- PyPortfolioOpt/Riskfolio-Lib become the allocation engine.
- IBKR remains execution, but paper/manual approval comes first.
- Qlib/OpenBB/FinRL stay optional research adapters.
- Lean/vn.py are deferred until there is a clear multi-asset/live-trading need.

This keeps the system professional, useful, and realistic without turning it into a heavy collection of unrelated frameworks.
