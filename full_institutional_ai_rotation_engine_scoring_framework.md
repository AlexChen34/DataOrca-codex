# Full Institutional AI Rotation Engine — Classification + Ranking + Scoring Framework

## Purpose

This document defines the FULL institutional-grade classification, ranking, scoring, filtering, portfolio construction, and risk allocation framework for the AI Rotation Engine.

This specification is intended for Claude Code implementation.

This is NOT a simplified retail momentum system.

This framework is designed for:

- AI infrastructure supercycle investing
- institutional-quality thematic rotation
- robust multi-factor ranking
- regime-aware portfolio construction
- realistic execution modeling
- cross-theme diversification
- scalable future expansion

The objective is:

1. Avoid hindsight bias
2. Avoid single-theme concentration
3. Avoid generic momentum contamination
4. Capture AI capex supercycle alpha
5. Maintain institutional-grade robustness
6. Support future walk-forward/live deployment

This document defines:

- Theme taxonomy
- Universe construction
- Theme scoring
- Multi-factor ranking
- Hierarchical ranking engine
- Portfolio construction
- Risk controls
- Correlation controls
- Regime framework
- Rebalance logic
- Final scoring formulas

Everything below is mandatory unless explicitly marked optional.

---

# SECTION 1 — MASTER THEME TAXONOMY

The system must classify all stocks into thematic AI-supercycle groups.

A stock MAY belong to multiple themes.

Each stock MUST contain:

```python
{
    "ticker": "NVDA",
    "themes": [...],
    "primary_theme": "AI_GPU_COMPUTE",
    "ai_exposure_score": 1.0,
}
```

---

# MASTER THEMES

## 1. AI_GPU_COMPUTE

Core AI compute layer.

### Tickers

NVDA
AMD
AVGO
INTC
QCOM
TXN
ARM
ADI
MCHP
ON
MPWR
AMAT
LRCX
KLAC
MU
SMCI

---

## 2. AI_ASIC_CUSTOM_SILICON

AI accelerators and hyperscaler custom silicon ecosystem.

### Tickers

AVGO
MRVL
AMD
NVDA
ARM
ADI

---

## 3. HBM_MEMORY_STORAGE

HBM, enterprise storage, AI memory bandwidth.

### Tickers

MU
WDC
STX
TXN
ADI
ON
MPWR
MCHP

---

## 4. OPTICAL_NETWORKING

AI datacenter optical interconnect.

### Tickers

LITE
COHR
AAOI
CIEN
FN
GLW
IPGP
CRDO
ALAB
NOK
AXTI
FLEX
JBL
CLS

---

## 5. CPO_SILICON_PHOTONICS

Co-packaged optics and silicon photonics.

### Tickers

AAOI
LITE
COHR
GLW
AXTI
AVGO
MRVL
CIEN

---

## 6. AI_NETWORKING_SWITCHING

AI switching and high-speed ethernet.

### Tickers

ANET
CSCO
FFIV
CIEN
CRDO
ALAB
AVGO
MRVL
HPE
DELL

---

## 7. DATACENTER_INFRASTRUCTURE

AI datacenter infrastructure.

### Tickers

SMCI
DELL
HPE
VRT
ETN
JCI
TT
CARR
EMR
NVT

---

## 8. COOLING_THERMAL_MANAGEMENT

Cooling and thermal infrastructure.

### Tickers

VRT
TT
CARR
JCI
IR
EMR
NVT
ETN
HUBB

---

## 9. DATACENTER_POWER_ELECTRICAL

Electrical infrastructure and datacenter power systems.

### Tickers

VRT
ETN
HUBB
NVT
PWR
FIX
EME
GEV
EMR
JCI
IR
HON

---

## 10. GRID_UTILITIES_POWER_DEMAND

Grid expansion and AI electricity demand.

### Tickers

SO
DUK
NEE
D
CEG
VST
TLN
PEG
EIX

---

## 11. NUCLEAR_AI_THEME

AI nuclear power and next-generation energy.

### Tickers

CEG
VST
TLN
BWXT
SMR
OKLO

---

## 12. DATACENTER_REITS_INFRA

Datacenter REITs and digital infrastructure.

### Tickers

AMT
CCI
PLD
EQIX
DLR
SPG

---

## 13. AI_SOFTWARE_PLATFORM

