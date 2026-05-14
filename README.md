# 🐋 DataOrca — AI Hedge Fund Terminal

> Multi-Strategy · Multi-Agent · Real Yahoo Finance · Streamlit

DataOrca integrates **4 independent AI departments** (60+ agents), real-time Yahoo Finance data, 7 trading strategies, multi-agent analysis, options trading, and quantitative factor research into a single bilingual (EN/中文) Streamlit dashboard.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🚀 Quick Start

```bash
git clone https://github.com/AlexChen34/DataOrca.git
cd DataOrca
pip install streamlit yfinance plotly pandas numpy ib_insync ibapi --break-system-packages
streamlit run app.py
```

Open http://localhost:8526. This copied workspace includes `.streamlit/config.toml`, so Streamlit defaults to port `8526`.

---

## 📊 Features

### 11 Interactive Tabs
| Tab | Description |
|-----|-------------|
| 📊 **Compare** | 7+ strategies benchmarked against Market Buy & Hold |
| 📈 **Charts** | Interactive Plotly candlestick + MACD/RSI/KDJ/Volume with B/S markers |
| 📋 **Trades** | Full trade order history with P&L, win rate, export to CSV |
| ⚡ **Optimizer** | 30-parameter combo optimizer for any strategy |
| 🔄 **Walk-Forward** | Rolling window validation across time periods |
| 🧠 **Skills Lab** | News sentiment, market prediction, report generation |
| 📊 **Daily Analysis** | DSA Department — multi-timeframe scoring, 11-strategy router, trend detection |
| 🧪 **Qlib Lab** | Microsoft Qlib — factor engine (20+ factors), model comparison, signal analysis, QLB-411 beginner guide |
| 🤖 **TradingAgents** | Full 5-layer multi-agent architecture (Analyst → Debate → Trader → Risk → PM) |
| 📈 **Option** | LEAPS options signal generator + profit calculator |
| 📋 **Option List** | Option chain data via local IBKR TWS/API |

### Trading Strategies
- **Trend LEAPS (3x Leverage Sim)** — MA50+MACD trend following with trailing stop
- **Lazy Trend** — Price > MA200, trail stop -15%
- **Momentum Rider** — MA20>50 crossover
- **Trend Surfer** — MA+MACD multi-confirmation
- **MACD+RSI+KDJ** — 4-indicator convergence
- **MA Crossover** — Classic 20/50 MA
- **Momentum Breakout** — 20-period momentum threshold

### Technical Indicators
- MACD (20,50,9) · RSI (14) · KDJ (9,3,3)
- MA (5,20,50,200) · Volume MA (5,10)
- Bollinger Bands · ATR (14) · Beta · Volatility

---

## 🏗️ Architecture

```
app.py (Streamlit Frontend)
│
├── Strategy Engine (7 strategies · backtest · optimizer · walk-forward)
├── TradingAgents Layer (5-layer multi-agent analysis)
│   ├── Analyst Team (Fundamentals · Sentiment · News · Technical)
│   ├── Researcher Debate (Bull vs Bear · 1-3 rounds)
│   ├── Trader Agent (Direction · Confidence · Position)
│   ├── Risk Management (Aggressive · Neutral · Conservative)
│   └── Portfolio Manager (3-vote approval)
├── Skills Lab (News RSS · Prediction · Report)
├── Options Module (LEAPS signals · Profit calculator)
├── IBKR TWS/API (ibkr_native.py · Option chain data)
└── I18N (EN/中文 bilingual)
```

---

## 🤖 Agent Skills (60+ Agents · 4 Independent Departments)

| Department | Agents | Skills |
|-----------|--------|--------|
| **Harness Layer** | HAR-100, MEM-110, EXP-120, OBS-130, VAL-140, REC-150 | Orchestration, Memory, Validation, Recovery |
| **Engineering** | ENG-201~215 | Code Inspector, Bug Reproducer, Root Cause, Patch Validator |
| **QA & Security** | QA-401~403 | Testing, Penetration, Regression Guard |
| **Trading Strategy** | TRD-300~331 | Research, Strategy, Backtest, Risk, Portfolio, Evolution |
| **DSA Department** ★ | DSA-400~406 | Multi-timeframe scoring, trend analysis, 11-strategy router, volume, risk |
| **QLIB Department** ★ | QLB-400~411 | Factor engine (20+), model training, signal analysis, portfolio optimization, beginner interpreter |

### Engineering Principles (Karpathy-Skills)
- **Think Before Coding** — Expose assumptions before writing
- **Simplicity First** — 5 lines working > 50 lines framework
- **Surgical Changes** — Each commit ≤ 3 sections
- **Goal-Driven Execution** — Verify before claiming "done"

### Agent Communication (Hermes-Agent)
- **MAX_DEPTH = 2** — Parent→Child OK, Child→Grandchild blocked
- **Iteration Budgets** — Each agent gets ONE pass
- **Isolated Context** — Minimal context, no shared memory pools
- **Structured Output** — Consistent dict format for all results

---

## 🎨 Design Principles

- **Dark theme** (Catppuccin Mocha) with terminal aesthetics
- **Plotly interactive charts** with range slider for pan/zoom
- **Bilingual** EN/中文 with instant switching
- **Open text ticker input** with recent search history
- **Responsive** layout for desktop trading

---

## 📦 Dependencies

- `streamlit` — Web UI framework
- `yfinance` — Yahoo Finance data
- `plotly` — Interactive charts
- `pandas` / `numpy` — Data processing
- `ib_insync` / `ibapi` — IBKR TWS/API integration
- SQLite — Trade history persistence

---

## 📄 References & Citations

- [TradingAgents: Multi-Agents LLM Financial Trading Framework](https://github.com/TauricResearch/TradingAgents) — TauricResearch, arXiv:2412.20138
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) — NousResearch, self-improving AI agent framework
- [andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills) — Karpathy engineering principles
- [awesome-finance-skills](https://github.com/rkiding/awesome-finance-skills) — Financial analysis skill collection
- Yahoo Finance data via `yfinance` library
- IBKR TWS/API via `ibapi` / `ib_insync`

---

## 📜 License

MIT License — see [LICENSE](LICENSE) file for details.

---

## ⚠️ Disclaimer

This software is for **research and educational purposes only**. It does not constitute financial, investment, or trading advice. Past performance does not guarantee future results. Trading involves substantial risk of loss.
