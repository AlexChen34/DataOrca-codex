# Institutional-Grade AI Thematic Rotation Strategy Rebuild Specification

## Purpose

This document defines a full institutional-grade rebuild specification for the AI thematic momentum rotation strategy suite.

The objective is:

1. Eliminate all known backtest contamination risks
2. Remove hidden lookahead bias
3. Reduce survivorship bias
4. Improve portfolio accounting correctness
5. Improve realism of execution assumptions
6. Improve risk-adjusted returns robustness
7. Improve future deployability for live trading
8. Standardize all strategy logic across S1–S4
9. Preserve reproducibility and auditability
10. Create a production-grade framework suitable for further quantitative research

This document is intended to be executed by Claude Code or another coding agent.

The implementation must be treated as a financial-system-grade rebuild.

No shortcuts.

No simplifications.

No omitted edge cases.

No implicit assumptions.

All changes below are mandatory unless explicitly marked optional.

---

# SECTION 1 — GLOBAL DESIGN PRINCIPLES

All strategies must follow these principles:

| Principle | Requirement |
|---|---|
| No lookahead bias | Signals must only use information available at signal generation time |
| No hindsight universe selection | Universe constituents must reflect historically available information |
| Reproducible execution | Every trade decision must be reproducible from logs |
| Deterministic behavior | Same inputs must always generate same outputs |
| Event ordering correctness | Signal generation and execution must occur on separate bars |
| Realistic execution | Include slippage, spread, commissions, and delayed execution |
| Risk normalization | Portfolio risk must be controlled, not just capital allocation |
| Explicit accounting | Cash, holdings, fees, slippage, and equity must reconcile exactly |
| Institutional robustness | Strategy must survive regime shifts, not just AI supercycle |

---

# SECTION 2 — CRITICAL REBUILD ITEMS (P0)

These are mandatory before any further backtesting.

---

# P0-1 — REMOVE SAME-BAR LOOKAHEAD BIAS

## Existing Risk

Current pseudocode implies:

```python
weekly:
    calculate momentum using current close
    rank stocks
    buy at same close
```

This is invalid.

A strategy cannot:

1. Know final closing prices
2. Complete ranking
3. Execute at that same closing price

all simultaneously.

This creates same-bar lookahead bias.

This issue alone can materially inflate CAGR and Sharpe.

---

## Required Correction

Signal generation and execution must occur on separate bars.

Mandatory execution flow:

```python
Friday close:
    generate signals

Next trading day open:
    execute trades
```

Alternative acceptable implementation:

```python
Friday close:
    generate signals

Next Friday close:
    execute trades
```

But:

DO NOT:

```python
Friday close signal
Friday close execution
```

---

## Mandatory Architecture

### Step 1 — Signal Date

Signal calculations must use:

```python
signal_date = current_bar_close
```

### Step 2 — Execution Date

Execution must occur at:

```python
execution_date = next_trading_bar
```

### Step 3 — Store Pending Orders

Implement:

```python
pending_orders = []
```

Structure:

```python
{
    "signal_date": dt,
    "execution_date": next_dt,
    "ticker": ticker,
    "side": "BUY" or "SELL",
    "shares": n,
    "reason": reason,
}
```

### Step 4 — Execute On Next Bar

Execution loop:

```python
for order in pending_orders:
    if current_date == order.execution_date:
        execute(order)
```

---

## Mandatory Logging

Every trade must log:

| Field | Required |
|---|---|
| signal_date | yes |
| execution_date | yes |
| signal_price_reference | yes |
| execution_price | yes |
| slippage | yes |
| fees | yes |
| ranking | yes |
| momentum score | yes |
| regime state | yes |
| exit reason | yes |

---

# P0-2 — REMOVE SURVIVORSHIP + HINDSIGHT UNIVERSE BIAS

## Existing Problem

Current universe definitions already contain:

- AI winners
- infrastructure leaders
- future outperformers

This introduces:

1. survivorship bias
2. hindsight narrative bias
3. thematic selection contamination

Example:

```python
VRT
ANET
ETN
GEV
```

These are known AI winners after the fact.

Using them in a 2022 historical simulation contaminates the test.

---

## Mandatory Correction

Universe selection must become historically realistic.

---

## REQUIRED IMPLEMENTATION OPTION A (Preferred)

