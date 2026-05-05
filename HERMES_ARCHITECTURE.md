# Hermes-Agent Architecture — Applied to DataOrca

> Source: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) v0.9.0
> Applied: 2026-04-30

## 1. Synchronous-By-Design Execution

Hermes principle: "The bottleneck is LLM API latency, not I/O concurrency."

**Applied to DataOrca:**
- All backtests run synchronously in sequence (one strategy at a time)
- No async/await needed — the computation is CPU-bound indicator calculation
- Parallelism only via Streamlit's built-in caching for data fetching

## 2. Iteration Budgets

Hermes principle: "Sub-agents get independent budgets; they can't exhaust the parent's quota."

**Applied to DataOrca:**
- Each strategy backtest is an independent "sub-agent" with:
  - Fixed budget: ONE pass through the data
  - Cannot trigger infinite retries
  - Results stored independently in session_state

## 3. Tool Registry Pattern

Hermes principle: "Each tool self-registers with schema, handler, toolset, and availability-check."

**Applied to DataOrca:**
- All strategies register in the `S` dict with `{e: entry_lambda, x: exit_lambda, ...}`
- Adding a new strategy = add one entry to `S` dict (3 lines)
- Strategies auto-discover capabilities (no_tp, trail_sl, leverage) from their config

## 4. Bounded Memory

Hermes principle: "Memory bounded by character limits (~2200 chars). Forces prioritization."

**Applied to DataOrca:**
- `st.session_state` is the working memory — cleared on restart
- SQLite `dataorca.db` is the persistent memory — stores trades/backtests
- `@st.cache_data(ttl=1800)` bounds cache lifetime
- Each strategy summary in Compare tab is a bounded view

## 5. Autonomous Skill Creation

Hermes principle: "After complex tasks (5+ tool calls), auto-create structured .md skill documents."

**Applied to DataOrca:**
- `agents/tradingagents/ARCHITECTURE.md` — agent team structure
- `agents/ENG-201/karpathy-rules.md` — engineering discipline
- `CLAUDE.md` — project-level behavior rules
- `HERMES_ARCHITECTURE.md` — this document

## 6. Sub-Agent Delegation (MAX_DEPTH=2)

Hermes principle: "Parent→child OK, child→grandchild blocked."

**Applied to DataOrca organization:**
- GM-000 → Department Heads (Depth 1) ✅
- Department Head → Individual Agents (Depth 2) ✅
- Individual Agent → Sub-Agent (Depth 3) ❌ BLOCKED
- All cross-department communication: ONLY through GM

## 7. Structured Output Schema

Hermes principle: "All messages use OpenAI-standard format `{role, content}`."

**Applied to DataOrca:**
- All backtest results use consistent dict format: `{entry_date, entry_px, shares, exit_date, exit_px, pnl_pct, pnl, reason, win}`
- All strategy stats: `{ret, bh, sharpe, mdd, var95}`
- All trades stored in SQLite with consistent schema

## 8. Graceful Degradation

Hermes principle: "If API key/capability missing, tool auto-hides rather than erroring."

**Applied to DataOrca:**
- Yahoo Finance unavailable → app shows error message, doesn't crash
- RSS feed timeout → returns empty list, shows "temporarily unavailable"
- `compute_indicators` handles edge cases (division by zero, NaN) gracefully
