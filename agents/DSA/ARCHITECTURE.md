# DSA Department — Daily Stock Analysis

> Source: https://github.com/ZhuLinsen/daily_stock_analysis
> Liaison: DSA-400 bridges DSA Department ↔ GM-000

## Agents

| ID | Name | Role |
|----|------|------|
| DSA-401 | Technical Analyst | Multi-timeframe scoring: weekly/daily/60min/30min/15min |
| DSA-402 | Trend Analyzer | Bull trend detection, MA alignment check, pullback scoring |
| DSA-403 | Strategy Router | Routes to 11 strategies: MA crossover, Chan Theory, Wave Theory, Box Theory, etc. |
| DSA-404 | Volume Analyzer | Volume ratio, buying/selling pressure, abnormal volume detection |
| DSA-405 | Risk Scorer | Composite risk score from position, volatility, drawdown |
| DSA-406 | Notification Agent | Push alerts to WeChat, Telegram, Discord, Feishu, email |

## DSA-400 — Department Liaison

- Bridges DSA Department → GM-000
- Aggregates all DSA agent outputs into single report
- Routes GM task assignments to appropriate DSA agents
- No direct cross-department communication — only through GM-000

## 11 Built-in Strategies (YAML-based skills)
1. bull_trend — 多头排列趋势交易
2. ma_cross — 均线金叉
3. chan_theory — 缠论
4. wave_theory — 波浪理论
5. box_theory — 箱体震荡
6. sentiment_cycle — 情绪周期
7. breakout — 突破策略
8. pullback — 回踩买入
9. volume_break — 放量突破
10. rsi_divergence — RSI背离
11. macd_divergence — MACD背离