Build time-aware thematic universes.

Example:

```python
AI_UNIVERSE_2022 = [...]
AI_UNIVERSE_2023 = [...]
AI_UNIVERSE_2024 = [...]
```

Rules:

1. Constituents must reflect what was reasonably considered AI thematic exposure at that historical date
2. No future knowledge allowed
3. No retroactive additions
4. All additions/removals must be timestamped

---

## REQUIRED IMPLEMENTATION OPTION B (Acceptable)

Use broad neutral parent universe.

Recommended:

```python
SP500
NASDAQ100
Russell1000
Semiconductor ETF constituents
Infrastructure ETF constituents
```

Then apply thematic filters.

Example:

```python
market_cap > X
avg_dollar_volume > Y
sector in approved_sectors
```

Then momentum ranking.

This is preferred for institutional robustness.

---

## HARD REQUIREMENT

Universe membership must be date-aware.

Example:

```python
if ticker IPO_date > signal_date:
    exclude
```

---

# P0-3 — REBUILD PORTFOLIO ACCOUNTING ENGINE

## Existing Problem

Allocation logic currently:

```python
alloc_per = total_equity / 3
```

without full portfolio rebalance.

This creates:

- unintended drift
- hidden concentration
- uncontrolled winner compounding
- inconsistent capital allocation

---

## Required Correction

Implement a proper portfolio accounting engine.

---

## Mandatory Portfolio State

Portfolio object must track:

```python
cash
holdings
market_value
realized_pnl
unrealized_pnl
fees_paid
slippage_paid
turnover
exposure
net_liquidation_value
```

---

## Mandatory Holding Structure

```python
holdings[ticker] = {
    "shares": n,
    "avg_cost": px,
    "market_price": px,
    "market_value": v,
    "weight": w,
    "entry_date": dt,
}
```

---

## Mandatory Rebalance Model

At rebalance:

### Step 1

Compute target weights.

Example:

```python
target_weight = 1 / number_of_positions
```

or volatility-adjusted.

### Step 2

Compute current weights.

### Step 3

Generate delta orders.

```python
delta = target_weight - current_weight
```

### Step 4

Trade only required delta.

---

## HARD REQUIREMENT

All strategies must rebalance existing holdings.

No drift-only accounting allowed.

---

# SECTION 3 — HIGH PRIORITY REBUILD ITEMS (P1)

---

# P1-1 — ADD TRANSACTION COST MODELING

## Existing Problem

Current backtest assumes frictionless execution.

This is unrealistic.

Weekly rotation strategies are highly sensitive to:

- spread
- slippage
- commissions
- gap execution

---

## Required Cost Model

Mandatory execution costs:

| Cost Type | Required |
|---|---|
| Commission | yes |
| Bid-ask spread | yes |
| Slippage | yes |
| Gap risk penalty | yes |

---

## Default Parameters

### Commission

```python
commission = 0.02%
```

### Spread

```python
spread_cost = 0.03%
```

### Slippage

```python
slippage = 0.05%
```

### Gap Penalty

```python
gap_penalty = abs(open - prev_close)
```

Optional capped version:

```python
gap_penalty_cap = 1%
```

---

## Mandatory Execution Price Model

BUY:

```python
execution_price = open_price * (1 + spread + slippage)
```

SELL:

```python
execution_price = open_price * (1 - spread - slippage)
```

Then apply commissions.

---

# P1-2 — ADD VOLATILITY TARGETING

## Existing Problem

Equal-weighting creates hidden leverage concentration.

Example:

```text
NVDA volatility >> ETN volatility
```

Equal dollars does NOT mean equal risk.

---

## Required Correction

Position sizing must become volatility-adjusted.

---

## Mandatory Volatility Calculation

Use rolling:

```python
20-day realized volatility
```

Example:

```python
vol = returns.rolling(20).std() * sqrt(252)
```

---

## Mandatory Position Sizing

Use inverse volatility sizing.

Example:

```python
raw_weight = 1 / vol
```

Normalize:

```python
weight = raw_weight / raw_weight.sum()
```

---

## HARD RISK LIMITS

Single position maximum:

```python
max_weight = 35%
```

Sector maximum:

```python
max_sector_weight = 60%
```

Semiconductor subgroup maximum:

```python
max_chip_weight = 50%
```

---

