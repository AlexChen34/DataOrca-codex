# DataOrca Framework Review: Engineering Performance + UX Design

Status: draft for discussion
Companion document: `SYSTEM_REBUILD_FRAMEWORK.md`

## 1. Executive View

The framework direction is good, but the implementation must avoid one trap: turning DataOrca into a single Streamlit file that imports every quant framework and runs every analysis on each page load.

The recommended architecture is:

- **Thin UI shell**: Streamlit remains the first implementation because it is fast to build and already works.
- **Small service modules**: data, strategy, backtest, portfolio, execution, and reporting are independent Python packages.
- **Optional adapters**: VectorBT, OpenBB, Qlib, Riskfolio-Lib, PyPortfolioOpt, TA-Lib, Lean, vn.py, and FinRL must be imported only when used.
- **Lazy compute**: no heavy model, broker, optimizer, option-chain, or backtest work happens on page load.
- **Evidence-first workflow**: the app should show only approved/probation strategies in daily operation. Failed strategies go to archive.

The system should feel like a professional trading cockpit, not a pile of research tabs.

## 2. Engineering Review

### 2.1 Performance Principles

1. **Do not compute on navigation**
   - Page navigation should only render cached summaries.
   - Expensive work starts from explicit buttons: `Run Backtest`, `Refresh Data`, `Optimize Portfolio`, `Load Option Chain`.

2. **Separate interactive UI from heavy compute**
   - UI reads result objects.
   - Compute jobs write result objects.
   - The UI should never loop across large universes inside page rendering.

3. **Use one result schema**
   - Every strategy returns the same `StrategyResult`.
   - Every portfolio optimizer returns the same `PortfolioPlan`.
   - Every execution path returns the same `OrderPreview` and `ExecutionRecord`.

4. **Optional dependency isolation**
   - Import heavy libraries inside adapters, not at app startup.
   - If a package is missing, show an install hint on the relevant page only.

5. **Cache by content hash**
   - Cache inputs by ticker universe, dates, strategy id, parameter hash, data vendor, and code version.
   - Avoid stale results by showing the cache timestamp and Git commit.

6. **Use vectorized engines where the problem fits**
   - Use VectorBT-style vectorized backtests for signal/portfolio sweeps.
   - Use event-driven backtests only when order state, intraday fills, or broker logic requires it.

7. **Never connect brokers on page load**
   - Broker status checks are manual or scheduled background checks.
   - Live orders require explicit user review.

### 2.2 Runtime Resource Budget

Target budgets for the first rebuilt app:

| Operation | Target |
| --- | --- |
| App first render | under 3 seconds with cached data |
| Page switch | under 500 ms for cached pages |
| Single-stock refresh | under 2 seconds from local cache |
| 100-stock factor rank | under 10 seconds from local cache |
| Strategy parameter sweep | async job, progress visible |
| Portfolio optimization | under 5 seconds for 20-100 assets |
| Option chain load | explicit action only |
| Broker connection | explicit action only |

Anything slower should be a background job with a visible status indicator.

### 2.3 Proposed Module Contracts

Keep contracts boring and stable.

```python
@dataclass
class StrategyResult:
    strategy_id: str
    universe: list[str]
    start: str
    end: str
    total_return: float
    cagr: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    trades: pd.DataFrame
    equity_curve: pd.DataFrame
    benchmark: dict
    status: str
    warnings: list[str]
```

```python
@dataclass
class PortfolioPlan:
    as_of: str
    current_weights: dict[str, float]
    target_weights: dict[str, float]
    rebalance_orders: list[dict]
    expected_risk: dict
    constraints: dict
    optimizer: str
    warnings: list[str]
```

```python
@dataclass
class OrderPreview:
    symbol: str
    side: str
    quantity: float
    order_type: str
    estimated_notional: float
    risk_checks: list[dict]
    approved_for_paper: bool
    approved_for_live: bool
```

### 2.4 Data Layer Design

Current Yahoo parquet cache is useful. Keep it, but formalize it:

- `data/adapters/yahoo.py`
- `data/adapters/openbb.py` later
- `data/quality.py`
- `data/cache.py`
- `data/schema.py`

Data quality checks should run before signals:

- Missing bars.
- Duplicate dates.
- Suspicious zero volume.
- Splits/dividend adjustment mismatch.
- Stale data warning.
- Timezone normalization.

