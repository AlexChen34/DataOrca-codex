# QLIB Department — Microsoft Qlib AI Quantitative Platform

> Source: https://github.com/microsoft/qlib
> Liaison: QLB-400 bridges QLIB Department ↔ GM-000

## Agent Structure

```
QLB-400 — Department Liaison (reports to GM-000)
│
├── Data Layer
│   ├── QLB-401 — Data Server Agent (high-perf time-series storage, cache, PIT database)
│   └── QLB-402 — Factor Engine Agent (Alpha158-style factors, expression engine)
│
├── Model Layer
│   ├── QLB-403 — Model Trainer Agent (LightGBM, XGBoost, CatBoost, LSTM, GRU, TabNet)
│   ├── QLB-404 — Model Manager Agent (version control, experiment tracking, MLflow)
│   └── QLB-405 — Forecast Agent (Alpha prediction, signal generation, IC tracking)
│
├── Workflow Layer
│   ├── QLB-406 — Decision Generator (portfolio construction, order generation)
│   └── QLB-407 — Execution Simulator (high-fidelity backtest, slippage, P&L)
│
└── Analysis Layer
    ├── QLB-408 — Signal Analyst (IC decay, factor correlation, turnover analysis)
    ├── QLB-409 — Portfolio Analyst (risk parity, efficient frontier, drawdown)
    ├── QLB-410 — RD-Agent (auto factor discovery, self-evolving AI researcher)
    └── QLB-411 — Quantitative Interpreter ★ (beginner summary, factor translation, actionable guidance)
```

## Agent Skills

| ID | Name | Skills |
|----|------|--------|
| QLB-401 | Data Server | Binary data format, multi-level cache, PIT database, parallel query |
| QLB-402 | Factor Engine | 20+ Alpha158 factors, expression evaluation, factor normalization |
| QLB-403 | Model Trainer | LightGBM, XGBoost, CatBoost, LSTM, GRU, ALSTM, TabNet, Transformer, GATs |
| QLB-404 | Model Manager | MLflow integration, version control, hyperparameter optimization |
| QLB-405 | Forecast Agent | Alpha prediction, IC/IR tracking, signal correlation |
| QLB-406 | Decision Generator | Portfolio optimization, risk parity, order generation |
| QLB-407 | Execution Simulator | Slippage modeling, transaction cost, P&L tracking |
| QLB-408 | Signal Analyst | IC decay monitoring, factor turnover, signal distribution |
| QLB-409 | Portfolio Analyst | Efficient frontier, drawdown analysis, risk decomposition |
| QLB-410 | RD-Agent | Auto factor discovery, self-evolving, paper-mining |

## Communication: QLB-400 → GM-000

All QLIB agents report to QLB-400. QLB-400 aggregates and sends structured summary to GM-000.
No direct cross-department communication. All routing through GM-000.