AI software infrastructure layer.

### Tickers

MSFT
ORCL
CRM
NOW
SNOW
PLTR
MDB
DDOG
NET
PANW
CRWD
ADBE

---

## 14. AI_AGENT_APPLICATION_LAYER

AI workflow, automation, and enterprise AI agents.

### Tickers

MSFT
NOW
CRM
PLTR
SNOW
MDB
DDOG
NET

---

## 15. CYBERSECURITY_AI

AI cybersecurity and AI-native protection.

### Tickers

PANW
CRWD
NET
FTNT
ZS
OKTA

---

## 16. HYPERSCALER_AI_CAPEX

Hyperscalers driving AI capex.

### Tickers

MSFT
AMZN
META
GOOGL
ORCL
IBM
TSLA
NFLX

---

## 17. INDUSTRIAL_AI_AUTOMATION

Industrial automation and AI manufacturing.

### Tickers

GE
HON
CAT
DE
EMR
IR
JCI
ETN
RTX
BA

---

## 18. AI_TELECOM_FIBER_BACKBONE

Fiber backbone and telecom infrastructure.

### Tickers

CIEN
NOK
VZ
T
TMUS
GLW
CCI

---

## 19. EDGE_AI_CONSUMER

Consumer AI and edge AI ecosystem.

### Tickers

AAPL
QCOM
TSLA
AMZN
META
GOOGL
NFLX
SQ

---

## 20. FINANCIAL_AI_INFRA

Payments, financial infrastructure, AI finance.

### Tickers

V
MA
JPM
GS
MS
BLK
SCHW
BAC

---

## 21. AI_HEALTHCARE_COMPUTE

Healthcare compute and AI-driven diagnostics.

### Tickers

LLY
ISRG
TMO
DHR
SYK
ABT
REGN
VRTX
UNH
BSX
MDT
EW

---

## 22. DEFENSE_SOVEREIGN_AI

Defense AI and sovereign compute.

### Tickers

RTX
LMT
BA
BWXT
GE
PLTR

---

## 23. ENERGY_AI_SUPERCYCLE

Energy demand from AI infrastructure.

### Tickers

XOM
CVX
COP
EOG
SLB
CEG
VST
TLN
NEE

---

## 24. BENCHMARKS_AND_MACRO

Macro regime and benchmark assets.

### Tickers

SPY
QQQ
SMH
SOXX
VIX
HYG
TLT
SGOV

---

# SECTION 2 — AI EXPOSURE SCORING

Every stock MUST receive an AI exposure score.

Range:

```python
0.0 -> 1.0
```

---

# SCORE DEFINITIONS

| Score | Meaning |
|---|---|
| 1.00 | Direct AI compute infrastructure core |
| 0.90 | Major AI beneficiary |
| 0.80 | Strong AI infrastructure exposure |
| 0.70 | Significant AI platform exposure |
| 0.50 | Partial AI ecosystem exposure |
| 0.30 | Indirect AI exposure |
| 0.00 | Non-AI defensive exposure |

---

# EXAMPLE SCORES

| Ticker | AI Exposure Score |
|---|---:|
| NVDA | 1.00 |
| AVGO | 0.95 |
| ANET | 0.93 |
| VRT | 0.92 |
| CRDO | 0.90 |
| PLTR | 0.82 |
| MSFT | 0.75 |
| AMZN | 0.72 |
| AAPL | 0.40 |
| KO | 0.00 |

---

# SECTION 3 — HARD FILTER ENGINE

All stocks MUST pass hard filters before ranking.

---

# REQUIRED HARD FILTERS

## Price Filter

```python
close > 10
```

---

## Market Cap Filter

```python
market_cap > 5B
```

---

## Liquidity Filter

```python
avg_daily_dollar_volume > 20M
```

Preferred:

```python
> 50M
```

---

## IPO Seasoning Filter

```python
listed_days > 252
```

---

## Spread Filter

```python
spread < 0.5%
```

---

## Volatility Sanity Filter

Reject extreme unstable names.

Example:

```python
ATR_20 / close < 0.12
```

---

## Trend Structure Filter

Require:

```python
close > 200SMA
```

---

# SECTION 4 — REGIME ENGINE

The strategy must use multi-factor macro regime detection.

---

# REGIME FACTORS

