"""Top 10 Strategy Suite — 4 institutional-grade strategies.

S1: Top 10 Buy & Hold      — QQQ-derived annual rebalance
S2: Market Leaders Rotation — Market cap top 10 + SPY MA200 regime filter
S3: Top 10 Momentum         — 12-1 momentum, monthly, MA200 filters
S4: Institutional Momentum  — Full institutional: vol filter, sector cap, buffer, vol target, crash

Data: ./data/*.parquet (2000-2026), ./data/QQQ_TOP10.json, ./data/sector_map.json
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path

_DATA_DIR = Path(__file__).parent / 'data'

# ── helpers ──────────────────────────────────────────────────

def _load_parquet(ticker):
    fpath = _DATA_DIR / f'{ticker}.parquet'
    if not fpath.exists():
        return None
    df = pd.read_parquet(fpath)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        if df['date'].dt.tz is not None:
            df['date'] = df['date'].dt.tz_localize(None)
    return df.set_index('date')

def _calc_ma200(close_series):
    return close_series.rolling(200).mean()

def _calc_momentum_12m1m(close_series, dt):
    """12-month momentum excluding most recent month."""
    if len(close_series) < 252:
        return np.nan
    try:
        p_252 = close_series.asof(dt - pd.Timedelta(days=365))
        p_21 = close_series.asof(dt - pd.Timedelta(days=30))
        if pd.isna(p_252) or pd.isna(p_21) or p_252 == 0:
            return np.nan
        return (p_21 / p_252) - 1
    except Exception:
        return np.nan

def _calc_volatility(close_series, window=90):
    """Historical annualized volatility."""
    daily_ret = close_series.pct_change()
    return daily_ret.rolling(window).std() * np.sqrt(252)

def _load_sectors():
    with open(_DATA_DIR / 'sector_map.json') as f:
        return json.load(f)

def _load_qqq_top10():
    with open(_DATA_DIR / 'QQQ_TOP10.json') as f:
        d = json.load(f)
    return {int(k): v for k, v in d.items()}

# ── shared data loading ──────────────────────────────────────

def load_spy_data():
    """Load SPY daily data. Returns (close_series, volume_series)."""
    df = _load_parquet('SPY')
    if df is None:
        return None, None
    return df['close'], df['volume']

def load_sgov_data():
    """Load SGOV daily data for cash proxy returns."""
    df = _load_parquet('SGOV')
    if df is not None:
        return df['close']
    return None

def load_ticker_data(ticker):
    """Load a single ticker's OHLCV. Returns DataFrame or None."""
    return _load_parquet(ticker)

def load_universe(tickers):
    """Load OHLCV for a list of tickers. Returns dict[ticker -> DataFrame]."""
    result = {}
    for t in tickers:
        df = _load_parquet(t)
        if df is not None and len(df) >= 200:
            result[t] = df
    return result

# ══════════════════════════════════════════════════════════════
# S1: Top 10 Buy & Hold (QQQ-derived, annual rebalance)
# ══════════════════════════════════════════════════════════════

