"""P0-1: Backtest Orchestrator with Signal/Execution Separation.

Phase 1 rebuild per spec:
  - Signal on bar T, execute on bar T+1 (lookahead fix)
  - Full P1-1 transaction costs
  - P0-3 portfolio accounting
  - P1-2 vol-adjusted sizing
  - P1-3 correlation filter
  - P1-4 multi-factor regime
  - P2-1 skip-period momentum
  - P2-2 multi-factor exits
"""

import numpy as np
import pandas as pd
from pathlib import Path
from datetime import timedelta
from typing import Dict, List, Optional, Tuple

from . import portfolio as pf
from . import execution as ex
from . import universe as univ
from . import signals
from . import regime as reg
from . import risk

_DATA_DIR = Path(__file__).parent.parent / 'data'

# ── Data loading ──────────────────────────────────────────────

def _load_parquet(ticker: str) -> Optional[pd.DataFrame]:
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


def load_universe_data(tickers: List[str]) -> Dict[str, pd.DataFrame]:
    data = {}
    for t in tickers:
        df = _load_parquet(t)
        if df is not None and len(df) >= 100:
            data[t] = df
    return data


def _get_price(df: Optional[pd.DataFrame], dt: pd.Timestamp) -> Optional[float]:
    """Get close price at dt. Returns None if unavailable."""
    if df is None or 'close' not in df.columns:
        return None
    px = df['close'].asof(dt)
    if pd.isna(px):
        before = df['close'].loc[:dt]
        if not before.empty:
            return float(before.iloc[-1])
        return None
    return float(px)


# ── Main backtest engine ──────────────────────────────────────