| Factor | Weight |
|---|---:|
| SPY > 200SMA | 25% |
| QQQ > 200SMA | 25% |
| HYG/TLT > 100SMA | 25% |
| VIX < 25 | 25% |

---

# REGIME SCORE

Example:

```python
regime_score = sum(active_weights)
```

---

# REGIME STATES

| Score | State |
|---|---|
| >= 75 | FULL_RISK_ON |
| 50-74 | MODERATE_RISK |
| 25-49 | DEFENSIVE |
| <25 | RISK_OFF |

---

# TARGET EXPOSURE

| State | Exposure |
|---|---:|
| FULL_RISK_ON | 100% |
| MODERATE_RISK | 70% |
| DEFENSIVE | 40% |
| RISK_OFF | 0-20% |

---

# SECTION 5 — MULTI-FACTOR RANKING ENGINE

This is the core alpha engine.

DO NOT use pure momentum.

The system MUST use composite ranking.

---

# FINAL COMPOSITE SCORE

```python
final_score = (
    0.35 * momentum_score
  + 0.20 * relative_strength_score
  + 0.15 * earnings_revision_score
  + 0.15 * ai_exposure_score
  + 0.10 * institutional_flow_score
  + 0.05 * volatility_quality_score
)
```

---

# SECTION 6 — FACTOR DEFINITIONS

---

# 1. MOMENTUM SCORE (35%)

Use medium-term institutional momentum.

DO NOT use short-term momentum.

---

# REQUIRED MOMENTUM FORMULA

```python
mom_12_1 = close[t-21] / close[t-252] - 1
```

This means:

- 12-month momentum
- excluding most recent 1 month

---

# NORMALIZATION

Convert to percentile rank.

```python
momentum_score = percentile_rank(mom_12_1)
```

Range:

```python
0 -> 1
```

---

# 2. RELATIVE STRENGTH SCORE (20%)

Measure performance relative to theme peers.

---

# FORMULA

```python
relative_strength = (
    stock_return_3m
    - theme_average_return_3m
)
```

---

# NORMALIZATION

Convert to percentile ranking.

```python
relative_strength_score = percentile_rank(relative_strength)
```

---

# 3. EARNINGS REVISION SCORE (15%)

Institutional quality factor.

---

# PRIMARY METRICS

Preferred:

```python
forward_eps_revision
```

If unavailable:

Use:

```python
revenue_growth_yoy
```

and:

```python
operating_margin_expansion
```

---

# EXAMPLE

```python
earnings_revision_proxy = (
    0.7 * revenue_growth_yoy
  + 0.3 * operating_margin_change
)
```

Normalize:

```python
earnings_revision_score = percentile_rank(proxy)
```

---

# 4. AI EXPOSURE SCORE (15%)

Theme weighting factor.

This prevents generic defensive stocks from dominating.

---

# EXAMPLE

| Ticker | Score |
|---|---:|
| NVDA | 1.00 |
| AVGO | 0.95 |
| ANET | 0.93 |
| VRT | 0.92 |
| PLTR | 0.82 |
| AAPL | 0.40 |

---

# 5. INSTITUTIONAL FLOW SCORE (10%)

Detect institutional accumulation.

---

# FORMULA

```python
flow_metric = close / SMA_50
```

Optional enhancement:

```python
relative_volume
```

or:

```python
volume_acceleration
```

Normalize:

```python
institutional_flow_score = percentile_rank(flow_metric)
```

---

# 6. VOLATILITY QUALITY SCORE (5%)

Prefer strong trends with controlled volatility.

---

# FORMULA

```python
volatility_metric = ATR_20 / close
```

Lower is better.

Invert ranking.

```python
volatility_quality_score = 1 - percentile_rank(volatility_metric)
```

---

# SECTION 7 — HIERARCHICAL RANKING ENGINE

DO NOT rank the entire universe together.

This is critical.

---

# STEP 1 — THEME-LEVEL RANKING

Within each theme:

```python
rank_by(final_score)
```

---

# STEP 2 — SELECT TOP PER THEME

Example:

| Theme | Max Candidates |
|---|---:|
| GPU/Semis | 2 |
| Optical | 2 |
| Networking | 2 |
| Power | 2 |
| Software | 2 |
| Utilities/Nuclear | 1 |
| Industrial AI | 1 |

---

# STEP 3 — CROSS-THEME PORTFOLIO CONSTRUCTION