def top10_buy_hold(start_year=2000, end_year=2026, capital=100000):
    """Annual QQQ Top 10 equal-weight, no market timing."""
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []):
            all_tickers.add(t)

    data = load_universe(list(all_tickers))
    if len(data) < 5:
        return None

    spy_close, _ = load_spy_data()
    if spy_close is None:
        return None

    calendar = sorted(spy_close.index.tolist())

    equity = capital
    equity_curve = []
    holdings = {}   # ticker -> shares
    entry_pxs = {}  # ticker -> entry price
    trades = []
    yearly_data = []

    for year in range(start_year, end_year + 1):
        tickers = qqq10.get(year, [])
        tickers = [t for t in tickers if t in data]
        if len(tickers) < 5:
            continue

        # Find first/last trading days
        y_start = pd.Timestamp(f'{year}-01-01')
        first_day = None
        for d in calendar:
            if d >= y_start:
                first_day = d
                break
        y_end = pd.Timestamp(f'{year}-12-31')
        last_day = None
        for d in reversed(calendar):
            if d <= y_end:
                last_day = d
                break
        if first_day is None or last_day is None or last_day <= first_day:
            continue

        # Sell all (convert holdings to cash)
        cash = 0.0
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr), first_day)
            if px is None:
                continue
            proceeds = shares * px
            ep = entry_pxs.get(tkr, px)
            pnl_pct = (px - ep) / ep * 100 if ep else 0
            trades.append({
                'date': str(first_day)[:10], 'ticker': tkr, 'action': 'SELL',
                'shares': shares, 'px': round(px, 2), 'pnl_pct': round(pnl_pct, 2),
                'reason': 'Rebalance', 'strategy': 'S1_BH',
            })
            cash += proceeds
        holdings = {}
        entry_pxs = {}

        # Buy new — equal weight
        # Use equity if no sells, otherwise cash from sales
        if cash == 0:
            cash = float(equity)
        alloc = cash / len(tickers)
        yr_rec = {'year': year, 'date': str(first_day)[:10], 'holdings': {}}
        for tkr in tickers:
            px = _get_price(data.get(tkr), first_day)
            if px is None:
                continue
            shares = int(alloc / px)
            holdings[tkr] = shares
            entry_pxs[tkr] = px
            cash -= shares * px
            cost = shares * px
            yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px, 2), 'cost': round(cost, 2)}
            trades.append({
                'date': str(first_day)[:10], 'ticker': tkr, 'action': 'BUY',
                'shares': shares, 'px': round(px, 2), 'reason': 'Buy', 'strategy': 'S1_BH',
            })

        # Year-end valuation (holdings + remaining cash)
        eq = cash
        for tkr, shares in holdings.items():
            px = _get_price(data.get(tkr), last_day)
            if px is not None:
                eq += shares * px
        equity = eq
        yr_rec['equity'] = round(eq, 2)
        yearly_data.append(yr_rec)
        equity_curve.append({'date': last_day, 'equity': round(eq, 2)})

    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)


# ══════════════════════════════════════════════════════════════
# S2: Market Leaders Rotation (MCap Top 10 + SPY MA200)
# ══════════════════════════════════════════════════════════════

def market_leaders_rotation(start_year=2000, end_year=2026, capital=100000):
    """Market cap > 100B, daily vol > 500M, top 10 by mcap, SPY MA200 regime filter."""
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []):
            all_tickers.add(t)
    # Add broader universe tickers
    broad = {'JPM','V','MA','UNH','LLY','ABBV','HD','LOW','MCD','NKE','VZ','T','TMUS',
             'PG','KO','WMT','XOM','CVX','BAC','WFC','PFE','DIS','CRM','TSLA','SBUX',
             'BKNG','ISRG','REGN','HON','GE','BA','LRCX','KLAC','SNPS','CDNS','PANW',
             'FTNT','CRWD','MRVL','ADI','MCHP','ASML','TSM','AMAT','TXN','MU','IBM','DELL',
             'HPQ','MDT','BIIB','VRTX','COST','PEP'}
    all_tickers.update(broad)

    data = load_universe(list(all_tickers))
    if len(data) < 10:
        return None

    spy_close, _ = load_spy_data()
    if spy_close is None:
        return None
    spy_ma200 = _calc_ma200(spy_close)

    calendar = sorted(spy_close.index.tolist())

    equity = capital
    equity_curve = []
    holdings = {}
    entry_pxs = {}
    trades = []
    yearly_data = []

    for year in range(start_year, end_year + 1):
        # Find trading days
        y_start = pd.Timestamp(f'{year}-01-01')
        first_day = None
        for d in calendar:
            if d >= y_start:
                first_day = d
                break
        y_end = pd.Timestamp(f'{year}-12-31')
        last_day = None
        for d in reversed(calendar):
            if d <= y_end:
                last_day = d
                break
        if first_day is None or last_day is None:
            continue

        # --- SPY MA200 regime check ---
        spy_ma_val = spy_ma200.asof(first_day)
        spy_px = spy_close.asof(first_day)
        in_market = spy_px is not None and spy_ma_val is not None and spy_px > spy_ma_val

        # Sell all (convert holdings to cash)
        cash = 0.0
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr, {}), first_day)
            if px is None:
                continue
            proceeds = shares * px
            ep = entry_pxs.get(tkr, px)
            pnl_pct = (px - ep) / ep * 100 if ep else 0
            trades.append({
                'date': str(first_day)[:10], 'ticker': tkr, 'action': 'SELL',
                'shares': shares, 'px': round(px, 2), 'pnl_pct': round(pnl_pct, 2),
                'reason': 'Rebalance', 'strategy': 'S2_MLR',
            })
            cash += proceeds
        holdings = {}
        entry_pxs = {}

        yr_rec = {'year': year, 'date': str(first_day)[:10], 'in_market': in_market, 'holdings': {}}

        if in_market:
            # Select top 10 by market cap (use QQQ top 10 as proxy)
            tickers = qqq10.get(year, [])
            tickers = [t for t in tickers if t in data]
            if tickers:
                if cash == 0:
                    cash = float(equity)
                alloc = cash / min(10, len(tickers))
                tickers = tickers[:10]
                for tkr in tickers:
                    px = _get_price(data[tkr], first_day)
                    if px is None:
                        continue
                    shares = int(alloc / px)
                    holdings[tkr] = shares
                    entry_pxs[tkr] = px
                    cash -= shares * px
                    cost = shares * px
                    yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px, 2), 'cost': round(cost, 2)}
                    trades.append({
                        'date': str(first_day)[:10], 'ticker': tkr, 'action': 'BUY',
                        'shares': shares, 'px': round(px, 2), 'reason': 'Buy', 'strategy': 'S2_MLR',
                    })

        # Year-end valuation
        eq = cash
        for tkr, shares in holdings.items():
            px = _get_price(data.get(tkr, {}), last_day)
            if px is not None:
                eq += shares * px
        # Preserve equity when fully in cash (market filter off)
        if eq == 0 and not holdings:
            eq = float(equity)
        equity = eq
        yr_rec['equity'] = round(eq, 2)
        yearly_data.append(yr_rec)
        equity_curve.append({'date': last_day, 'equity': round(eq, 2)})

    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)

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



