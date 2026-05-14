# Institutional Multi-Layer Theme Rotation Engine (Institutional Grade)

## Objective

Build a fully automated institutional-grade market intelligence and theme rotation engine capable of:

- Discovering emerging market themes automatically
- Detecting institutional capital rotation
- Ranking sectors/sub-themes/stocks dynamically
- Identifying AI supply chain expansion
- Generating actionable watchlists
- Producing institutional reports automatically
- Operating continuously with scheduled execution
- Supporting Claude Code + DeepSeek + local LLM workflows
- Preventing incomplete execution or silent degradation

---

# System Architecture

```text
Market Data Sources
    ↓
Data Collection Layer
    ↓
Normalization Layer
    ↓
Theme Discovery Engine
    ↓
Theme Clustering Engine
    ↓
Institutional Scoring Engine
    ↓
Rotation Detection Engine
    ↓
Ranking Engine
    ↓
Portfolio Construction Layer
    ↓
Report Generation Layer
    ↓
Dashboard / Alerts / Watchlists
```

---

# Environment Requirements

## Operating System

Recommended:

- Ubuntu 24.04 LTS
- Windows 11 Pro + WSL2 Ubuntu
- macOS Sonoma+

---

# Python Version

```bash
Python 3.12+
```

---

# Required Hardware

## Minimum

- 8-core CPU
- 32GB RAM
- 100GB SSD

## Recommended

- Ryzen 7950X / Intel Ultra
- 64GB RAM
- NVMe SSD
- RTX 4090 / RTX Pro 6000 optional for local inference

---

# Recommended IDE

- VS Code
- Claude Code
- Cursor
- Windsurf

---

# Core Python Dependencies

```bash
pip install pandas
pip install numpy
pip install scipy
pip install scikit-learn
pip install yfinance
pip install requests
pip install websocket-client
pip install pandas-ta
pip install ta
pip install pyarrow
pip install fastparquet
pip install openpyxl
pip install matplotlib
pip install plotly
pip install rich
pip install tqdm
pip install diskcache
pip install schedule
pip install aiohttp
pip install uvloop
pip install duckdb
pip install sqlalchemy
pip install psycopg2-binary
pip install redis
pip install sentence-transformers
pip install transformers
pip install torch
pip install accelerate
pip install langchain
pip install chromadb
pip install faiss-cpu
pip install rapidfuzz
pip install python-dotenv
```

---

# Recommended APIs

## Free

- Yahoo Finance
- Finviz
- TradingView
- SEC EDGAR

## Professional

- Polygon.io
- Finnhub
- Intrinio
- Unusual Whales
- Benzinga
- Databento

---

# Database Layer

## Recommended Stack

```text
DuckDB -> Fast local analytics
PostgreSQL -> Persistent structured data
Redis -> Real-time cache
Parquet -> Historical storage
```

---

# Folder Structure

```text
institutional_rotation_engine/
│
├── config/
├── data/
│   ├── raw/
│   ├── normalized/
│   ├── parquet/
│   └── cache/
│
├── ai_strategies/
│   ├── themes.py
│   ├── scoring.py
│   ├── clustering.py
│   ├── rotation.py
│   ├── signals.py
│   ├── regime.py
│   └── portfolio.py
│
├── collectors/
├── scanners/
├── reports/
├── dashboards/
├── prompts/
├── llm/
├── tests/
├── logs/
├── notebooks/
└── scripts/
```

---

# Multi-Layer Theme System

# Layer 1 — Macro Themes

## Examples

```python
MACRO_THEMES = {
    "Artificial Intelligence",
    "Energy",
    "Defense",
    "Robotics",
    "Quantum Computing",
    "Cybersecurity",
    "Biotech",
    "Fintech",
    "Cloud Infrastructure",
    "Space",
    "Autonomous Vehicles",
    "Industrial Automation",
}
```

---

# Layer 2 — Sub Themes

## AI Examples