def run_backtest(start_date: str = '2018-01-01',
                 end_date: str = '2026-05-12',
                 capital: float = 100000,
                 universe_refresh_months: int = 0) -> Dict:
    """
    Phase 1 rebuild backtest.

    universe_refresh_months:
      0  → S1: Frozen at start (initial selection, never refreshed)
      12 → S2: Annual
      6  → S3: Semi-annual
      3  → S4: Quarterly

    Returns dict with all metrics, trades, equity curve, etc.
    """
    sd = pd.Timestamp(start_date)
    ed = pd.Timestamp(end_date)

    # ── Build trading calendar ──
    spy_data = _load_parquet('SPY')
    if spy_data is None:
        return {'error': 'SPY data not found'}
    calendar = sorted(spy_data.index.tolist())
    weekly_dates = [calendar[i] for i in range(0, len(calendar), 5)]
    weekly_dates = [d for d in weekly_dates if sd <= d <= ed]

    if len(weekly_dates) < 10:
        return {'error': f'Not enough data in {start_date}-{end_date}'}

    # ── Universe construction ──
    current_universe = []
    last_refresh_bucket = None

    if universe_refresh_months == 0:
        # S1: Frozen initial selection
        current_universe = univ.build_initial_frozen_universe(start_date)
    else:
        current_universe = univ.build_refreshed_universe(start_date)

    all_ticker_data = load_universe_data(current_universe)
    ticker_close_map = {t: df['close'] for t, df in all_ticker_data.items() if 'close' in df.columns}
    sector_map = risk.load_sector_map()

    # ── Portfolio state ──
    port = pf.PortfolioState(cash=float(capital))
    port.update_nav()

    # ── Backtest state ──
    equity_curve = []
    trades_log = []
    regime_history = []
    pending_orders: List[ex.PendingOrder] = []  # P0-1

    for w_idx, w_date in enumerate(weekly_dates):
        w_date_str = str(w_date)[:10]

        # ── P0-1: Execute pending orders FIRST (from previous bar's signals) ──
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
                    port.add_holding(fill['ticker'], fill['shares'],
                                     fill['execution_price'], fill['execution_price'], w_date_str)
            else:  # SELL
                proceeds = fill['gross'] - fill['fee']
                port.cash += proceeds
                port.fees_paid += fill['fee']
                port.turnover += fill['gross']
                if fill['ticker'] in port.holdings:
                    h = port.holdings[fill['ticker']]
                    pnl = (fill['execution_price'] - h.avg_cost) * fill['shares']
                    port.realized_pnl += pnl
                    h.shares -= fill['shares']
                    if h.shares <= 0:
                        port.remove_holding(fill['ticker'])
                    else:
                        h.update_market(fill['execution_price'])
            trades_log.append(fill)

        # Clear executed orders
        pending_orders = [o for o in pending_orders if not o.executed]

        # ── P0-2: Periodic universe refresh ──
        if universe_refresh_months > 0:
            month = w_date.month
            bucket = w_date.year * 12 + ((month - 1) // universe_refresh_months) * universe_refresh_months
            if bucket != last_refresh_bucket:
                last_refresh_bucket = bucket
                current_universe = univ.build_refreshed_universe(w_date_str)
                all_ticker_data = load_universe_data(current_universe)
                ticker_close_map = {t: df['close'] for t, df in all_ticker_data.items()
                                    if 'close' in df.columns}

        # ── Regime check ──
        regime_result = reg.compute_regime(w_date)
        regime_history.append(regime_result)
        in_market = regime_result['state'] in ('risk_on', 'reduced')
        target_exposure = regime_result['target_exposure']

        # ── P0-1: Generate signals (using CURRENT bar close) ──
        if in_market and target_exposure > 0 and ticker_close_map:
            # Rank stocks
            ranked = signals.rank_stocks(ticker_close_map, w_date)
            rs_scores = signals.sector_median_rs(ticker_close_map, sector_map, w_date)

            # P1-2: Vol-adjusted weights for top candidates
            top_candidates = [tkr for tkr, _, _ in ranked[:10]]
            cand_close_map = {t: ticker_close_map[t] for t in top_candidates if t in ticker_close_map}
            vol_weights = risk.compute_vol_weights(cand_close_map, w_date)

            # Sort by momentum * vol_weight
            weighted_scores = []
            for tkr, mom, px in ranked:
                if tkr not in vol_weights:
                    continue
                weighted_scores.append((tkr, mom * vol_weights.get(tkr, 0), px))

            weighted_scores.sort(key=lambda x: x[1], reverse=True)

            # P1-3: Correlation filter → select top 3
            selected = []
            existing_tickers = [t for t in port.holdings if port.holdings[t].shares > 0]
            for tkr, _, px in weighted_scores:
                if len(selected) >= 3:
                    break
                if tkr in existing_tickers:
                    selected.append(tkr)
                    continue
                if risk.correlation_filter(tkr, selected + existing_tickers, ticker_close_map, w_date):
                    selected.append(tkr)

            # P1-2: Apply sector limits to target weights
            n_positions = max(3, len(selected))
            target_weights = {}
            for tkr in selected[:3]:
                target_weights[tkr] = 1.0 / n_positions
            target_weights = risk.apply_sector_limits(target_weights, sector_map)

            # Scale by target exposure
            for tkr in target_weights:
                target_weights[tkr] *= target_exposure

            # ── P2-2: Multi-factor exit logic ──
            to_sell = []
            for tkr in existing_tickers:
                if tkr not in ticker_close_map:
                    to_sell.append(tkr)
                    continue
                close = ticker_close_map[tkr]
                px = _get_price(all_ticker_data.get(tkr), w_date)
                if px is None:
                    to_sell.append(tkr)
                    continue
                # Exit conditions
                ma100 = close.rolling(100).mean().asof(w_date)
                rank = next((i+1 for i, (t, _, _) in enumerate(ranked) if t == tkr), 99)
                rs = rs_scores.get(tkr, 0)
                exit_reasons = []
                if ma100 is not None and px < ma100:
                    exit_reasons.append('TrendFail')
                if rank > 5:
                    exit_reasons.append(f'Rank{rank}')
                if rs < -0.05:
                    exit_reasons.append('RSFail')
                if exit_reasons:
                    to_sell.append(tkr)

            # ── P0-1: Create pending orders for next bar execution ──
            # Determine next trading date
            w_idx_next = w_idx + 1
            if w_idx_next < len(weekly_dates):
                exec_date = str(weekly_dates[w_idx_next])[:10]
            else:
                exec_date = w_date_str  # Last bar: execute immediately

            # Sell orders — compute proper reason per exit condition
            for tkr in to_sell:
                if tkr in port.holdings and port.holdings[tkr].shares > 0:
                    px = _get_price(all_ticker_data.get(tkr), w_date) or 0
                    # Determine which exit condition triggered
                    close = ticker_close_map.get(tkr)
                    ma100 = close.rolling(100).mean().asof(w_date) if close is not None else None
                    rank = next((i+1 for i, (t, _, _) in enumerate(ranked) if t == tkr), 99)
                    rs = rs_scores.get(tkr, 0)
                    if ma100 is not None and px < ma100:
                        exit_reason = 'Close:TrendFail'
                    elif rs < -0.05:
                        exit_reason = 'Close:RSFail'
                    elif rank > 5:
                        exit_reason = f'Close:Rank{rank}'
                    else:
                        exit_reason = 'Close:Universal'
                    pending_orders.append(ex.PendingOrder(
                        signal_date=w_date_str, execution_date=exec_date,
                        ticker=tkr, side='SELL',
                        shares=port.holdings[tkr].shares,
                        signal_price=px,
                        reason=exit_reason,
                        momentum_score=ranked[0][1] if ranked else 0,
                    ))

            # Full rebalance orders (P0-3: buy underweight + sell overweight)
            for tkr, target_w in target_weights.items():
                if tkr in to_sell:
                    continue
                current_h = port.get_holding(tkr)
                current_shares = current_h.shares if current_h else 0
                target_value = max(port.nav, 1.0) * target_w
                px = _get_price(all_ticker_data.get(tkr), w_date) or 0
                if px <= 0:
                    continue
                target_shares = int(target_value / px)
                delta = target_shares - current_shares
                mom_score = next((s for t, s, _ in weighted_scores if t == tkr), 0)

                if delta > 3:
                    state = 'Open' if current_shares == 0 else 'Add'
                    pending_orders.append(ex.PendingOrder(
                        signal_date=w_date_str, execution_date=exec_date,
                        ticker=tkr, side='BUY', shares=delta,
                        signal_price=px, reason=state,
                        momentum_score=mom_score,
                    ))
                elif delta < -3:
                    sell_shares = min(abs(delta), current_shares)
                    if sell_shares > 0:
                        pending_orders.append(ex.PendingOrder(
                            signal_date=w_date_str, execution_date=exec_date,
                            ticker=tkr, side='SELL', shares=sell_shares,
                            signal_price=px, reason='Trim',
                            momentum_score=mom_score,
                        ))

        else:
            # Regime OFF: Sell everything
            for tkr in list(port.holdings.keys()):
                if port.holdings[tkr].shares > 0:
                    px = _get_price(all_ticker_data.get(tkr), w_date) or 0
                    w_idx_next = w_idx + 1
                    exec_date = str(weekly_dates[w_idx_next])[:10] if w_idx_next < len(weekly_dates) else w_date_str
                    pending_orders.append(ex.PendingOrder(
                        signal_date=w_date_str, execution_date=exec_date,
                        ticker=tkr, side='SELL',
                        shares=port.holdings[tkr].shares,
                        signal_price=px,
                        reason='Close:RegimeOFF',
                        momentum_score=0,
                    ))

        # ── Record equity ──
        port.update_nav()
        equity_curve.append({'date': w_date, 'equity': round(port.nav, 2)})

    # ── Compute metrics ──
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
    wins = sum(1 for t in trades_log if t.get('side') == 'SELL' and float(t.get('execution_price', 0)) > 0)
    win_rate = (wins / len(trades_log) * 100) if trades_log else 0

    return {
        'total_ret': round(total_ret, 1), 'cagr': round(cagr, 1),
        'sharpe': round(sharpe, 2), 'sortino': round(sortino, 2),
        'mdd': round(mdd, 1), 'calmar': round(calmar, 2),
        'win_rate': round(win_rate, 1), 'n_trades': len(trades_log),
        'years': round(years, 1), 'equity_curve': equity_curve,
        'trades': trades_log, 'regime_history': regime_history,
        'fees_paid': round(port.fees_paid, 4),
        'slippage_paid': round(port.slippage_paid, 4),
        'turnover': round(port.turnover, 2),
    }


def run_all_strategies(start_date: str = '2018-01-01', end_date: str = '2026-05-12',
                        capital: float = 100000) -> Dict:
    """Run S1-S4 with standardised infrastructure, only refresh freq differs."""
    results = {}
    configs = [
        ('S1: Frozen Universe', 0),
        ('S2: Annual (12M)', 12),
        ('S3: Semi-Annual (6M)', 6),
        ('S4: Quarterly (3M)', 3),
    ]
    for name, freq in configs:
        r = run_backtest(start_date, end_date, capital, universe_refresh_months=freq)
        results[name] = r
    return results


def run_benchmarks(start_date: str = '2018-01-01', end_date: str = '2026-05-12',
                   capital: float = 100000) -> Dict:
    """Benchmark suite: QQQ, SMH, EW AI Basket."""
    results = {}
    sd, ed = pd.Timestamp(start_date), pd.Timestamp(end_date)

    for bench_ticker in ['QQQ', 'SMH']:
        df = _load_parquet(bench_ticker)
        if df is None or 'close' not in df.columns:
            continue
        close = df['close']
        sp = close.asof(sd)
        ep = close.asof(ed)
        if pd.isna(sp): sp = float(close.iloc[0])
        if pd.isna(ep): ep = float(close.iloc[-1])
        if sp <= 0 or ep <= 0:
            continue
        ret = (ep / sp - 1) * 100
        years = max((ed - sd).days / 365.25, 0.5)
        cagr = ((ep / sp) ** (1 / years) - 1) * 100
        eq = [{'date': df.index[0], 'equity': capital},
              {'date': df.index[-1], 'equity': capital * (ep / sp)}]
        results[f'{bench_ticker} B&H'] = {'total_ret': round(ret, 1), 'cagr': round(cagr, 1),
                                          'sharpe': 0, 'mdd': 0, 'equity_curve': eq}

    return results