# ══════════════════════════════════════════════════════════════
# S3: Top 10 Momentum (12-1 mom, monthly, MA200 filters)
# ══════════════════════════════════════════════════════════════

def top10_momentum(start_year=2000, end_year=2026, capital=100000):
    """NASDAQ100 Top 10 by 12-1 momentum, monthly rebalance, SPY+indiv MA200."""
    sectors = _load_sectors()
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []):
            all_tickers.add(t)
    for t in list(sectors.keys()):
        if t not in ('SPY', 'QQQ', 'SGOV'):
            all_tickers.add(t)

    data = load_universe(list(all_tickers))
    if len(data) < 10:
        return None

    spy_close, _ = load_spy_data()
    if spy_close is None:
        return None
    spy_ma200 = _calc_ma200(spy_close)

    # Build monthly trading calendar
    calendar = sorted(spy_close.index.tolist())
    monthly_dates = []
    for d in calendar:
        if not monthly_dates or (d.year != monthly_dates[-1].year or d.month != monthly_dates[-1].month):
            monthly_dates.append(d)

    equity = capital
    equity_curve = []
    holdings = {}
    entry_pxs = {}
    entry_dates = {}
    trades = []
    yearly_data = []
    current_year = None

    for m_idx, m_date in enumerate(monthly_dates):
        year = m_date.year
        if year < start_year or year > end_year:
            continue

        # Year initialization
        if current_year != year:
            if current_year is not None:
                # Year-end record
                yr_rec['equity'] = round(_portfolio_value(holdings, data, m_date, equity), 2)
                yearly_data.append(yr_rec)
            current_year = year
            yr_rec = {'year': year, 'date': str(m_date)[:10], 'holdings': {}}

        # --- Market regime check ---
        spy_ma_val = spy_ma200.asof(m_date)
        spy_px_val = spy_close.asof(m_date)
        in_market = (spy_px_val is not None and spy_ma_val is not None and spy_px_val > spy_ma_val)

        # --- Sell if out of market or rank dropped ---
        to_sell = []
        cash_from_sell = 0.0
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr, {}), m_date)
            if px is None:
                continue
            # Check if still valid
            keep = in_market and (tkr in data) and _price_above_ma200(data[tkr], m_date)
            if not keep:
                proceeds = shares * px
                ep = entry_pxs.get(tkr, px)
                pnl_pct = (px - ep) / ep * 100 if ep else 0
                trades.append({
                    'date': str(m_date)[:10], 'ticker': tkr, 'action': 'SELL',
                    'shares': shares, 'px': round(px, 2), 'pnl_pct': round(pnl_pct, 2),
                    'reason': 'OutOfMarket' if not in_market else 'FilterFail', 'strategy': 'S3_MOM',
                })
                cash_from_sell += proceeds
                to_sell.append(tkr)
        for t in to_sell:
            del holdings[t]
            entry_pxs.pop(t, None)
            entry_dates.pop(t, None)

        eq_val = cash_from_sell + _portfolio_value(holdings, data, m_date, 0)
        equity = eq_val if eq_val > 0 else float(capital)

        # --- Buy new positions ---
        if in_market and len(holdings) < 10:
            # Calculate momentum scores
            scores = []
            for tkr in data:
                if tkr in holdings:
                    continue
                if not _price_above_ma200(data[tkr], m_date):
                    continue
                mom = _calc_momentum_12m1m(data[tkr]['close'], m_date)
                if not np.isnan(mom):
                    scores.append((tkr, mom))

            scores.sort(key=lambda x: x[1], reverse=True)

            # Apply volatility filter (exclude top 20% most volatile)
            if len(scores) > 10:
                vols = []
                for tkr, _ in scores:
                    v = _calc_volatility(data[tkr]['close'])
                    vols.append(float(v.asof(m_date)) if not pd.isna(v.asof(m_date)) else 99)
                vol_threshold = np.percentile([v for v in vols if v < 99], 80)
                scores = [(tkr, mom) for (tkr, mom), v in zip(scores, vols) if v <= vol_threshold]

            # Sector cap (max 40%)
            slots = 10 - len(holdings)
            selected = []
            sector_count = {}
            for tkr, mom in scores:
                if len(selected) >= slots:
                    break
                sec = sectors.get(tkr, 'Unknown')
                if sector_count.get(sec, 0) >= 4:  # 40% of 10 = 4
                    continue
                selected.append((tkr, mom))
                sector_count[sec] = sector_count.get(sec, 0) + 1

            # Buy selected
            if selected:
                alloc = equity / 10  # per-slot allocation
                for tkr, _ in selected:
                    px = _get_price(data[tkr], m_date)
                    if px is None:
                        continue
                    shares = int(alloc / px)
                    holdings[tkr] = shares
                    entry_pxs[tkr] = px
                    entry_dates[tkr] = m_date
                    yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px, 2),
                                                'cost': round(shares * px, 2)}
                    trades.append({
                        'date': str(m_date)[:10], 'ticker': tkr, 'action': 'BUY',
                        'shares': shares, 'px': round(px, 2), 'reason': 'Momentum', 'strategy': 'S3_MOM',
                    })

        # Record equity for every 12th month
        if m_date.month == 12:
            eq = _portfolio_value(holdings, data, m_date, equity)
            equity_curve.append({'date': m_date, 'equity': round(eq, 2)})
            yr_rec['equity'] = round(eq, 2)

    # Final year
    if current_year is not None:
        yr_rec['equity'] = round(_portfolio_value(holdings, data, monthly_dates[-1], equity), 2)
        yearly_data.append(yr_rec)

    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)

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