```python
AI_SUBTHEMES = {
    "AI Compute",
    "AI Networking",
    "AI Optical",
    "AI Memory",
    "AI Cooling",
    "AI Power",
    "AI Data Centers",
    "AI Software",
    "AI Agents",
    "AI Security",
    "AI Inference",
    "AI Edge",
}
```

---

# Layer 3 — Industry Clusters

```python
INDUSTRY_CLUSTERS = {
    "Silicon Photonics",
    "800G Optical",
    "HBM Memory",
    "Liquid Cooling",
    "Power Distribution",
    "GPU Servers",
    "Inference Infrastructure",
    "Agentic AI Platforms",
}
```

---

# Layer 4 — Stock Universe

```python
STOCKS = {
    "NVDA",
    "AMD",
    "AVGO",
    "MRVL",
    "LITE",
    "COHR",
    "AAOI",
    "MU",
    "VRT",
    "ETN",
}
```

---

# Theme Discovery Engine

## Objective

Automatically discover emerging themes from market behavior.

---

# Inputs

- Top gainers
- Relative strength leaders
- Unusual volume
- Options flow
- News clustering
- Earnings transcripts
- SEC filings
- Social momentum
- Institutional ownership changes

---

# Theme Discovery Logic

```python
theme_score = (
    0.35 * momentum +
    0.20 * relative_strength +
    0.15 * volume_expansion +
    0.10 * options_activity +
    0.10 * institutional_flow +
    0.10 * earnings_revision
)
```

---

# Theme Clustering Engine

## Goal

Detect hidden relationships between stocks.

---

# Clustering Inputs

- Earnings keywords
- Product descriptions
- SEC filings
- Supply chain relationships
- Price correlation
- Volume synchronization
- Institutional co-ownership
- Semantic embeddings

---

# Recommended AI Models

## Local Models

```text
DeepSeek V3
Qwen 2.5
Llama 3.1
Mixtral
```

## Embedding Models

```text
bge-large-en
e5-large-v2
all-mpnet-base-v2
```

---

# Semantic Classification

## Example

```text
LITE
COHR
AAOI
MRVL
```

Automatically classified into:

```text
AI Optical Networking
```

---

# Institutional Rotation Detection

# Core Concept

Detect capital rotation before mainstream recognition.

---

# Example Rotation

```text
GPU → HBM → Power → Cooling → Optical → Networking → Software
```

---

# Rotation Signals

## Strong Signals

- Sector breadth expansion
- Rising correlation
- Volume acceleration
- Relative strength leadership
- ETF inflows
- Institutional accumulation
- Options sweep activity

---

# Rotation Strength Formula

```python
rotation_strength = (
    0.30 * breadth +
    0.25 * relative_strength +
    0.20 * volume_trend +
    0.15 * options_flow +
    0.10 * institutional_accumulation
)
```

---

# Institutional Scoring Engine

# Six-Factor Model

```python
institutional_score = (
    0.35 * momentum +
    0.20 * relative_strength +
    0.15 * earnings_revision +
    0.15 * ai_exposure +
    0.10 * institutional_flow +
    0.05 * volatility_quality
)
```

---

# AI Exposure Score

## Scale

```text
0.0 → No AI exposure
1.0 → Pure AI infrastructure exposure
```

---

# Exposure Factors

- Revenue dependence
- AI-related earnings mentions
- Product alignment
- Capex beneficiaries
- Supply chain exposure

---

# Market Regime Engine

# Detect Market Conditions

## Regimes

```text
Risk-On
Risk-Off
AI Expansion
Late-Cycle Momentum
Liquidity Contraction
Defensive Rotation
```

---

# Regime Inputs

- VIX
- Yield curve
- Dollar index
- Liquidity
- Breadth
- Sector leadership
- Credit spreads

---

# Portfolio Construction Layer

# Portfolio Types

## Aggressive

```text
Top 10 momentum leaders
```

## Institutional

```text
High-quality rotational leaders
```

## AI Infrastructure

```text
AI supply chain concentration
```

## Long-Term Compounders

```text
Dominant infrastructure monopolies
```