# P1-3 — ADD CORRELATION EXPOSURE CONTROL

## Existing Problem

Top 3 often become:

```text
NVDA
AVGO
MRVL
```

This is effectively one trade.

---

## Required Correction

Implement correlation-aware selection.

---

## Mandatory Correlation Check

Compute rolling:

```python
60-day correlation matrix
```

---

## Mandatory Entry Rule

When selecting candidates:

Reject new position if:

```python
corr(candidate, existing_holding) > 0.85
```

Then move to next ranked asset.

---

## Optional Enhancement

Cluster by:

- semis
- networking
- power
- industrials
- software

Limit:

```python
max 1 per subgroup
```

---

# P1-4 — REDESIGN REGIME FILTER

## Existing Problem

Current regime filter:

```python
QQQ > 200SMA
AND
SMH > 200SMA
```

is highly correlated with the traded universe.

This creates double-counting of trend exposure.

---

## Required Correction

Regime filter must become broader and less self-referential.

---

## Required Multi-Factor Regime Filter

Use:

| Signal | Weight |
|---|---|
| QQQ > 200SMA | 25% |
| SPY > 200SMA | 25% |
| Credit spreads healthy | 20% |
| VIX below threshold | 15% |
| SOXX/QQQ relative strength | 15% |

---

## Mandatory Regime Score

Example:

```python
regime_score = sum(active_signals)
```

---

## Required State Logic

| Regime Score | State |
|---|---|
| >= 70% | Risk-On |
| 40%-70% | Reduced Risk |
| < 40% | Risk-Off |

---

## Mandatory Exposure Adjustment

Risk-On:

```python
100% target exposure
```

Reduced Risk:

```python
50% exposure
```

Risk-Off:

```python
0-20% exposure
```

---

# SECTION 4 — MEDIUM PRIORITY REBUILD ITEMS (P2)

---

# P2-1 — IMPROVE MOMENTUM MODEL

## Existing Problem

Current momentum:

```python
0.6 * 3M + 0.4 * 6M
```

uses recent returns directly.

This creates:

- earnings chase
- short-term overreaction
- excessive turnover
- buying parabolic spikes

---

## Required Correction

Implement skip-period momentum.

---

## Mandatory Formula

Preferred:

```python
12M return excluding most recent 1M
```

Example:

```python
mom = close[t-21] / close[t-252] - 1
```

Alternative:

```python
6M excluding last 2 weeks
```

---

## Optional Composite Model

```python
0.5 * 12M_skip1M
+ 0.3 * 6M_skip2W
+ 0.2 * relative_strength_vs_sector
```

---

# P2-2 — IMPROVE EXIT LOGIC

## Existing Logic

```python
exit if rank > 5
```

This is acceptable.

---

## Required Enhancement

Exit engine must become multi-factor.

---

## Mandatory Exit Conditions

Exit if ANY:

### Trend Failure

```python
close < 100SMA
```

### Momentum Collapse

```python
momentum_rank > 5
```

### Relative Strength Failure

```python
RS < sector_median
```

### Volatility Shock

```python
ATR spike > threshold
```

### Earnings Gap Risk

Optional:

```python
reduce before earnings
```

---

# P2-3 — ADD LIQUIDITY FILTERS

## Existing Problem

Current strategy assumes infinite liquidity.

---

## Mandatory Liquidity Rules

Minimum:

```python
avg_daily_dollar_volume > $20M
```

Optional stricter:

```python
> $50M
```

---

## Mandatory Spread Filter

Reject assets with:

```python
spread > 0.5%
```

---

# SECTION 5 — LOW PRIORITY REBUILD ITEMS (P3)

---

# P3-1 — ADD ADVANCED RISK CONTROLS

Optional but recommended.

---

## ATR Position Scaling

```python
position_size ~ 1 / ATR
```

---

## Portfolio Volatility Target

Example:

```python
annualized_portfolio_vol_target = 18%
```

Scale gross exposure dynamically.

---

## Max Drawdown Kill Switch

Example:

```python
if rolling_drawdown > 20%:
    cut exposure by 50%
```

---

## Circuit Breaker

Example:

```python
if VIX > 40:
    force risk reduction
```

---

# SECTION 6 — STANDARDIZED STRATEGY DEFINITIONS

After rebuild, all strategies must share identical infrastructure.

