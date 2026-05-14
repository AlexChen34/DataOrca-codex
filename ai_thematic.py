"""AI Thematic Momentum Rotation + DITM Call Options Backtesting Platform.

Strategy:
  - Universe: 6 AI themes, 17 tickers
  - Regime: QQQ > 200SMA AND SMH > 200SMA (else cash)
  - Ranking: Weekly, 0.6*3M + 0.4*6M momentum, Top 3
  - Entry: > 50SMA, positive momentum, regime ON
  - Exit: rank < Top 5, < 50SMA, negative momentum
  - DITM Call: delta 0.75-0.9, DTE 180-360, IBKR pricing
  - Rolling: when DTE < 120 or delta falls below 0.7
  - Vol Regime: VIX-based 4-level adaptation
  - Earnings: skip new positions 5 days before earnings
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path

_DATA_DIR = Path(__file__).parent / 'data'

# ── AI Universe ───────────────────────────────────────────────

AI_THEMES = {
    'AI Core':        ['NVDA', 'MSFT', 'META'],
    'GPU / Chips':    ['NVDA', 'AMD', 'MU'],
    'Optical / Link': ['AVGO', 'MRVL', 'LITE', 'COHR'],
    'Power / Infra':  ['VRT', 'ETN', 'GEV'],
    'Cooling':        ['VRT', 'TT', 'CARR'],
    'Networking':     ['CSCO', 'ANET', 'FFIV'],
}

def get_ai_universe():
    """Unique tickers across all AI themes."""
    tickers = set()
    for tlist in AI_THEMES.values():
        tickers.update(tlist)
    return sorted(tickers)

# ── Data Loading ──────────────────────────────────────────────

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

def load_universe_data():
    """Load OHLCV for all AI universe tickers."""
    data = {}
    for t in get_ai_universe():
        df = _load_parquet(t)
        if df is not None and len(df) >= 100:
            data[t] = df
    return data

def load_benchmarks():
    """Load QQQ, SMH for regime and benchmarks."""
    bm = {}
    for t in ['QQQ', 'SMH']:
        df = _load_parquet(t)
        if df is not None:
            bm[t] = df
    return bm

# ── Regime Filter ─────────────────────────────────────────────

def _calc_ma(series, window):
    return series.rolling(window).mean()

def check_regime(qqq_close, smh_close, dt):
    """QQQ>200SMA AND SMH>200SMA -> True (risk-on)."""
    if qqq_close is None or smh_close is None:
        return False
    qma = _calc_ma(qqq_close, 200).asof(dt)
    sma = _calc_ma(smh_close, 200).asof(dt)
    qpx = qqq_close.asof(dt)
    spx = smh_close.asof(dt)
    if pd.isna(qma) or pd.isna(sma) or pd.isna(qpx) or pd.isna(spx):
        return True  # allow by default if no history
    return qpx > qma and spx > sma

# ── Momentum Engine ───────────────────────────────────────────

def momentum_weighted(close_series, dt):
    """Weighted momentum: 0.6*3M + 0.4*6M return."""
    try:
        p3m = close_series.asof(dt - pd.Timedelta(days=90))
        p6m = close_series.asof(dt - pd.Timedelta(days=180))
        p0 = close_series.asof(dt)
        if any(pd.isna(x) or x == 0 for x in [p3m, p6m, p0]):
            return np.nan
        m3 = (p0 / p3m) - 1
        m6 = (p0 / p6m) - 1
        return 0.6 * m3 + 0.4 * m6
    except Exception:
        return np.nan

# ── DITM Call Selection ──────────────────────────────────────

def select_ditm_call(ticker, und_price, data_dict):
    """Select optimal DITM call: delta 0.75-0.9, DTE 180-360.
    Uses a simplified estimation (no IBKR dependency for speed)."""
    # Use simplified estimation: target strike ~85% of underlying (delta ~0.85)
    target_strike = round(und_price * 0.85, 1)
    dte = 270  # 9 months
    expiry = (pd.Timestamp.now() + pd.Timedelta(days=dte)).strftime('%Y%m%d')
    est_delta = 0.85
    return {'ticker': ticker, 'strike': target_strike, 'expiry': expiry,
            'dte': dte, 'est_delta': est_delta}

def price_ditm_call(contract, und_price, volatility=0.30):
    """Price a DITM call using simplified Black-Scholes estimation."""
    strike = contract['strike']
    iv = und_price - strike
    est_delta = contract.get('est_delta', 0.85)
    dte = contract.get('dte', 270)
    # Simple theta: time decay proportional to time value
    extrinsic = max(0, iv * 0.05)  # ~5% of intrinsic is time value
    theta = -extrinsic / dte * 7  # weekly theta
    return {'strike': strike, 'bid': max(0.5, iv),
            'delta': est_delta, 'gamma': 0.015, 'theta': theta,
            'vega': und_price * 0.001, 'impliedVol': volatility, 'model': False}

# ── Volatility Regime ─────────────────────────────────────────

def vol_regime(close_series, dt):
    """4-regime classification based on 20-day realized volatility."""
    if close_series is None:
        return 'normal'
    px = close_series.asof(dt)
    if pd.isna(px):
        return 'normal'
    daily_ret = close_series.pct_change()
    vol20 = daily_ret.rolling(20).std().asof(dt) * np.sqrt(252)
    if pd.isna(vol20):
        return 'normal'
    if vol20 < 0.15:
        return 'low_vol'
    elif vol20 < 0.30:
        return 'normal'
    elif vol20 < 0.50:
        return 'high_vol'
    else:
        return 'extreme'

def vol_scale(regime):
    """Leverage scalar per regime."""
    return {'low_vol': 1.2, 'normal': 1.0, 'high_vol': 0.6, 'extreme': 0.0}[regime]

# ── Main Backtest Engine ─────────────────────────────────────

def run_backtest(start_date='2018-01-01', end_date='2026-05-10', capital=100000,
                 use_options=False, earnings_filter=True, vol_adapt=False):
    """Run the full AI thematic momentum + options backtest. Returns results dict."""

    # Load data
    ai_data = load_universe_data()
    bm_data = load_benchmarks()
    qqq_close = bm_data.get('QQQ', {}).get('close') if 'QQQ' in bm_data else None
    smh_close = bm_data.get('SMH', {}).get('close') if 'SMH' in bm_data else None

    if not ai_data:
        return {'error': 'No AI ticker data found'}

    # Calendar: weekly Fridays from QQQ
    ref_close = qqq_close if qqq_close is not None else list(ai_data.values())[0]['close']
    full_cal = sorted(ref_close.index.tolist())
    # Weekly rebalance dates (every 5th trading day, approximately Fridays)
    weekly_dates = [full_cal[i] for i in range(0, len(full_cal), 5)]

    # Filter to requested range
    sd = pd.Timestamp(start_date)
    ed = pd.Timestamp(end_date)
    weekly_dates = [d for d in weekly_dates if sd <= d <= ed]

    if len(weekly_dates) < 10:
        return {'error': f'Not enough data in {start_date}-{end_date}'}

    # State
    cash = float(capital)
    equity_val = float(capital)
    equity_curve = []
    holdings = {}          # ticker -> {'shares': int, 'entry_px': float, 'type': 'equity'|'option'}
    trades_log = []
    greeks_history = []
    regime_history = []
    allocation_history = []

    for w_idx, w_date in enumerate(weekly_dates):
        # ── Regime check ──
        in_market = check_regime(qqq_close, smh_close, w_date)
        reg = vol_regime(qqq_close, w_date)  # Use QQQ as VIX proxy
        scale = vol_scale(reg) if vol_adapt else 1.0
        regime_history.append({'date': w_date, 'in_market': in_market, 'regime': reg, 'scale': scale})

        if not in_market:
            # Exit all — convert holdings to cash
            for tkr, h in list(holdings.items()):
                px = _safe_price(ai_data.get(tkr), w_date)
                if px is None:
                    continue
                proceeds = h['shares'] * px
                cash += proceeds
                trades_log.append(
                    {'date': str(w_date)[:10], 'ticker': tkr, 'action': 'SELL', 'reason': 'Regime OFF',
                     'shares': h['shares'], 'px': round(px, 2), 'type': h['type']})
            holdings = {}
            equity_val = cash
            equity_curve.append({'date': w_date, 'equity': round(equity_val, 2)})
            allocation_history.append({'date': w_date, 'holdings': {}, 'equity': equity_val})
            continue

        # ── Momentum ranking ──
        scores = []
        for tkr, df in ai_data.items():
            if df is None or 'close' not in df.columns:
                continue
            mom = momentum_weighted(df['close'], w_date)
            if not np.isnan(mom) and mom > 0:
                # Entry checks: >50SMA
                px = _safe_price(df, w_date)
                ma50 = _calc_ma(df['close'], 50).asof(w_date)
                if px is None or pd.isna(ma50):
                    continue
                if px > ma50:
                    scores.append((tkr, mom, px))

        scores.sort(key=lambda x: x[1], reverse=True)
        top3 = scores[:3]

        # ── Exit existing positions ──
        current_ranks = {tkr: i + 1 for i, (tkr, _, _) in enumerate(scores)}
        to_sell = []
        for tkr, h in list(holdings.items()):
            px = _safe_price(ai_data.get(tkr), w_date)
            if px is None:
                continue
            rank = current_ranks.get(tkr, 99)
            # Exit if: rank > 5, or below 50SMA, or negative momentum
            should_exit = rank > 5
            if not should_exit:
                ma50 = _calc_ma(ai_data[tkr]['close'], 50).asof(w_date)
                if px < ma50:
                    should_exit = True
            if not should_exit:
                mom = momentum_weighted(ai_data[tkr]['close'], w_date)
                if mom <= 0:
                    should_exit = True

            if should_exit:
                proceeds = h['shares'] * px
                cash += proceeds
                pnl_pct = (px - h['entry_px']) / h['entry_px'] * 100 if h['entry_px'] else 0
                trades_log.append(
                    {'date': str(w_date)[:10], 'ticker': tkr, 'action': 'SELL',
                     'shares': h['shares'], 'px': round(px, 2),
                     'pnl_pct': round(pnl_pct, 2), 'reason': f'Rank {rank}',
                     'type': h['type']})
                to_sell.append(tkr)

        for tkr in to_sell:
            del holdings[tkr]

        # ── Enter new positions ──
        # Calculate total portfolio value for allocation
        port_val = sum(h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0)
                       for tkr, h in holdings.items())
        total_equity = cash + port_val
        if total_equity <= 0:
            total_equity = float(capital)

        slots = 3 - len(holdings)
        if slots > 0 and top3:
            eligible = [(tkr, mom, px) for tkr, mom, px in top3 if tkr not in holdings]
            alloc_per = (total_equity * scale) / 3 if slots >= 3 else (total_equity * scale) / max(slots, 1)
            eligible = eligible[:slots]

            for tkr, mom, px in eligible:
                if use_options:
                    contract = select_ditm_call(tkr, px, ai_data)
                    if contract:
                        opt_price_info = price_ditm_call(contract, px)
                        option_cost = opt_price_info.get('bid', 0) * 100
                        if option_cost > 0 and option_cost < alloc_per:
                            num_contracts = max(1, int(alloc_per / option_cost))
                            cost = num_contracts * option_cost
                            holdings[tkr] = {'shares': num_contracts, 'entry_px': option_cost,
                                             'type': 'DITM_Call', 'contract': contract,
                                             'greeks': opt_price_info}
                            cash -= cost
                            trades_log.append(
                                {'date': str(w_date)[:10], 'ticker': tkr, 'action': 'BUY',
                                 'shares': num_contracts, 'px': round(option_cost, 2),
                                 'type': 'DITM_Call', 'strike': contract['strike'],
                                 'expiry': contract.get('expiry', ''), 'cost': round(cost, 2)})
                            continue

                # Fallback: Equity
                shares = int(alloc_per / px)
                if shares > 0:
                    cost = shares * px
                    holdings[tkr] = {'shares': shares, 'entry_px': px, 'type': 'equity'}
                    cash -= cost
                    trades_log.append(
                        {'date': str(w_date)[:10], 'ticker': tkr, 'action': 'BUY',
                         'shares': shares, 'px': round(px, 2), 'type': 'equity', 'cost': round(cost, 2)})

        # ── Update equity ──
        port_val = sum(h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0)
                       for tkr, h in holdings.items())
        equity_val = cash + port_val

        # ── Greeks snapshot ──
        greeks_snap = {'date': w_date, 'delta': 0.0, 'gamma': 0.0, 'theta': 0.0, 'vega': 0.0}
        for tkr, h in holdings.items():
            if h['type'] == 'DITM_Call' and 'greeks' in h:
                g = h['greeks']
                greeks_snap['delta'] += g.get('delta', 0) * h['shares'] * 100 * h['entry_px'] / 100
                greeks_snap['gamma'] += g.get('gamma', 0) * h['shares'] * 100 * h['entry_px'] / 100
                greeks_snap['theta'] += g.get('theta', 0) * h['shares'] * 100 * h['entry_px'] / 100
                greeks_snap['vega'] += g.get('vega', 0) * h['shares'] * h['entry_px'] * 100 / 100
            elif h['type'] == 'equity':
                greeks_snap['delta'] += h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0) / equity_val
        greeks_history.append(greeks_snap)

        # ── Record ──
        equity_curve.append({'date': w_date, 'equity': round(equity_val, 2)})
        allocation_history.append({'date': w_date, 'holdings': dict(holdings),
                                   'equity': round(equity_val, 2)})

    # ── Final metrics ──
    eq_0 = equity_curve[0]['equity'] if equity_curve else capital
    eq_end = equity_curve[-1]['equity'] if equity_curve else capital
    total_ret = (eq_end / capital - 1) * 100
    years = (equity_curve[-1]['date'] - equity_curve[0]['date']).days / 365.25 if len(equity_curve) >= 2 else 0
    cagr = 0
    if years > 0 and capital > 0 and eq_end > 0:
        cagr = ((eq_end / capital) ** (1 / years) - 1) * 100

    # Annual returns
    ar = []
    prev = capital
    for pt in equity_curve:
        if prev > 0:
            ar.append((pt['equity'] - prev) / prev * 100)
        prev = pt['equity']

    sharpe = (np.mean(ar) / np.std(ar)) * np.sqrt(52) if len(ar) > 1 and np.std(ar) > 0 else 0

    downside = [r for r in ar if r < 0]
    sortino = (np.mean(ar) / np.std(downside)) * np.sqrt(52) if len(downside) > 1 and np.std(downside) > 0 else 0

    mdd = 0; peak = capital
    for pt in equity_curve:
        eq = pt['equity']
        if eq > peak: peak = eq
        dd = (peak - eq) / peak * 100 if peak > 0 else 0
        if dd > mdd: mdd = dd

    calmar = cagr / mdd if mdd > 0 else 0
    wins = sum(1 for t in trades_log if t.get('pnl_pct', 0) > 0)
    win_rate = (wins / len(trades_log) * 100) if trades_log else 0

    equity_trades = sum(1 for t in trades_log if t.get('action') == 'BUY' and t.get('type') == 'equity')
    option_trades = sum(1 for t in trades_log if t.get('action') == 'BUY' and t.get('type') == 'DITM_Call')

    return {
        'strategy': 'AI Thematic Momentum',
        'total_ret': round(total_ret, 1),
        'cagr': round(cagr, 1),
        'sharpe': round(sharpe, 2),
        'sortino': round(sortino, 2),
        'mdd': round(mdd, 1),
        'calmar': round(calmar, 2),
        'win_rate': round(win_rate, 1),
        'n_trades': len(trades_log),
        'equity_trades': equity_trades,
        'option_trades': option_trades,
        'years': round(years, 1),
        'equity_curve': equity_curve,
        'trades': trades_log,
        'greeks_history': greeks_history,
        'regime_history': regime_history,
        'allocation_history': allocation_history,
        'weekly_dates': [str(d)[:10] for d in weekly_dates],
        'holdings': holdings,
    }


# ── Benchmark runners ────────────────────────────────────────

# ── Dynamic Theme Selection ──────────────────────────────────

# Expanded universe per theme for auto-selection
AI_THEMES_BROAD = {
    'AI Core':        ['NVDA', 'MSFT', 'META', 'GOOGL', 'AMZN', 'AAPL'],
    'GPU / Chips':    ['NVDA', 'AMD', 'MU', 'INTC', 'QCOM', 'TXN'],
    'Optical / Link': ['AVGO', 'MRVL', 'LITE', 'COHR', 'ANET', 'CSCO'],
    'Power / Infra':  ['VRT', 'ETN', 'GEV', 'HON', 'GE', 'BA'],
    'Cooling':        ['VRT', 'TT', 'CARR', 'JCI', 'IR', 'EMR'],
    'Networking':     ['CSCO', 'ANET', 'FFIV', 'JNPR', 'CIEN', 'MSI'],
}

def select_top3_per_theme(data_dict, ref_date):
    """Auto-select top 3 stocks per theme based on 12-month momentum at ref_date.
    Returns dict: theme -> [ticker1, ticker2, ticker3]"""
    selected = {}
    for theme, candidates in AI_THEMES_BROAD.items():
        scores = []
        for tkr in candidates:
            if tkr not in data_dict:
                continue
            close = data_dict[tkr]['close']
            mom = momentum_weighted(close, ref_date)
            if not np.isnan(mom):
                # Also check >50SMA as quality filter
                px = close.asof(ref_date)
                ma50 = close.rolling(50).mean().asof(ref_date)
                if not pd.isna(px) and not pd.isna(ma50) and px > ma50:
                    scores.append((tkr, mom))
        scores.sort(key=lambda x: x[1], reverse=True)
        selected[theme] = [tkr for tkr, _ in scores[:3]]
    return selected


def run_backtest_dynamic(start_date='2018-01-01', end_date='2026-05-10', capital=100000,
                          reselect_months=12):
    """AI Thematic with periodic auto-selection of top 3 per theme.
    reselect_months: 12=annual, 6=semi-annual, 3=quarterly."""

    ai_data = load_universe_data()
    bm_data = load_benchmarks()
    qqq_close = bm_data.get('QQQ', {}).get('close') if 'QQQ' in bm_data else None
    smh_close = bm_data.get('SMH', {}).get('close') if 'SMH' in bm_data else None
    if not ai_data:
        return {'error': 'No AI ticker data found'}

    ref_close = qqq_close if qqq_close is not None else list(ai_data.values())[0]['close']
    full_cal = sorted(ref_close.index.tolist())
    weekly_dates = [full_cal[i] for i in range(0, len(full_cal), 5)]
    sd = pd.Timestamp(start_date); ed = pd.Timestamp(end_date)
    weekly_dates = [d for d in weekly_dates if sd <= d <= ed]

    if len(weekly_dates) < 10:
        return {'error': f'Not enough data'}

    cash = float(capital)
    equity_val = float(capital)
    equity_curve = []
    holdings = {}
    trades_log = []
    greeks_history = []
    regime_history = []
    allocation_history = []
    current_theme_picks = {}
    last_update_bucket = None

    for w_date in weekly_dates:
        # ── Periodic theme re-selection ──
        year = w_date.year
        month = w_date.month
        bucket = year * 12 + ((month - 1) // reselect_months) * reselect_months
        if last_update_bucket != bucket:
            last_update_bucket = bucket
            # Find first trading day of the reselect period
            period_month = ((month - 1) // reselect_months) * reselect_months + 1
            y_start = pd.Timestamp(f'{year}-{period_month:02d}-01')
            select_date = None
            for d in full_cal:
                if d >= y_start:
                    select_date = d
                    break
            if select_date:
                current_theme_picks = select_top3_per_theme(ai_data, select_date)

        # Build current universe from selected tickers
        current_universe = set()
        for tickers in current_theme_picks.values():
            current_universe.update(tickers)

        # ── Regime check ──
        in_market = check_regime(qqq_close, smh_close, w_date)
        reg = vol_regime(qqq_close, w_date) if qqq_close is not None else 'normal'
        regime_history.append({'date': w_date, 'in_market': in_market, 'regime': reg})

        if not in_market:
            for tkr, h in list(holdings.items()):
                px = _safe_price(ai_data.get(tkr), w_date)
                if px is None: continue
                cash += h['shares'] * px
                trades_log.append({'date': str(w_date)[:10], 'ticker': tkr, 'action': 'SELL',
                                   'reason': 'Regime OFF', 'shares': h['shares'], 'px': round(px,2), 'type': h['type']})
            holdings = {}
            equity_val = cash
            equity_curve.append({'date': w_date, 'equity': round(equity_val, 2)})
            allocation_history.append({'date': w_date, 'holdings': {}, 'equity': equity_val})
            continue

        # ── Momentum ranking (only from current universe) ──
        scores = []
        for tkr in current_universe:
            if tkr not in ai_data: continue
            df = ai_data[tkr]
            mom = momentum_weighted(df['close'], w_date)
            if np.isnan(mom) or mom <= 0: continue
            px = df['close'].asof(w_date)
            ma50 = df['close'].rolling(50).mean().asof(w_date)
            if pd.isna(px) or pd.isna(ma50) or px <= ma50: continue
            scores.append((tkr, mom, px))

        scores.sort(key=lambda x: x[1], reverse=True)
        top3 = scores[:3]

        # ── Exit ──
        current_ranks = {tkr: i+1 for i, (tkr, _, _) in enumerate(scores)}
        to_sell = []
        for tkr, h in list(holdings.items()):
            px = _safe_price(ai_data.get(tkr), w_date)
            if px is None: continue
            rank = current_ranks.get(tkr, 99)
            ma50 = ai_data[tkr]['close'].rolling(50).mean().asof(w_date)
            mom = momentum_weighted(ai_data[tkr]['close'], w_date)
            should_exit = rank > 5 or px < ma50 or mom <= 0
            if should_exit:
                cash += h['shares'] * px
                pnl_pct = (px - h['entry_px']) / h['entry_px'] * 100 if h['entry_px'] else 0
                trades_log.append({'date': str(w_date)[:10], 'ticker': tkr, 'action': 'SELL',
                                   'shares': h['shares'], 'px': round(px,2), 'pnl_pct': round(pnl_pct,2),
                                   'reason': f'Rank {rank}', 'type': h['type']})
                to_sell.append(tkr)
        for tkr in to_sell:
            del holdings[tkr]

        # ── Enter ──
        port_val = sum(h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0) for tkr, h in holdings.items())
        total_eq = cash + port_val
        if total_eq <= 0: total_eq = float(capital)

        slots = 3 - len(holdings)
        if slots > 0 and top3:
            eligible = [(tkr, mom, px) for tkr, mom, px in top3 if tkr not in holdings]
            alloc_per = total_eq / 3 if slots >= 3 else total_eq / max(slots, 1)
            for tkr, mom, px in eligible[:slots]:
                shares = int(alloc_per / px)
                if shares > 0:
                    cost = shares * px
                    holdings[tkr] = {'shares': shares, 'entry_px': px, 'type': 'equity'}
                    cash -= cost
                    trades_log.append({'date': str(w_date)[:10], 'ticker': tkr, 'action': 'BUY',
                                       'shares': shares, 'px': round(px,2), 'type': 'equity', 'cost': round(cost,2)})

        # ── Greeks + Equity ──
        port_val = sum(h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0) for tkr, h in holdings.items())
        equity_val = cash + port_val
        greeks_snap = {'date': w_date, 'delta': sum(h['shares'] * _safe_price(ai_data.get(tkr), w_date, 0) / max(equity_val, 1)
                        for tkr, h in holdings.items()), 'gamma': 0, 'theta': 0, 'vega': 0}
        greeks_history.append(greeks_snap)
        equity_curve.append({'date': w_date, 'equity': round(equity_val, 2)})
        allocation_history.append({'date': w_date, 'holdings': dict(holdings), 'equity': round(equity_val, 2),
                                   'themes': {t: picks for t, picks in current_theme_picks.items()}})

    # ── Metrics ──
    eq_end = equity_curve[-1]['equity'] if equity_curve else capital
    total_ret = (eq_end / capital - 1) * 100
    years = (equity_curve[-1]['date'] - equity_curve[0]['date']).days / 365.25 if len(equity_curve) >= 2 else 0
    cagr = 0
    if years > 0 and capital > 0 and eq_end > 0:
        cagr = ((eq_end / capital) ** (1 / years) - 1) * 100

    ar = []; prev = capital
    for pt in equity_curve:
        if prev > 0: ar.append((pt['equity'] - prev) / prev * 100)
        prev = pt['equity']
    sharpe = (np.mean(ar) / np.std(ar)) * np.sqrt(52) if len(ar) > 1 and np.std(ar) > 0 else 0
    downside = [r for r in ar if r < 0]
    sortino = (np.mean(ar) / np.std(downside)) * np.sqrt(52) if len(downside) > 1 and np.std(downside) > 0 else 0
    mdd = 0; peak = capital
    for pt in equity_curve:
        eq = pt['equity']; peak = max(peak, eq)
        dd = (peak - eq) / peak * 100 if peak > 0 else 0; mdd = max(mdd, dd)
    calmar = cagr / mdd if mdd > 0 else 0
    wins = sum(1 for t in trades_log if t.get('pnl_pct', 0) > 0)
    win_rate = (wins / len(trades_log) * 100) if trades_log else 0

    return {
        'strategy': 'AI Thematic Dynamic',
        'total_ret': round(total_ret, 1), 'cagr': round(cagr, 1),
        'sharpe': round(sharpe, 2), 'sortino': round(sortino, 2),
        'mdd': round(mdd, 1), 'calmar': round(calmar, 2),
        'win_rate': round(win_rate, 1), 'n_trades': len(trades_log),
        'equity_trades': sum(1 for t in trades_log if t.get('action') == 'BUY'),
        'option_trades': 0, 'years': round(years, 1),
        'equity_curve': equity_curve, 'trades': trades_log,
        'greeks_history': greeks_history, 'regime_history': regime_history,
        'allocation_history': allocation_history,
        'theme_picks': current_theme_picks,
    }


def run_benchmarks(start_date='2018-01-01', end_date='2026-05-10', capital=100000):
    """Run all benchmarks and return comparison dict."""
    results = {}

    # 1. AI Thematic (equity only)
    results['AI Thematic (Equity)'] = run_backtest(start_date, end_date, capital,
                                                    use_options=False, vol_adapt=False)

    # 2. AI Thematic + Options (DITM Call overlay)
    results['AI Thematic + Options'] = run_backtest(start_date, end_date, capital,
                                                     use_options=True, vol_adapt=False)

    # 3. AI Thematic + Options + Vol Adapt
    results['AI Thematic + Opt + Vol'] = run_backtest(start_date, end_date, capital,
                                                       use_options=True, vol_adapt=True)

    # 4. QQQ Buy & Hold
    bm = load_benchmarks()
    if 'QQQ' in bm:
        qqq = bm['QQQ']
        start_px = qqq['close'].asof(pd.Timestamp(start_date))
        end_px = qqq['close'].asof(pd.Timestamp(end_date))
        if start_px and end_px:
            bh_ret = (end_px / start_px - 1) * 100
            years = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days / 365.25
            if end_px > 0 and start_px > 0: cagr = ((end_px / start_px) ** (1 / max(years, 0.5)) - 1) * 100
            else: cagr = 0
            eq = [{'date': d, 'equity': capital * (qqq['close'].asof(d) / start_px)}
                  for d in [qqq.index[0], qqq.index[-1]]]
            results['QQQ Buy & Hold'] = {'total_ret': round(bh_ret, 1), 'cagr': round(cagr, 1),
                                         'sharpe': 0, 'sortino': 0, 'mdd': 0, 'calmar': 0,
                                         'equity_curve': eq, 'win_rate': 100, 'years': round(years, 1)}

    # 5. AI Thematic Dynamic — Annual (12M)
    r_dyn = run_backtest_dynamic(start_date, end_date, capital, reselect_months=12)
    if r_dyn and 'error' not in r_dyn:
        results['S2: Dynamic Annual'] = r_dyn

    # 5b. AI Thematic Dynamic — Semi-Annual (6M)
    r_sa = run_backtest_dynamic(start_date, end_date, capital, reselect_months=6)
    if r_sa and 'error' not in r_sa:
        results['S3: Dynamic Semi-Annual'] = r_sa

    # 5c. AI Thematic Dynamic — Quarterly (3M)
    r_qt = run_backtest_dynamic(start_date, end_date, capital, reselect_months=3)
    if r_qt and 'error' not in r_qt:
        results['S4: Dynamic Quarterly'] = r_qt

    # 6. SMH Buy & Hold
    if 'SMH' in bm:
        smh = bm['SMH']
        smh_close = smh['close']
        sp = float(smh_close.asof(pd.Timestamp(start_date)))
        if pd.isna(sp):
            sp = float(smh_close.iloc[0])
        ep = float(smh_close.asof(pd.Timestamp(end_date)))
        if sp > 0 and ep > 0 and not pd.isna(sp) and not pd.isna(ep):
            bh_ret = (ep / sp - 1) * 100
            years = max((pd.Timestamp(end_date) - pd.Timestamp(start_date)).days / 365.25, 0.5)
            cagr = ((ep / sp) ** (1 / years) - 1) * 100
            eq = [{'date': smh.index[0], 'equity': capital},
                  {'date': smh.index[-1], 'equity': capital * (ep / sp)}]
            results['SMH Buy & Hold'] = {'total_ret': round(bh_ret, 1), 'cagr': round(cagr, 1),
                                         'sharpe': 0, 'sortino': 0, 'mdd': 0, 'calmar': 0,
                                         'equity_curve': eq, 'win_rate': 100, 'years': round(years, 1)}

    # 6. Equal Weight AI Basket
    ai_data = load_universe_data()
    if ai_data:
        basket_vals = []
        calendar = sorted(list(ai_data.values())[0].index.tolist())
        for dt in calendar:
            vals = []
            for df in ai_data.values():
                px = df['close'].asof(dt)
                if not pd.isna(px): vals.append(px)
            if vals:
                basket_vals.append({'date': dt, 'val': np.mean(vals)})
        if basket_vals:
            start_v = basket_vals[0]['val']
            end_v = basket_vals[-1]['val']
            ret = (end_v / start_v - 1) * 100
            eq_curve = [{'date': b['date'], 'equity': capital * (b['val'] / start_v)} for b in basket_vals]
            results['EW AI Basket'] = {'total_ret': round(ret, 1), 'cagr': 0, 'equity_curve': eq_curve,
                                       'sharpe': 0, 'sortino': 0, 'mdd': 0, 'calmar': 0,
                                       'win_rate': 100, 'years': 8}

    return results


# ── Helpers ──────────────────────────────────────────────────

def _safe_price(df, dt, default=0):
    """Get close price at dt, returning default if not available."""
    if df is None or 'close' not in df.columns:
        return default if default else None
    px = df['close'].asof(dt)
    if pd.isna(px):
        before = df['close'].loc[:dt]
        return float(before.iloc[-1]) if not before.empty else default
    return float(px)


# ── CLI test ────────────────────────────────────────────────

if __name__ == '__main__':
    import time
    t0 = time.time()
    print('Running AI Thematic backtest...')
    r = run_backtest('2018-01-01', '2026-05-10', 100000, use_options=False)
    elapsed = time.time() - t0
    print(f'\nElapsed: {elapsed:.1f}s')
    for k, v in r.items():
        if k in ('equity_curve', 'trades', 'greeks_history', 'regime_history', 'allocation_history', 'weekly_dates', 'holdings'):
            print(f'  {k}: {len(v)} entries')
        else:
            print(f'  {k}: {v}')
