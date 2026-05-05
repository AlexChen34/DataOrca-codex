# TradingAgents — Multi-Agent LLM Financial Trading Framework

> Source: https://github.com/TauricResearch/TradingAgents
> Integrated: 2026-04-30

## Agent Teams

### Analyst Team
- **Technical Analyst (TA-01)**: MACD, RSI, KDJ, MA analysis
- **Sentiment Analyst (SA-01)**: Price momentum + volume sentiment scoring
- **News Analyst (NA-01)**: Financial news RSS + sentiment analysis
- **Fundamental Analyst (FA-01)**: Volatility assessment + risk scoring

### Researcher Team
- **Bull Researcher (BR-01)**: Aggregates bullish evidence
- **Bear Researcher (BR-02)**: Aggregates bearish evidence
- Debate format: structured arguments with confidence scores

### Trader Agent (TR-01)
- Synthesizes all analyst + researcher output
- Outputs: BUY/HOLD/SELL with confidence level

### Risk Manager (RM-01)
- Validates position sizing against capital
- Checks TP/SL realism
- Volatility-based position limits
- Approves or flags trades
