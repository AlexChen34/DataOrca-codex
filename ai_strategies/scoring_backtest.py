"""Scoring Engine Backtest: Sections 8-14.

Uses composite 6-factor scoring + 23-theme hierarchical selection + P0-1 execution.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List

from . import portfolio as pf
from . import execution as ex
from . import scoring
from . import themes
from . import regime as reg
from . import risk
from . import rotation as rot

_DATA_DIR = Path(__file__).parent.parent / 'data'


def _load_parquet(ticker: str):
    fpath = _DATA_DIR / f'{ticker}.parquet'
    if not fpath.exists():
        return None
    df = pd.read_parquet(fpath)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        if df['date'].dt.tz is not None:
            df['date'] = df['date'].dt.tz_localize(None)
        df = df.set_index('date')
    return df


def _get_price(df, dt):
    if df is None or 'close' not in df.columns:
        return None
    px = df['close'].asof(dt)
    if pd.isna(px):
        before = df['close'].loc[:dt]
        return float(before.iloc[-1]) if not before.empty else None
    return float(px)


def run_scoring_backtest(start_date='2018-01-01', end_date='2026-05-12',
                         capital=100000, universe_refresh_months=0,
                         max_positions=15) -> Dict:
    """Full institutional scoring engine backtest."""
    sd = pd.Timestamp(start_date); ed = pd.Timestamp(end_date)

    # Calendar
    spy_data = _load_parquet('SPY')
    if spy_data is None:
        return {'error': 'SPY data not found'}
    calendar = sorted(spy_data.index.tolist())
    weekly_dates = [calendar[i] for i in range(0, len(calendar), 5)]
    weekly_dates = [d for d in weekly_dates if sd <= d <= ed]
    if len(weekly_dates) < 10:
        return {'error': 'Not enough data'}

    # Universe
    all_tickers = themes.get_all_universe_tickers()
    all_data = {t: _load_parquet(t) for t in all_tickers if _load_parquet(t) is not None}
    ticker_close_map = {t: df['close'] for t, df in all_data.items() if 'close' in df.columns}

    # Portfolio
    port = pf.PortfolioState(cash=float(capital))
    port.update_nav()

    equity_curve = []; trades_log = []; regime_history = []
    pending_orders: List[ex.PendingOrder] = []
    scoring_snapshots = []
    theme_score_history = []  # Track theme scores over time for trend chart
    last_refresh_bucket = None

    for w_idx, w_date in enumerate(weekly_dates):
        w_date_str = str(w_date)[:10]
        w_idx_next = w_idx + 1
        exec_date = str(weekly_dates[w_idx_next])[:10] if w_idx_next < len(weekly_dates) else w_date_str

        # P0-1: Execute pending orders first
        fills = ex.execute_order_book(pending_orders, ticker_close_map, w_date_str)
        for fill in fills:
            if fill['side'] == 'BUY':
                port.cash -= fill['gross'] + fill['fee']
                port.fees_paid += fill['fee']
                port.turnover += fill['gross']
                if fill['ticker'] in port.holdings:
                    h = port.holdings[fill['ticker']]
                    total_cost = h.avg_cost * h.shares + fill['gross']
                    h.shares += fill['shares']
                    h.avg_cost = total_cost / max(h.shares, 1)
                    h.update_market(fill['execution_price'])
                else:
                    port.add_holding(fill['ticker'], fill['shares'], fill['execution_price'],
                                     fill['execution_price'], w_date_str)
            else:
                proceeds = fill['gross'] - fill['fee']
                port.cash += proceeds; port.fees_paid += fill['fee']
                port.turnover += fill['gross']
                if fill['ticker'] in port.holdings:
                    h = port.holdings[fill['ticker']]
                    h.shares -= fill['shares']
                    if h.shares <= 0:
                        port.remove_holding(fill['ticker'])
            trades_log.append(fill)
        pending_orders = [o for o in pending_orders if not o.executed]

        # Periodic universe refresh
        if universe_refresh_months > 0:
            month = w_date.month
            bucket = w_date.year * 12 + ((month - 1) // universe_refresh_months) * universe_refresh_months
            if bucket != last_refresh_bucket:
                last_refresh_bucket = bucket
                all_data = {t: _load_parquet(t) for t in all_tickers if _load_parquet(t) is not None}
                ticker_close_map = {t: df['close'] for t, df in all_data.items() if 'close' in df.columns}

        # Regime (Section 4)
        regime_result = reg.compute_regime_4f(w_date)
        regime_history.append(regime_result)
        in_market = regime_result['state'] in ('FULL_RISK_ON', 'MODERATE_RISK')
        target_exposure = regime_result['target_exposure']

        if not in_market or ticker_close_map is None:
            for tkr in list(port.holdings.keys()):
                if port.holdings[tkr].shares > 0:
                    px = _get_price(all_data.get(tkr), w_date) or 0
                    pending_orders.append(ex.PendingOrder(
                        signal_date=w_date_str, execution_date=exec_date,
                        ticker=tkr, side='SELL', shares=port.holdings[tkr].shares,
                        signal_price=px, reason='Close:RegimeOFF', momentum_score=0))
            port.update_nav()
            equity_curve.append({'date': w_date, 'equity': round(port.nav, 2)})
            continue

        # Compute composite scores (Section 5-7)
        scored_df = scoring.compute_composite_scores(ticker_close_map, w_date)
        scoring_snapshots.append({"date": w_date_str, "scored": scored_df.head(20).to_dict('records')})

        # Theme-level aggregation + rotation detection
        theme_scores = rot.compute_theme_scores(scored_df)

        # Save theme scores every week for trend chart
        theme_score_history.append({
            'date': w_date_str,
            'themes': theme_scores[['theme','avg_score','theme_key']].to_dict('records')
        })

        # Rotation detection (requires 2 weeks of data)
        if w_idx > 0 and len(theme_score_history) >= 2:
            prev = pd.DataFrame(theme_score_history[-2]['themes'])
            if 'theme_key' in prev.columns and 'avg_score' in prev.columns:
                prev = prev.rename(columns={'avg_score': 'prev_score'})
                curr = theme_scores[['theme_key','avg_score']]
                rot_result = rot.detect_rotation(prev, curr)
                scored_df = rot.apply_rotation_tags(scored_df, rot_result.get("stock_tags", {}))
            else:
                rot_result = {"accelerating":[], "decelerating":[], "rotation_active":False,
                              "rotation_signals":[], "stock_tags":{}}
        else:
            rot_result = {"accelerating":[], "decelerating":[], "rotation_active":False,
                          "rotation_signals":[], "stock_tags":{}}

        # Hierarchical selection (Section 7)
        selected = scoring.select_candidates(scored_df, max_positions)
        # Multi-portfolio variants (computed for display, not used for trading)
        pf_aggressive = rot.build_portfolio(scored_df, "aggressive")
        pf_ai_infra = rot.build_portfolio(scored_df, "ai_infra")
        pf_compounders = rot.build_portfolio(scored_df, "compounders")

        # Volatility weights (Section 9)
        cand_close = {t: ticker_close_map[t] for t in selected if t in ticker_close_map}
        if cand_close:
            vol_weights = risk.compute_vol_weights(cand_close, w_date)
            sector_map = risk.load_sector_map()
            vol_weights = risk.apply_sector_limits(vol_weights, sector_map, max_sector=0.30, max_chip=0.35)

            # Scale by target exposure
            for tkr in list(vol_weights.keys()):
                vol_weights[tkr] *= target_exposure
                if vol_weights[tkr] > 0.15:  # Section 9: single position max 15%
                    vol_weights[tkr] = 0.15
            # Re-normalize
            tw = sum(vol_weights.values())
            if tw > 0:
                vol_weights = {t: w / tw for t, w in vol_weights.items()}

        # Exit logic (Section 12)
        to_sell = []
        existing_tickers = [t for t in port.holdings if port.holdings[t].shares > 0]
        for tkr in existing_tickers:
            px = _get_price(all_data.get(tkr), w_date)
            if px is None:
                to_sell.append(tkr)
                continue
            close = ticker_close_map.get(tkr)
            ma100 = close.rolling(100).mean().asof(w_date) if close is not None else None
            exit_reasons = []
            if ma100 is not None and px < ma100:
                exit_reasons.append('TrendFail')
            rank = scored_df[scored_df['ticker'] == tkr]['rank'].values
            if len(rank) > 0 and rank[0] > max_positions * 2:
                exit_reasons.append('RankCollapse')
            if tkr not in selected:
                exit_reasons.append('NotSelected')
            if exit_reasons:
                to_sell.append(tkr)

        # Sell orders
        for tkr in to_sell:
            if tkr in port.holdings and port.holdings[tkr].shares > 0:
                px = _get_price(all_data.get(tkr), w_date) or 0
                pending_orders.append(ex.PendingOrder(
                    signal_date=w_date_str, execution_date=exec_date,
                    ticker=tkr, side='SELL', shares=port.holdings[tkr].shares,
                    signal_price=px, reason=f'Close:{"+".join(exit_reasons) if exit_reasons else "Exit"}',
                    momentum_score=0))

        # Buy orders (full rebalance per Section 11)
        for tkr, target_w in vol_weights.items():
            if tkr in to_sell:
                continue
            current_h = port.get_holding(tkr)
            current_shares = current_h.shares if current_h else 0
            target_value = max(port.nav, 1.0) * max(target_w, 0.01)
            px = _get_price(all_data.get(tkr), w_date) or 0
            if px <= 0:
                continue
            target_shares = int(target_value / px)
            delta = target_shares - current_shares
            if delta > 3:
                state = 'Open' if current_shares == 0 else 'Add'
                pending_orders.append(ex.PendingOrder(
                    signal_date=w_date_str, execution_date=exec_date,
                    ticker=tkr, side='BUY', shares=delta, signal_price=px,
                    reason=state, momentum_score=0))
            elif delta < -3:
                sell_shares = min(abs(delta), current_shares)
                if sell_shares > 0:
                    pending_orders.append(ex.PendingOrder(
                        signal_date=w_date_str, execution_date=exec_date,
                        ticker=tkr, side='SELL', shares=sell_shares, signal_price=px,
                        reason='Trim', momentum_score=0))

        port.update_nav()
        equity_curve.append({'date': w_date, 'equity': round(port.nav, 2)})

    # Metrics
    eq_end = equity_curve[-1]['equity'] if equity_curve else capital
    total_ret = (eq_end / capital - 1) * 100
    years = (equity_curve[-1]['date'] - equity_curve[0]['date']).days / 365.25 if len(equity_curve) >= 2 else 0
    cagr = ((eq_end / capital) ** (1 / years) - 1) * 100 if years > 0 and eq_end > 0 else 0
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

    # Latest scoring for display
    latest_scored = scoring_snapshots[-1]["scored"] if scoring_snapshots else []

    return {
        'total_ret': round(total_ret, 1), 'cagr': round(cagr, 1),
        'sharpe': round(sharpe, 2), 'sortino': round(sortino, 2),
        'mdd': round(mdd, 1), 'calmar': round(calmar, 2),
        'win_rate': round(sum(1 for t in trades_log if t.get('side') == 'SELL') / max(len(trades_log), 1) * 100, 1),
        'n_trades': len(trades_log), 'years': round(years, 1),
        'equity_curve': equity_curve, 'trades': trades_log,
        'regime_history': regime_history,
        'fees_paid': round(port.fees_paid, 4),
        'slippage_paid': round(port.slippage_paid, 4),
        'turnover': round(port.turnover, 2),
        'scoring_snapshots': scoring_snapshots,
        'latest_scored': latest_scored,
        'latest_theme_scores': rot.compute_theme_scores(pd.DataFrame(latest_scored)) if latest_scored else [],
        'theme_score_history': theme_score_history,
        'rotation_signals': rot_result.get("rotation_signals", []),
        'accelerating': rot_result.get("accelerating", []),
        'decelerating': rot_result.get("decelerating", []),
        'universe_size': len(ticker_close_map),
    }


def run_all_scoring(start_date='2018-01-01', end_date='2026-05-12', capital=100000) -> Dict:
    results = {}
    for name, freq in [('S1: Frozen', 0), ('S2: Annual', 12), ('S3: 6-Month', 6), ('S4: Quarterly', 3)]:
        results[name] = run_scoring_backtest(start_date, end_date, capital, freq)
    return results
