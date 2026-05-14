"""Add S5 and S6 aggressive strategies to top10_strategies.py"""
with open('top10_strategies.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add S5 after S2's return, before S3 header
s5_code = '''

# ══════════════════════════════════════════════════════════════
# S5: Market Leaders Aggressive (NO SPY MA200 filter)
# ══════════════════════════════════════════════════════════════

def market_leaders_aggressive(start_year=2000, end_year=2026, capital=100000):
    """S2 without SPY MA200 regime filter."""
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []): all_tickers.add(t)
    broad = {'JPM','V','MA','UNH','LLY','ABBV','HD','LOW','MCD','NKE','VZ','T','TMUS',
             'PG','KO','WMT','XOM','CVX','BAC','WFC','PFE','DIS','CRM','TSLA','SBUX',
             'BKNG','ISRG','REGN','HON','GE','BA','LRCX','KLAC','SNPS','CDNS','PANW',
             'FTNT','CRWD','MRVL','ADI','MCHP','ASML','TSM','AMAT','TXN','MU','IBM','DELL',
             'HPQ','MDT','BIIB','VRTX','COST','PEP'}
    all_tickers.update(broad)
    data = load_universe(list(all_tickers))
    if len(data) < 10: return None
    spy_close, _ = load_spy_data()
    if spy_close is None: return None
    calendar = sorted(spy_close.index.tolist())
    equity = capital; equity_curve = []
    holdings = {}; entry_pxs = {}; trades = []; yearly_data = []
    for year in range(start_year, end_year + 1):
        y_start = pd.Timestamp(f'{year}-01-01')
        first_day = next((d for d in calendar if d >= y_start), None)
        y_end = pd.Timestamp(f'{year}-12-31')
        last_day = next((d for d in reversed(calendar) if d <= y_end), None)
        if first_day is None or last_day is None: continue
        cash = 0.0
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr, {}), first_day)
            if px is None: continue
            proceeds = shares * px
            ep = entry_pxs.get(tkr, px)
            pnl_pct = (px - ep) / ep * 100 if ep else 0
            trades.append({'date': str(first_day)[:10], 'ticker': tkr, 'action': 'SELL',
                          'shares': shares, 'px': round(px,2), 'pnl_pct': round(pnl_pct,2),
                          'reason': 'Rebalance', 'strategy': 'S5_AGG'})
            cash += proceeds
        holdings = {}; entry_pxs = {}
        yr_rec = {'year': year, 'date': str(first_day)[:10], 'holdings': {}}
        tickers = qqq10.get(year, [])
        tickers = [t for t in tickers if t in data]
        if tickers:
            if cash == 0: cash = float(equity)
            alloc = cash / min(10, len(tickers))
            for tkr in tickers[:10]:
                px = _get_price(data[tkr], first_day)
                if px is None: continue
                shares = int(alloc / px)
                holdings[tkr] = shares; entry_pxs[tkr] = px
                cash -= shares * px
                yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px,2), 'cost': round(shares*px,2)}
                trades.append({'date': str(first_day)[:10], 'ticker': tkr, 'action': 'BUY',
                              'shares': shares, 'px': round(px,2), 'reason': 'Buy', 'strategy': 'S5_AGG'})
        eq = cash
        for tkr, shares in holdings.items():
            px = _get_price(data.get(tkr, {}), last_day)
            if px is not None: eq += shares * px
        if eq == 0 and not holdings: eq = float(equity)
        equity = eq
        yr_rec['equity'] = round(eq, 2)
        yearly_data.append(yr_rec)
        equity_curve.append({'date': last_day, 'equity': round(eq, 2)})
    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)
'''

# Insert S5 before S3 header
old = '    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)\n\n\n# ══════════════════════════════════════════════════════════════\n# S3: Top 10 Momentum'
new = '    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)' + s5_code + '\n\n\n# ══════════════════════════════════════════════════════════════\n# S3: Top 10 Momentum'
content = content.replace(old, new)

# Add S6 before S4 header
s6_code = '''

# ══════════════════════════════════════════════════════════════
# S6: Momentum Aggressive (NO MA200 filters)
# ══════════════════════════════════════════════════════════════

def top10_momentum_aggressive(start_year=2000, end_year=2026, capital=100000):
    """S3 without any MA200 filters."""
    sectors = _load_sectors()
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []): all_tickers.add(t)
    for t in list(sectors.keys()):
        if t not in ('SPY', 'QQQ', 'SGOV'): all_tickers.add(t)
    data = load_universe(list(all_tickers))
    if len(data) < 10: return None
    spy_close, _ = load_spy_data()
    if spy_close is None: return None
    calendar = sorted(spy_close.index.tolist())
    monthly_dates = []
    for d in calendar:
        if not monthly_dates or (d.year != monthly_dates[-1].year or d.month != monthly_dates[-1].month):
            monthly_dates.append(d)
    equity = capital; equity_curve = []
    holdings = {}; entry_pxs = {}; trades = []; yearly_data = []
    current_year = None; yr_rec = None
    for m_date in monthly_dates:
        year = m_date.year
        if year < start_year or year > end_year: continue
        if current_year != year:
            if current_year is not None and yr_rec is not None:
                yr_rec['equity'] = round(_portfolio_value(holdings, data, m_date, equity), 2)
                yearly_data.append(yr_rec)
            current_year = year
            yr_rec = {'year': year, 'date': str(m_date)[:10], 'holdings': {}}
        cash_from_sell = 0.0
        to_sell = []
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr, {}), m_date)
            if px is None: continue
            proceeds = shares * px
            ep = entry_pxs.get(tkr, px)
            pnl_pct = (px - ep) / ep * 100 if ep else 0
            trades.append({'date': str(m_date)[:10], 'ticker': tkr, 'action': 'SELL',
                          'shares': shares, 'px': round(px,2), 'pnl_pct': round(pnl_pct,2),
                          'reason': 'Rebalance', 'strategy': 'S6_AGM'})
            cash_from_sell += proceeds
            to_sell.append(tkr)
        for t in to_sell: del holdings[t]; entry_pxs.pop(t, None)
        eq_val = cash_from_sell + _portfolio_value(holdings, data, m_date, 0)
        equity = eq_val if eq_val > 0 else float(capital)
        if len(holdings) < 10:
            scores = []
            for tkr in data:
                if tkr in holdings: continue
                mom = _calc_momentum_12m1m(data[tkr]['close'], m_date)
                if not np.isnan(mom): scores.append((tkr, mom))
            scores.sort(key=lambda x: x[1], reverse=True)
            slots = 10 - len(holdings)
            selected = []
            for tkr, mom in scores:
                if len(selected) >= slots: break
                selected.append((tkr, mom))
            if selected:
                alloc = equity / 10
                for tkr, _ in selected:
                    px = _get_price(data[tkr], m_date)
                    if px is None: continue
                    shares = int(alloc / px)
                    holdings[tkr] = shares; entry_pxs[tkr] = px
                    if yr_rec is not None:
                        yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px,2), 'cost': round(shares*px,2)}
                    trades.append({'date': str(m_date)[:10], 'ticker': tkr, 'action': 'BUY',
                                  'shares': shares, 'px': round(px,2), 'reason': 'Momentum', 'strategy': 'S6_AGM'})
        if m_date.month == 12:
            eq = _portfolio_value(holdings, data, m_date, equity)
            equity_curve.append({'date': m_date, 'equity': round(eq, 2)})
    if current_year is not None and yr_rec is not None:
        yr_rec['equity'] = round(_portfolio_value(holdings, data, monthly_dates[-1], equity), 2)
        yearly_data.append(yr_rec)
    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)
'''

old_s4 = '    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)\n\n\n# ══════════════════════════════════════════════════════════════\n# S4: Institutional Momentum'
new_s4 = '    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)' + s6_code + '\n\n\n# ══════════════════════════════════════════════════════════════\n# S4: Institutional Momentum'
content = content.replace(old_s4, new_s4)

# Update run_all
old_run = '''    results['S4: Institutional'] = institutional_momentum(start_year, end_year, capital)

    return results'''
new_run = '''    results['S4: Institutional'] = institutional_momentum(start_year, end_year, capital)
    print('S5: Market Leaders Aggressive...')
    results['S5: Mkt Leaders Agg'] = market_leaders_aggressive(start_year, end_year, capital)
    print('S6: Momentum Aggressive...')
    results['S6: Momentum Agg'] = top10_momentum_aggressive(start_year, end_year, capital)

    return results'''
content = content.replace(old_run, new_run)

with open('top10_strategies.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')