### 2.5 Backtest Layer

Recommended sequence:

1. Build a simple internal benchmark engine first.
2. Add VectorBT adapter for fast signal and parameter sweeps.
3. Keep a minimal event-driven engine for execution-like simulations.
4. Defer Lean until multi-asset, intraday, or production-grade event simulation is truly required.

Why:

- VectorBT is designed around pandas/NumPy objects and high-speed quantitative analysis, which matches the current app's daily equity signals.
- Lean is powerful, but heavier operationally and better as a later adapter.

### 2.6 Portfolio Layer

Start with two optimizers:

1. **Simple allocator**
   - Equal weight.
   - Volatility targeting.
   - Max weight caps.
   - Theme/sector caps.

2. **Optimization adapter**
   - PyPortfolioOpt for efficient frontier and expected-return/covariance workflows.
   - Riskfolio-Lib for CVaR, risk parity, hierarchical risk parity, and advanced risk measures.

Portfolio optimization must never return a trade list without explaining constraints and risk.

### 2.7 Execution Layer

Execution must be its own module, not UI code.

Minimum design:

```text
execution/
|-- paper.py
|-- ibkr.py
|-- orders.py
|-- guardrails.py
|-- audit.py
```

Execution flow:

1. Generate `OrderPreview`.
2. Run guardrails.
3. Show preview.
4. User confirms.
5. Paper or live adapter submits.
6. Record audit event.

No live order should be possible without:

- Broker connected.
- Paper/live mode shown clearly.
- Risk checks passed.
- User confirmation.
- Audit log written.

### 2.8 Background Jobs

Streamlit should not do long jobs inline where possible.

Suggested first version:

- Use a simple local job registry backed by JSON/SQLite.
- Use `concurrent.futures.ProcessPoolExecutor` for backtests/optimizations.
- Store job status: queued, running, success, failed.
- Store output files in `runs/<run_id>/`.

Later:

- APScheduler for daily jobs.
- Redis/RQ or Celery only if local job control becomes painful.

### 2.9 Logging and Reproducibility

Every run should record:

- Git commit.
- Date/time.
- Data vendor.
- Data freshness.
- Strategy id.
- Parameters.
- Benchmark.
- Fees/slippage.
- Output hash.

This is what makes future回溯 possible.

## 3. UI / Product Design Review

### 3.1 UX Goal

The user should understand the system in five seconds:

- **Today** tells what matters now.
- **Single Stock** explains one ticker.
- **Portfolio** explains allocation and risk.
- **Strategy Lab** proves or rejects strategies.
- **Execution** turns decisions into reviewed orders.
- **System** explains health, config, and reproducibility.

No page should require the user to remember which research lab produced which signal.

### 3.2 Information Architecture

Recommended navigation:

```text
Today
Single Stock
Portfolio
Strategy Lab
Execution
System
```

Avoid nested tab mazes. Use:

- Top navigation for workflow.
- Left sidebar for global settings.
- Page-local segmented controls for modes.
- Expanders only for details and logs.

### 3.3 Page Design

#### Today

Purpose: morning cockpit.

Top row:

- Market regime.
- Data freshness.
- Portfolio risk.
- Action count.

Main sections:

- Top opportunities.
- Risk alerts.
- Pending execution reviews.
- Last run summary.

Design principle:

- This page should be mostly read-only.
- It should not be a dashboard with 20 equal-weight widgets.

#### Single Stock

Purpose: decide whether a ticker deserves capital.

Layout:

- Header: ticker, price, trend state, latest score.
- Left: chart and key levels.
- Right: decision card with setup, stop, target, invalidation.
- Below: factor breakdown, strategy history, benchmark comparison.

User-friendly detail:

- Explain every score in one short sentence.
- Show units on every metric.
- Put raw indicator tables behind expanders.

#### Portfolio

Purpose: understand current and target risk.

Layout:

- Current vs target allocation.
- Exposure by theme/sector/factor.
- Drawdown and volatility.
- Optimizer recommendation.
- Rebalance preview.

Important:

- Never show optimized weights without constraints.
- Always show "why this changed".

#### Strategy Lab

Purpose: research, not daily operation.

Layout:

- Strategy registry table.
- Approved/probation/archived status.
- Run backtest panel.
- Benchmark comparison.
- Walk-forward validation.
- Parameter sensitivity.