---

# Risk Management

# Mandatory Rules

## Position Limits

```python
MAX_POSITION_SIZE = 0.10
MAX_THEME_EXPOSURE = 0.35
MAX_DRAWDOWN = 0.15
```

---

# Stop Logic

## Recommended

```text
ATR trailing stops
Volatility-adjusted exits
Relative strength deterioration
```

---

# Options Layer (Advanced)

# LEAPS System

## Features

- DITM call selection
- Greeks calculation
- Rolling logic
- Earnings avoidance
- IV regime adaptation

---

# Greeks Required

```text
Delta
Gamma
Theta
Vega
IV Rank
IV Percentile
```

---

# Automation Layer

# Scheduling

## Windows

```text
Task Scheduler
```

## Linux/macOS

```bash
cron
```

---

# Example Cron

```bash
0 16 * * 1-5 python scan_market.py
```

---

# Daily Workflow

```text
04:00 PM → Download market data
04:10 PM → Normalize data
04:20 PM → Run scanners
04:30 PM → Detect themes
04:40 PM → Run clustering
04:50 PM → Calculate rankings
05:00 PM → Generate reports
05:10 PM → Push alerts
```

---

# Dashboard Layer

# Recommended Stack

```text
Streamlit
Plotly Dash
Grafana
```

---

# Dashboard Features

- Live theme rankings
- Institutional flows
- Relative strength maps
- Theme rotation map
- Correlation heatmaps
- Watchlists
- Signal feed

---

# Alert System

# Delivery Methods

- Discord
- Telegram
- Slack
- Email
- SMS

---

# Example Alert

```text
AI Optical rotation strengthening

AAOI +12%
LITE breakout
COHR unusual volume

Rotation Score: 8.9/10
```

---

# Claude Code Integration

# Required Principles

## Never allow silent simplification

Mandatory:

- Full file generation
- No omitted sections
- No placeholder logic
- No pseudo-code in production files
- No hidden TODO sections
- No "implement later" comments

---

# Mandatory Execution Standards

## Claude/DeepSeek Instructions

```text
Always generate complete implementations.

Never shorten:
- scoring logic
- ranking systems
- rotation detection
- clustering systems
- scheduling
- database models
- API integrations

Never replace production code with placeholders.

Never omit:
- imports
- dependencies
- configuration
- error handling
- retries
- logging
- caching
- persistence
```

---

# Required Logging

## All modules must log:

- execution time
- API failures
- retry attempts
- theme changes
- ranking changes
- rotation signals

---

# Backtesting Layer

# Required Metrics

```text
CAGR
Sharpe Ratio
Sortino
Max Drawdown
Win Rate
Profit Factor
Exposure
Turnover
```

---

# Benchmark Comparison

## Benchmarks

```text
SPY
QQQ
SOXX
SMH
```

---

# Future Expansion

# Advanced Features

- Insider transaction tracking
- Hedge fund 13F parsing
- Earnings transcript AI parsing
- Supply chain graph mapping
- Correlation network graph
- ETF decomposition engine
- AI capex tracking
- Macro liquidity overlay
- Global theme synchronization

---

# Institutional Workflow Summary

```text
Collect Data
    ↓
Normalize Data
    ↓
Detect Leaders
    ↓
Discover Themes
    ↓
Cluster Stocks
    ↓
Detect Rotation
    ↓
Rank Opportunities
    ↓
Build Portfolio
    ↓
Manage Risk
    ↓
Generate Reports
    ↓
Repeat Daily
```

---

# Final Objective

Build a continuously learning institutional-grade system capable of:

- detecting future market leadership early
- identifying AI capital expansion paths
- front-running sector rotation
- discovering hidden infrastructure beneficiaries
- dynamically reallocating exposure
- outperforming static momentum systems

---

# End State

The final system should operate as:

```text
Institutional AI Rotation Intelligence Platform
```

capable of competing with:

- hedge fund thematic systems
- institutional factor models
- sector rotation desks
- AI infrastructure research teams