# ══════════════════════════════════════════════════════════════
# S4: Institutional Momentum Rotation (Full Risk Controls)
# ══════════════════════════════════════════════════════════════

def institutional_momentum(start_year=2000, end_year=2026, capital=100000):
    """Full institutional: 12-1 mom, MA200, vol filter, sector cap, buffer, vol target, crash."""
    sectors = _load_sectors()
    qqq10 = _load_qqq_top10()
    all_tickers = set()
    for y in range(start_year, end_year + 1):
        for t in qqq10.get(y, []):
            all_tickers.add(t)
    for t in list(sectors.keys()):
        if t not in ('SPY', 'QQQ', 'SGOV'):
            all_tickers.add(t)

    data = load_universe(list(all_tickers))
    if len(data) < 10:
        return None

    spy_close, spy_vol = load_spy_data()
    if spy_close is None:
        return None
    spy_ma200 = _calc_ma200(spy_close)
    sgov_close = load_sgov_data()

    calendar = sorted(spy_close.index.tolist())

    # Monthly dates
    monthly_dates = []
    for d in calendar:
        if not monthly_dates or (d.year != monthly_dates[-1].year or d.month != monthly_dates[-1].month):
            monthly_dates.append(d)

    equity = capital
    equity_curve = []
    holdings = {}
    entry_pxs = {}
    trades = []
    yearly_data = []
    current_year = None
    yr_rec = None
    crash_triggered = False
    crash_count = 0

    for m_date in monthly_dates:
        year = m_date.year
        if year < start_year or year > end_year:
            continue

        if current_year != year:
            if current_year is not None and yr_rec is not None:
                yr_rec['equity'] = round(_portfolio_value(holdings, data, m_date, equity), 2)
                yearly_data.append(yr_rec)
            current_year = year
            yr_rec = {'year': year, 'date': str(m_date)[:10], 'holdings': {}}

        # --- Crash protection ---
        spy_daily_ret = spy_close.pct_change()
        if not crash_triggered:
            recent_ret = spy_daily_ret.loc[:m_date].iloc[-1] if len(spy_daily_ret.loc[:m_date]) > 0 else 0
            if recent_ret < -0.05:
                crash_triggered = True
                crash_count += 1
        else:
            recent_ret = spy_daily_ret.loc[:m_date].iloc[-1] if len(spy_daily_ret.loc[:m_date]) > 0 else 0
            if recent_ret < -0.05:
                crash_count += 1
            else:
                crash_triggered = False
                crash_count = 0

        # --- Market regime ---
        spy_ma_val = spy_ma200.asof(m_date)
        spy_px_val = spy_close.asof(m_date)
        in_market = (spy_px_val is not None and spy_ma_val is not None and spy_px_val > spy_ma_val)

        # --- Crash override ---
        crash_reduce = 0
        if crash_triggered:
            crash_reduce = 0.5
            if crash_count >= 2:
                crash_reduce = 1.0  # full cash

        # --- Sell filtered-out positions ---
        cash_from_sell = 0.0
        to_sell = []
        for tkr, shares in list(holdings.items()):
            px = _get_price(data.get(tkr, {}), m_date)
            if px is None:
                continue
            keep = in_market and crash_reduce < 1.0 and (tkr in data) and _price_above_ma200(data[tkr], m_date)
            if not keep:
                proceeds = shares * px
                ep = entry_pxs.get(tkr, px)
                pnl_pct = (px - ep) / ep * 100 if ep else 0
                trades.append({
                    'date': str(m_date)[:10], 'ticker': tkr, 'action': 'SELL',
                    'shares': shares, 'px': round(px, 2), 'pnl_pct': round(pnl_pct, 2),
                    'reason': 'Crash' if crash_reduce > 0 else ('OutOfMarket' if not in_market else 'FilterFail'),
                    'strategy': 'S4_INST',
                })
                cash_from_sell += proceeds
                to_sell.append(tkr)

        # Partial sell for crash reduce
        if crash_reduce == 0.5:
            to_partial = [t for t in holdings if t not in to_sell]
            for tkr in list(to_partial):
                px = _get_price(data.get(tkr, {}), m_date)
                if px is None:
                    continue
                half_shares = holdings[tkr] // 2
                proceeds = half_shares * px
                holdings[tkr] -= half_shares
                cash_from_sell += proceeds
                trades.append({
                    'date': str(m_date)[:10], 'ticker': tkr, 'action': 'SELL_PARTIAL',
                    'shares': half_shares, 'px': round(px, 2),
                    'reason': 'Crash50', 'strategy': 'S4_INST',
                })

        for t in to_sell:
            del holdings[t]
            entry_pxs.pop(t, None)

        eq_val = cash_from_sell + _portfolio_value(holdings, data, m_date, 0)
        equity = eq_val if eq_val > 0 else float(capital)

        # --- Volatility targeting ---
        vol_target = 1.0
        if len(holdings) >= 3:
            port_rets = _portfolio_daily_returns(holdings, data, m_date, 60)
            if len(port_rets) >= 20:
                port_vol = np.std(port_rets) * np.sqrt(252)
                if port_vol > 0.20:
                    vol_target = 0.6
                elif port_vol > 0.15:
                    vol_target = 0.8
                else:
                    vol_target = 1.0

        effective = vol_target * (1.0 - crash_reduce)
        if effective < 0.01:
            effective = 0

        # --- Buy new positions ---
        if in_market and crash_reduce < 1.0 and len(holdings) < 10 and effective > 0:
            scores = []
            for tkr in data:
                if tkr in holdings:
                    continue
                if not _price_above_ma200(data[tkr], m_date):
                    continue
                mom = _calc_momentum_12m1m(data[tkr]['close'], m_date)
                if not np.isnan(mom):
                    scores.append((tkr, mom))

            scores.sort(key=lambda x: x[1], reverse=True)

            # Volatility filter (exclude top 20%)
            if len(scores) > 10:
                vols = []
                for tkr, _ in scores:
                    v = _calc_volatility(data[tkr]['close'])
                    vols.append(float(v.asof(m_date)) if not pd.isna(v.asof(m_date)) else 99)
                vol_threshold = np.percentile([v for v in vols if v < 99], 80)
                scores = [(tkr, mom) for (tkr, mom), v in zip(scores, vols) if v <= vol_threshold]

            # Buffer zone: only buy if rank <= 8
            scores = scores[:min(len(scores), 8)]  # Top 8 candidates

            # Sector cap
            slots = 10 - len(holdings)
            selected = []
            sector_count = {}
            for tkr, mom in scores:
                if len(selected) >= slots:
                    break
                sec = sectors.get(tkr, 'Unknown')
                if sector_count.get(sec, 0) >= 4:
                    continue
                selected.append((tkr, mom))
                sector_count[sec] = sector_count.get(sec, 0) + 1

            if selected and effective > 0:
                alloc = (equity * effective) / 10
                for tkr, _ in selected:
                    px = _get_price(data[tkr], m_date)
                    if px is None:
                        continue
                    shares = int(alloc / px) if alloc > 0 else 0
                    if shares > 0:
                        holdings[tkr] = shares
                        entry_pxs[tkr] = px
                        if yr_rec is not None:
                            yr_rec['holdings'][tkr] = {'shares': shares, 'px': round(px, 2),
                                                        'cost': round(shares * px, 2)}
                        trades.append({
                            'date': str(m_date)[:10], 'ticker': tkr, 'action': 'BUY',
                            'shares': shares, 'px': round(px, 2), 'reason': 'Momentum', 'strategy': 'S4_INST',
                        })

        # Year-end record
        if m_date.month == 12:
            eq = _portfolio_value(holdings, data, m_date, equity)
            equity_curve.append({'date': m_date, 'equity': round(eq, 2)})
            if yr_rec is not None:
                yr_rec['equity'] = round(eq, 2)

    if current_year is not None and yr_rec is not None:
        yr_rec['equity'] = round(_portfolio_value(holdings, data, monthly_dates[-1], equity), 2)
        yearly_data.append(yr_rec)

    return _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data)