Important:

- The main button should not be "Run everything".
- Let the user select strategy, universe, period, and benchmark.

#### Execution

Purpose: safe order handling.

Layout:

- Paper/live mode at top, visually unmistakable.
- Broker status.
- Order preview.
- Risk checks.
- Manual confirmation.
- Audit log.

Important:

- Default must be paper mode.
- Live mode requires extra friction.

#### System

Purpose: make the system understandable later.

Layout:

- Config health.
- Dependency health.
- Data cache status.
- Git commit.
- Last jobs.
- Local setup reminders.

This solves the "downloaded it later, how do I reconnect everything?" problem.

## 4. Lessons From The Reference Repos

### OpenBB

Useful pattern:

- Unified access layer for many data sources.
- Terminal/research experience organized around discovering and inspecting financial data.

How DataOrca should borrow it:

- Build `data/adapters/` with a common interface.
- Do not make the UI know whether data came from Yahoo, OpenBB, IBKR, or a local file.
- Add a command/search-like ticker lookup later.

Avoid:

- Rebuilding a full Bloomberg/OpenBB clone.

Source: [OpenBB Docs](https://docs.openbb.co/)

### Microsoft Qlib

Useful pattern:

- Research-to-production workflow for AI quant ideas.
- Clear separation between data, model, backtest, portfolio, and workflow.

How DataOrca should borrow it:

- Keep AI factor/model experiments in Research Mode.
- Promote only validated outputs to Portfolio Mode.
- Store experiment metadata and results.

Avoid:

- Making Qlib a hard dependency of the main app.

Sources: [Qlib GitHub](https://github.com/microsoft/qlib), [Microsoft AI for Finance tools](https://www.microsoft.com/en-us/research/project/ai-for-finance/tools/)

### vn.py

Useful pattern:

- Event-driven trading architecture.
- Clear separation between gateway, strategy, app, and engine.

How DataOrca should borrow it:

- Use gateway-like broker adapters.
- Keep execution isolated from strategy research.
- Treat IBKR as one gateway, not as a global app dependency.

Avoid:

- Pulling in a full CTA/futures framework before the asset scope requires it.

Source: [vn.py official site](https://www.vnpy.org/)

### QuantConnect Lean

Useful pattern:

- Algorithm Framework separates alpha, portfolio construction, risk, and execution.
- Supports research, backtesting, optimization, and live trading.

How DataOrca should borrow it:

- Adopt the conceptual separation:
  - Signal/alpha.
  - Portfolio construction.
  - Risk management.
  - Execution.
- Consider Lean later for event-driven multi-asset backtests.

Avoid:

- Starting with Lean as the core runtime. It will add operational weight early.

Source: [QuantConnect algorithm engine docs](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/algorithm-engine)

### Backtrader

Useful pattern:

- Simple strategy class lifecycle.
- Good educational event-driven model.

How DataOrca should borrow it:

- Use the concept of strategy lifecycle hooks only if internal strategies need event-driven simulation.

Avoid:

- Adding both Backtrader and Lean in the same early rebuild.

### VectorBT

Useful pattern:

- Backtesting directly on pandas/NumPy objects.
- Fast parameter sweeps and vectorized signal research.

How DataOrca should borrow it:

- Make it the first serious backtest/validation adapter.
- Use it for daily equity and theme strategies.
- Run sweeps outside page render and cache results.

Source: [VectorBT docs](https://vectorbt.dev/), [VectorBT features](https://vectorbt.dev/getting-started/features/)

### FinRL

Useful pattern:

- RL research pipeline for trading agents.

How DataOrca should borrow it:

- Keep as an isolated research sandbox only.
- Never promote an RL strategy without long paper-trading validation.

Avoid:

- Putting RL output directly into live execution.

### Riskfolio-Lib

Useful pattern:

- Advanced portfolio optimization and risk objectives.

How DataOrca should borrow it:

- Use for advanced allocation after simple optimizers are stable.
- Expose objective, constraints, and risk contribution clearly in the UI.

Source: [Riskfolio-Lib portfolio optimization docs](https://riskfolio-lib.readthedocs.io/en/latest/portfolio.html)

### PyPortfolioOpt

Useful pattern:

- Practical portfolio optimization workflow.

How DataOrca should borrow it:

- Use for initial efficient-frontier and max-Sharpe/min-vol workflows.
- Keep outputs constrained and explainable.

Source: [PyPortfolioOpt PyPI/docs entry](https://pypi.org/project/pyportfolioopt/)

### TA-Lib Python

Useful pattern:

- Standard technical indicator library.

How DataOrca should borrow it:

- Use as optional acceleration/standardization layer.
- Keep pandas-native fallback to avoid installation friction.

Sources: [TA-Lib official site](https://ta-lib.org/), [TA-Lib Python GitHub](https://github.com/TA-Lib/ta-lib-python)

## 5. Recommended Build Strategy

### Step 1: Stabilize Current App

- Keep current app functional.
- Add System page.
- Add strategy registry.
- Add shared result schema.
- Move heavy code into modules.

### Step 2: Split UI Pages

Create:

- `pages/today.py`
- `pages/single_stock.py`
- `pages/portfolio.py`
- `pages/strategy_lab.py`
- `pages/execution.py`
- `pages/system.py`

Keep only navigation/bootstrap in `app.py`.

### Step 3: Add Core Services

Create:

- `core/config.py`
- `core/runtime.py`
- `core/results.py`
- `data/cache.py`
- `backtesting/benchmarks.py`
- `strategies/registry.py`

### Step 4: Add VectorBT Adapter

- Implement one approved strategy end to end.
- Compare results with current engine.
- Cache outputs.
- Show benchmark table.

### Step 5: Add Portfolio Optimizer

- Start with simple volatility target and caps.
- Add PyPortfolioOpt.
- Add Riskfolio-Lib later.

### Step 6: Add Paper Execution

- Before IBKR live orders, build paper broker.
- Every system recommendation becomes paper/audit first.

## 6. System Resource Controls

Add these controls before new heavy features:

- Max universe size per run.
- Max parameter combinations per run.
- Max backtest years per quick run.
- Batch mode for large runs.
- Cache invalidation button.
- Job cancel button.
- Memory warning if large arrays are requested.
- Optional dependency check page.

## 7. UI Design Rules For DataOrca

1. One page equals one job.
2. Top of page must answer the decision question.
3. Every number needs units and benchmark context.
4. Every recommendation needs an invalidation condition.
5. Every strategy page must show whether it passed validation.
6. Live trading controls must be visually separate from research controls.
7. Advanced tables go behind expanders.
8. Charts should show fewer, better overlays by default.
9. Never show random/simulated model numbers without a clear placeholder label.
10. Default user path should be Today -> Single Stock or Portfolio -> Execution Review.

## 8. Critical Risks

### Risk 1: Framework Bloat

Mitigation:

- Use adapters and optional imports.
- Add one external library at a time.
- Do not import OpenBB/Qlib/Lean at app startup.

### Risk 2: False Confidence

Mitigation:

- Strategy approval gates.
- Benchmark-first reporting.
- Fees/slippage always on.
- Walk-forward required.

### Risk 3: UI Confusion

Mitigation:

- Remove lab-style clutter from daily pages.
- Use System page for setup/debug.
- Use Strategy Lab for research.

### Risk 4: Unsafe Trading Automation

Mitigation:

- Paper mode first.
- Manual live confirmation.
- Broker isolated behind adapter.
- Hard guardrails and audit logs.

## 9. Developer Definition Of Done

For each new feature:

- It has a module-level owner.
- It has a result schema.
- It does not run on page load unless cheap.
- It has benchmark context if it affects trading.
- It has at least one smoke test or compile test.
- It has user-facing error handling.
- It does not require credentials to render the app.

## 10. UI Definition Of Done

For each page:

- The purpose is clear within five seconds.
- The primary action is obvious.
- The dangerous action is protected.
- The page works with no broker connected.
- Metrics include units and context.
- Empty states tell the user what to do next.
- Slow jobs show progress or queued status.

## 11. Recommendation

Proceed with a staged rebuild, not a rewrite from scratch.

Best next development move:

1. Create `core/`, `data/`, `strategies/`, `backtesting/`, `portfolio/`, and `execution/` folders.
2. Move only one workflow first: Single Stock + benchmark comparison.
3. Add the strategy registry and result schema.
4. Add the Today page after the first workflow is clean.
5. Add VectorBT only after the internal schema is stable.

This keeps the app fast while making room for all planned functionality.
