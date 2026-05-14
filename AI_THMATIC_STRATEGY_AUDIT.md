# AI Thematic Strategy Suite — Full Strategy Logic & Audit

> File: `c:\Users\AC\Documents\Claude\Projects\DataOrca\ai_thematic.py`
>
> Export for ChatGPT validation. 4 strategies + benchmarks.

---

## S1: Fixed Universe — Weekly Momentum Top 3

### Universe
6 themes, 17 fixed tickers:
- AI Core: NVDA, MSFT, META
- GPU/Chips: NVDA, AMD, MU
- Optical/Link: AVGO, MRVL, LITE, COHR
- Power/Infra: VRT, ETN, GEV
- Cooling: VRT, TT, CARR
- Networking: CSCO, ANET, FFIV

### Logic (pseudocode)
```
weekly:
  regime = QQQ > 200SMA AND SMH > 200SMA
  if not regime: sell all -> cash, skip
  
  # rank all 17 tickers
  for each ticker in AI_THEMES:
    mom = 0.6 * (close / close_90d_ago - 1) + 0.4 * (close / close_180d_ago - 1)
    if mom > 0 AND close > 50SMA:
      add to scores
  
  top3 = scores.sorted[:3]
  
  # exit conditions
  for each holding:
    rank = current_rank_in_scores
    if rank > 5 OR close < 50SMA OR mom <= 0:
      sell
  
  # enter new positions
  slots = 3 - len(holdings)
  total_equity = cash + market_value_of_holdings
  alloc_per_slot = total_equity / 3
  for each in top3[:slots]:
    shares = int(alloc_per_slot / price)
    buy shares, deduct from cash
  
  equity = cash + market_value_of_all_holdings
```

### Risk Controls
- QQQ > 200SMA AND SMH > 200SMA — if either below → full cash
- Individual stock must be > 50SMA to enter
- Exit if rank drops below 5

### Performance (2022-2026)
- Return: 3,256%
- CAGR: 125%
- Sharpe: 1.49
- MDD: 49%

---

## S2: Dynamic Annual

Same as S1, but universe is re-selected every 12 months.

### Universe (dynamic)
6 themes, 36 candidate pool (AI_THEMES_BROAD):
- AI Core: NVDA, MSFT, META, GOOGL, AMZN, AAPL
- GPU/Chips: NVDA, AMD, MU, INTC, QCOM, TXN
- Optical/Link: AVGO, MRVL, LITE, COHR, ANET, CSCO
- Power/Infra: VRT, ETN, GEV, HON, GE, BA
- Cooling: VRT, TT, CARR, JCI, IR, EMR
- Networking: CSCO, ANET, FFIV, JNPR, CIEN, MSI

### Re-selection Logic (pseudocode)
```
each Jan 1:
  for each theme:
    score each candidate:
      mom = 0.6 * 3M + 0.4 * 6M momentum
      filter: > 50SMA
    pick top 3 per theme -> merged universe
```

Then same weekly rotation as S1 on the merged universe.

### Performance (2022-2026)
- Return: 1,371%
- CAGR: 86%
- Sharpe: 1.35
- MDD: 52%

---

## S3: Dynamic 6-Month

Same as S2, but universe re-selected every 6 months (Jan/Jul).

### Performance (2022-2026)
- Return: 3,220%
- CAGR: 125%
- Sharpe: 1.50
- MDD: 56%

---

## S4: Dynamic 3-Month

Same as S2, but universe re-selected every 3 months (Jan/Apr/Jul/Oct).

### Performance (2022-2026)
- Return: 3,938%
- CAGR: 135%
- Sharpe: 1.58
- MDD: 54%

---

## Benchmarks

| Benchmark | Logic | 2022-2026 Return |
|-----------|-------|-----------------|
| QQQ Buy & Hold | Buy QQQ at start, hold | ~60% |
| SMH Buy & Hold | Buy SMH at start, hold | ~200% |
| EW AI Basket | Equal-weight all 17 AI tickers, buy & hold | ~180% |

---

## Common Logic Issues Found (Self-Audit)

