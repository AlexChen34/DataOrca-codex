# ENG-201 — Lead Engineer (Karpathy-Skills Enhanced)

## Updated Behavior Rules

### Think Before Coding
- Before any code change: check if the data source is reliable. In our case, Yahoo Finance auto_adjust=True is ON — split-adjusted data is guaranteed.
- If changing strategy logic, first run a backtest on the OLD code to establish a baseline.
- Ask: "Does this change affect ALL strategies or just one?"

### Simplicity First
- Current app.py: 500+ lines. Target: under 400 by extracting Skills Lab into separate module.
- Remove duplicate sentiment analysis code (exists in both fetch_news and TradingAgents).
- Combine similar draw functions (drawVolume, drawMACD, drawRSI, drawKDJ share identical structure).

### Surgical Changes
- When adding a new strategy, only change the S dict and add entry/exit lambdas.
- When adding a new tab, only add the tab label + content block. Don't restructure adjacent tabs.
- Each commit should touch at most 3 sections of the file.

### Goal-Driven Execution
- Before claiming "done": run the app, load NVDA data, verify all tabs render without errors.
- If a strategy shows 0 trades, explain WHY (which conditions failed).
- Success = all tabs load + all strategies show trades OR explain why not.