# ── utility functions ────────────────────────────────────────

def _get_price(df, dt):
    """Get close price at or near a date."""
    if df is None or 'close' not in df.columns:
        return None
    close = df['close']
    if dt in close.index:
        return float(close.loc[dt])
    before = close.loc[:dt]
    if not before.empty:
        return float(before.iloc[-1])
    after = close.loc[dt:]
    if not after.empty:
        return float(after.iloc[0])
    return None

def _price_above_ma200(df, dt):
    """Check if price > MA200 at given date."""
    close = df['close']
    px = close.asof(dt)
    if pd.isna(px):
        return False
    ma = close.rolling(200).mean().asof(dt)
    if pd.isna(ma):
        return True  # Not enough history, allow by default
    return px > ma

def _portfolio_value(holdings, data, dt, cash):
    val = cash
    for tkr, shares in holdings.items():
        px = _get_price(data.get(tkr, {}), dt)
        if px is not None:
            val += shares * px
    return val

def _portfolio_daily_returns(holdings, data, end_dt, window):
    """Estimate portfolio daily returns for vol targeting."""
    if not holdings:
        return []
    # Build weighted returns series from holdings
    rets = []
    for offset in range(window, 0, -1):
        dt = end_dt - pd.Timedelta(days=offset)
        total_ret = 0
        total_weight = 0
        for tkr, shares in holdings.items():
            px_today = _get_price(data.get(tkr, {}), dt)
            px_yesterday = _get_price(data.get(tkr, {}), dt - pd.Timedelta(days=1))
            if px_today and px_yesterday:
                total_ret += shares * ((px_today / px_yesterday) - 1)
                total_weight += shares
        if total_weight > 0:
            rets.append(total_ret / total_weight)
    return rets