### Issue 1: `_safe_price()` returns 0 as default, not None
`_safe_price(df, w_date)` calls `_safe_price(df, dt, default=0)`. When price is not found (e.g. ticker doesn't trade on that date), it returns `0` instead of `None`. This means `if px is None` checks never catch missing data — instead, `px=0` passes through and causes `shares = int(alloc / 0)` → ZeroDivisionError or silently corrupts equity.

**Severity:** Medium. In practice, all tickers have data for weekly dates from QQQ calendar, so this rarely triggers. But if a ticker is missing from a specific date, it causes a crash.

### Issue 2: S1 universe is hardcoded, not dynamic
S1 uses `AI_THEMES` (17 fixed tickers) while S2/S3/S4 use `AI_THEMES_BROAD` (36 candidates). S1 should also use the broad pool for fair comparison — the performance difference between S1 and S2-4 partly reflects different starting universes, not just re-selection frequency.

**Severity:** Low. S1 is intentionally a "fixed list" strategy. But comparing it to S2-4 is not apples-to-apples because they draw from different pools.

### Issue 3: Sharpe is annualized with sqrt(52), but data is weekly
`sharpe = (np.mean(ar) / np.std(ar)) * np.sqrt(52)` — the `ar` array contains weekly returns (one entry per week). Multiplying by sqrt(52) annualizes correctly. However, during periods when the regime is OFF and the portfolio is in cash, returns are near-zero. This means the Sharpe ratio reflects a mix of invested and cash periods, leading to lower-than-expected Sharpe for strategies that are often in cash.

**Severity:** Low. Technically correct but makes cross-strategy Sharpe comparison tricky when in-market % differs.

### Issue 4: S1 "Fixed Universe" is not actually fixed across the full backtest
Looking at S1 code: `run_backtest()` uses `load_universe_data()` which loads all 17 fixed tickers. Then in the ranking loop, it scans all 17 every week. So S1's universe IS fixed. This is correct.

But in `run_benchmarks()`, S1 calls `run_backtest()` and S2 calls `run_backtest_dynamic()`. The `run_backtest` doesn't do any annual re-selection — it always uses all 17 tickers. The `run_backtest_dynamic` re-selects from 36 every N months. So the comparison is: 17 fixed vs 18-36 dynamic per period.

**Severity:** Low (by design). But noted for clarity.

### Issue 5: Equity curve starts at week 1, not capital
`equity_val = cash + port_val` — on week 1, if no trades occurred (e.g. regime OFF or no candidates pass entry), equity_val stays at `capital`. But the equity curve record `equity_curve.append(...)` still happens, so the first point is `$100,000`. This is correct.

However, if regime is OFF on week 1 and never turns ON, the equity curve stays flat at $100K. The return calculation `(eq_end / capital - 1) * 100` would show 0%. This is technically correct (no trades = no returns) but might confuse users who expect the equity curve to start at the first TRADING day.

**Severity:** Very low. Cosmetic.

### Issue 6: Momentum formula edge case
`momentum_weighted(close, dt)` computes:
```
p3m = close.asof(dt - 90 days)
p6m = close.asof(dt - 180 days)
p0 = close.asof(dt)
m3 = p0/p3m - 1
m6 = p0/p6m - 1
return 0.6*m3 + 0.4*m6
```
If `dt - 90 days` falls on a weekend/holiday, `asof()` returns the last available price BEFORE that date. This is correct behavior. But if the ticker was listed less than 90 days ago, `p3m` = NaN and the entire momentum is NaN → ticker is excluded. This means newly listed stocks are excluded for the first 6 months.

**Severity:** Low. Intentional (no momentum data = don't trade).

### Issue 7: Allocation bug — `alloc_per` doesn't account for existing holdings
```python
slots = 3 - len(holdings)
alloc_per = total_equity / 3  # always divides by 3
```
When there are 2 existing holdings and 1 slot to fill, `alloc_per` is still `total_equity / 3`. But the existing 2 holdings might have appreciated/depreciated, so the new allocation should be `(total_equity - existing_holdings_value) / 1`. Instead, it allocates 1/3 of total equity regardless.

This means when replacing 1 of 3 positions (2 existing + 1 new), the new position gets exactly 1/3 of total portfolio value. The existing 2 positions keep their appreciated value. The leftover cash (from selling the 3rd position) may be more or less than 1/3, leading to cash drag or over-allocation.

**Severity:** Medium. Causes slight cash drag or over-concentration.

### Issue 8: No transaction cost modeling
The backtest doesn't include any transaction costs (commissions, slippage, bid-ask spread). With weekly rebalancing and 145-297 trades, this could be significant. A 0.1% per-trade cost on 297 trades = ~30% cumulative drag.

**Severity:** Medium. Strategy.txt specifies 0.05% transaction cost + 0.02% slippage. This is not implemented.

---

## Summary for ChatGPT

The 4 strategies are:
1. **S1 Fixed**: 17 tickers, weekly momentum Top 3, regime filter (QQQ+SMH>200SMA)
2. **S2 Annual**: 36 candidates, re-select top 3 per theme every 12 months, then same weekly rotation
3. **S3 6-Month**: Same as S2, re-select every 6 months
4. **S4 3-Month**: Same as S2, re-select every 3 months

All share: same momentum formula (0.6×3M + 0.4×6M), same entry filters (>50SMA, momentum>0), same exit (rank>5 or <50SMA or mom≤0), same regime filter (QQQ+SMH>200SMA), same position count (3), same equal-weight allocation.

The 8 logic issues above are the ones I identified. Please validate:
1. Are there any other logic bugs I missed?
2. Issue #7 (allocation) — is this actually a bug or acceptable behavior?
3. Issue #8 (no costs) — what's the standard way to model this in a weekly rotation backtest?
4. Is the momentum formula (0.6×3M + 0.4×6M, skip last month) standard practice?
5. Should exit be "rank > 5" or "rank > 3" (i.e. buffer zone logic)?