Only universe refresh frequency changes.

---

# S1 — Fixed Universe

## Definition

Fixed historically-valid universe.

No retroactive additions.

Universe frozen at strategy start.

---

## Execution Logic

1. Weekly signal generation
2. Next-bar execution
3. Volatility-adjusted sizing
4. Correlation-aware portfolio construction
5. Multi-factor regime filter
6. Full portfolio rebalance
7. Transaction cost modeling
8. Liquidity-aware execution

---

# S2 — Annual Dynamic

Same infrastructure as S1.

Only difference:

```python
universe_refresh_frequency = 12 months
```

---

# S3 — Semiannual Dynamic

Same infrastructure.

```python
universe_refresh_frequency = 6 months
```

---

# S4 — Quarterly Dynamic

Same infrastructure.

```python
universe_refresh_frequency = 3 months
```

---

# SECTION 7 — MANDATORY BACKTEST VALIDATION FRAMEWORK

The rebuilt system must include validation tooling.

---

# Required Reports

## Equity Curve

Must include:

- gross return
- net return
- drawdown
- exposure

---

## Trade Analytics

Must include:

| Metric | Required |
|---|---|
| win rate | yes |
| avg gain | yes |
| avg loss | yes |
| expectancy | yes |
| avg holding days | yes |
| turnover | yes |
| fees paid | yes |
| slippage paid | yes |

---

## Risk Analytics

Must include:

| Metric | Required |
|---|---|
| Sharpe | yes |
| Sortino | yes |
| Calmar | yes |
| Max DD | yes |
| Exposure | yes |
| Beta vs QQQ | yes |
| Correlation vs SMH | yes |

---

# Mandatory Benchmarking

Compare against:

| Benchmark | Required |
|---|---|
| QQQ | yes |
| SMH | yes |
| SOXX | yes |
| Equal-weight AI basket | yes |
| Risk parity benchmark | yes |

---

# SECTION 8 — HARD IMPLEMENTATION RULES

---

# Rule 1 — No Implicit Data Filling

Never silently replace missing prices with:

```python
0
```

Missing data must:

```python
raise exception
```

or:

```python
skip asset explicitly
```

with logging.

---

# Rule 2 — Explicit NaN Handling

Every indicator must explicitly handle:

- NaN
- missing bars
- IPO dates
- halted trading
- holidays

---

# Rule 3 — Deterministic Sorting

Momentum ranking ties must use:

```python
secondary stable sort
```

Example:

```python
score DESC
then ticker ASC
```

---

# Rule 4 — Timezone Consistency

All timestamps must use:

```python
UTC
```

or consistent exchange timezone.

---

# Rule 5 — Reproducibility

Every backtest must export:

- configuration
- parameters
- universe snapshot
- signals
- trades
- metrics
- equity curve

---

# SECTION 9 — REQUIRED OUTPUT FILES

Claude Code implementation must generate:

| File | Purpose |
|---|---|
| strategy_engine.py | core engine |
| portfolio.py | accounting |
| execution.py | execution simulator |
| universe.py | universe construction |
| signals.py | indicators |
| risk.py | risk controls |
| backtest.py | backtest loop |
| reporting.py | analytics |
| config.yaml | parameters |
| trades.csv | trade log |
| equity.csv | equity curve |
| metrics.json | statistics |

---

# SECTION 10 — FINAL IMPLEMENTATION PRIORITY ORDER

Mandatory implementation order:

## Phase 1

1. Remove lookahead bias
2. Rebuild execution engine
3. Rebuild accounting engine
4. Add transaction costs

---

## Phase 2

5. Rebuild universe methodology
6. Add volatility targeting
7. Add correlation controls
8. Add liquidity filters

---

## Phase 3

9. Redesign regime filter
10. Improve momentum model
11. Improve exits
12. Add advanced risk controls

---

## Phase 4

13. Validation suite
14. Benchmark suite
15. Sensitivity testing
16. Walk-forward testing
17. Monte Carlo robustness testing

---

# FINAL REQUIREMENT

The rebuilt framework must prioritize:

1. realism
2. robustness
3. reproducibility
4. deployability

OVER:

- maximizing CAGR
- maximizing Sharpe
- minimizing drawdown in-sample

A lower CAGR with realistic execution is preferable to inflated backtest performance.