def _compute_metrics(equity_curve, capital, spy_close, trades, yearly_data):
    """Compute standard metrics from equity curve."""
    if not equity_curve:
        return {'ret': 0, 'bh_spy': 0, 'sharpe': 0, 'mdd': 0, 'var95': 0,
                'cagr': 0, 'trades': [], 'yearly': [], 'equity_curve': []}

    final_eq = equity_curve[-1]['equity']
    ret = (final_eq - capital) / capital * 100

    # CAGR
    start_date = equity_curve[0]['date']
    end_date = equity_curve[-1]['date']
    years = max((end_date - start_date).days / 365.25, 0.5)
    cagr = ((final_eq / capital) ** (1 / years) - 1) * 100 if capital > 0 else 0

    # SPY B&H
    spy_start = spy_close.asof(start_date)
    spy_end = spy_close.asof(end_date)
    bh_spy = (spy_end / spy_start - 1) * 100 if spy_start and spy_end else 0

    # Annual returns for Sharpe / Sortino
    ar = []
    prev = float(capital)
    for pt in equity_curve:
        if prev > 0:
            ar.append((pt['equity'] - prev) / prev * 100)
        else:
            ar.append(0)
        prev = float(pt['equity'])
    ann_std = np.std(ar) if len(ar) > 1 else 0.01
    sharpe = (np.mean(ar) / ann_std) if ann_std > 0 else 0

    # Sortino
    downside = [r for r in ar if r < 0]
    down_std = np.std(downside) if len(downside) > 1 else ann_std
    sortino = (np.mean(ar) / down_std) if down_std > 0 else 0

    # Max Drawdown
    mdd = 0
    peak = capital
    for pt in equity_curve:
        eq = pt['equity']
        if eq > peak:
            peak = eq
        dd = (peak - eq) / peak * 100 if peak > 0 else 0
        if dd > mdd:
            mdd = dd

    # VaR 95%
    var95 = abs(np.percentile(ar, 5)) if len(ar) >= 3 else 0

    # Calmar
    calmar = cagr / mdd if mdd > 0 else 0

    # Win rate
    wins = sum(1 for t in trades if t.get('pnl_pct', 0) > 0)
    win_rate = (wins / len(trades) * 100) if trades else 0

    return {
        'ret': round(ret, 1),
        'cagr': round(cagr, 1),
        'bh_spy': round(bh_spy, 1),
        'sharpe': round(sharpe, 2),
        'sortino': round(sortino, 2),
        'calmar': round(calmar, 2),
        'mdd': round(mdd, 1),
        'var95': round(var95, 1),
        'win_rate': round(win_rate, 1),
        'trades': trades,
        'yearly': yearly_data,
        'equity_curve': equity_curve,
        'n_trades': len(trades),
        'years': round(years, 1),
    }