Combine selected leaders.

Then optimize:

- risk
- correlation
- exposure
- volatility

---

# SECTION 8 — CORRELATION CONTROL ENGINE

The system must avoid concentration into one hidden factor.

---

# CORRELATION MATRIX

Compute:

```python
60-day rolling correlation
```

---

# HARD RULE

Reject new position if:

```python
corr(candidate, existing_position) > 0.85
```

Then:

```python
move_to_next_ranked_asset
```

---

# OPTIONAL SUBGROUP CONTROL

Limit:

```python
max 1 stock per micro-subgroup
```

Example:

- no 3 optics names
- no 3 memory names
- no 3 utility names

---

# SECTION 9 — VOLATILITY TARGETING ENGINE

Equal weighting is NOT allowed.

Use inverse-volatility weighting.

---

# REQUIRED VOLATILITY MODEL

```python
vol_20 = returns.rolling(20).std() * sqrt(252)
```

---

# POSITION WEIGHTS

```python
raw_weight = 1 / vol_20
```

Normalize:

```python
weight = raw_weight / raw_weight.sum()
```

---

# HARD LIMITS

## Single Position Limit

```python
max_weight = 0.15
```

---

## Theme Exposure Limit

```python
max_theme_weight = 0.30
```

---

## Semiconductor Exposure Limit

```python
max_semis_weight = 0.35
```

---

# SECTION 10 — EXECUTION ENGINE

Signal generation and execution MUST occur on separate bars.

---

# SIGNAL TIMING

```python
Friday close -> generate signals
```

---

# EXECUTION TIMING

```python
Next trading day open -> execute trades
```

---

# TRANSACTION COST MODEL

## Commission

```python
0.02%
```

---

## Spread Cost

```python
0.03%
```

---

## Slippage

```python
0.05%
```

---

# EXECUTION PRICE MODEL

BUY:

```python
execution_price = open_price * (1 + spread + slippage)
```

SELL:

```python
execution_price = open_price * (1 - spread - slippage)
```

---

# SECTION 11 — PORTFOLIO REBALANCE ENGINE

The system MUST fully rebalance.

No drift-only portfolio.

---

# REBALANCE STEPS

## Step 1

Compute target weights.

---

## Step 2

Compute current weights.

---

## Step 3

Compute delta trades.

```python
delta = target_weight - current_weight
```

---

## Step 4

Execute only required adjustments.

---

# SECTION 12 — EXIT ENGINE

Use multi-factor exits.

---

# REQUIRED EXITS

Exit if ANY:

## Trend Failure

```python
close < 100SMA
```

---

## Momentum Collapse

```python
rank > allowed_rank
```

---

## Relative Strength Failure

```python
relative_strength < theme_median
```

---

## Volatility Shock

```python
ATR_spike > threshold
```

---

## Regime Collapse

```python
regime_state == RISK_OFF
```

---

# SECTION 13 — STRATEGY DEFINITIONS

All strategies share identical infrastructure.

Only universe refresh frequency changes.

---

# S1 — Frozen Initial Universe

Universe selected once at strategy start.

Then frozen permanently.

---

# S2 — Annual Refresh

```python
universe_refresh = 12 months
```

---

# S3 — Semiannual Refresh

```python
universe_refresh = 6 months
```

---

# S4 — Quarterly Refresh

```python
universe_refresh = 3 months
```

---

# SECTION 14 — REQUIRED OUTPUTS

The engine MUST export:

---

# Trade Logs

Include:

- signal_date
- execution_date
- ticker
- side
- shares
- execution_price
- fees
- slippage
- regime_state
- factor_scores

---

# Equity Curve

Include:

- gross_equity
- net_equity
- drawdown
- exposure

---

# Metrics

Include:

- CAGR
- Sharpe
- Sortino
- Calmar
- Max DD
- Win Rate
- Exposure
- Turnover
- Beta vs QQQ
- Correlation vs SMH

---

# SECTION 15 — FINAL IMPLEMENTATION PRINCIPLES

The engine MUST prioritize:

1. realism
2. robustness
3. auditability
4. deployability
5. institutional reproducibility

OVER:

- maximizing CAGR
- minimizing drawdown in-sample
- narrative overfitting
- AI hype concentration

The system must remain valid outside the current AI bubble regime.