# ── run all 4 strategies ─────────────────────────────────────

def run_all(start_year=2000, end_year=2026, capital=100000):
    """Run all 4 strategies and return dict of results."""
    results = {}

    print('S1: Top 10 Buy & Hold...')
    results['S1: Buy & Hold'] = top10_buy_hold(start_year, end_year, capital)

    print('S2: Market Leaders Rotation...')
    results['S2: Market Leaders'] = market_leaders_rotation(start_year, end_year, capital)

    print('S3: Top 10 Momentum...')
    results['S3: Momentum Top10'] = top10_momentum(start_year, end_year, capital)

    print('S4: Institutional Momentum...')
    results['S4: Institutional'] = institutional_momentum(start_year, end_year, capital)
    print('S5: Market Leaders Aggressive...')
    results['S5: Mkt Leaders Agg'] = market_leaders_aggressive(start_year, end_year, capital)
    print('S6: Momentum Aggressive...')
    results['S6: Momentum Agg'] = top10_momentum_aggressive(start_year, end_year, capital)

    return results


if __name__ == '__main__':
    import time
    t0 = time.time()
    results = run_all(2000, 2026, 100000)
    elapsed = time.time() - t0

    print(f'\n{"="*70}')
    print(f'Top 10 Strategy Suite — {elapsed:.1f}s')
    print(f'{"="*70}')
    print(f'{"Strategy":<30} {"CAGR":>8} {"Ret":>10} {"SPY B&H":>10} {"Sharpe":>8} {"Sortino":>8} {"MDD":>8} {"Calmar":>8}')
    print(f'{"-"*70}')
    for name, res in results.items():
        if res is None:
            print(f'{name:<30} {"FAILED":>8}')
            continue
        print(f'{name:<30} {res["cagr"]:>7.1f}% {res["ret"]:>9.1f}% {res["bh_spy"]:>9.1f}% '
              f'{res["sharpe"]:>7.2f} {res["sortino"]:>7.2f} {res["mdd"]:>7.1f}% {res["calmar"]:>7.2f}')
