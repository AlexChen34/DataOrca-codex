"""P2-1: Skip-Period Momentum Signals.

12-month return excluding most recent 1 month.
This is the institutional standard — avoids short-term reversal and earnings chase.
"""

import numpy as np
import pandas as pd
from datetime import timedelta


def momentum_12m1m(close: pd.Series, dt: pd.Timestamp) -> float:
    """12-month return excluding most recent 1 month.
    Returns NaN if insufficient history.
    """
    try:
        p252 = close.asof(dt - timedelta(days=365))
        p21 = close.asof(dt - timedelta(days=30))
        if pd.isna(p252) or pd.isna(p21) or p252 <= 0:
            return np.nan
        return (p21 / p252) - 1
    except Exception:
        return np.nan


def rank_stocks(ticker_close_map: dict, dt: pd.Timestamp) -> list:
    """Rank tickers by 12-1 momentum at given date.
    Returns sorted list of (ticker, score, px).
    Filters: momentum > 0, price > 50SMA.
    """
    scores = []
    for ticker, close in ticker_close_map.items():
        mom = momentum_12m1m(close, dt)
        if np.isnan(mom) or mom <= 0:
            continue
        px = float(close.asof(dt))
        if pd.isna(px) or px <= 0:
            continue
        ma50 = close.rolling(50).mean().asof(dt)
        if pd.isna(ma50) or px <= ma50:
            continue
        scores.append((ticker, mom, px))
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores


def sector_median_rs(universe: dict, sector_map: dict, dt: pd.Timestamp) -> dict:
    """Compute relative strength vs sector median.
    Returns {ticker: rs_score}."""
    # Group by sector
    by_sector = {}
    for ticker, close in universe.items():
        sec = sector_map.get(ticker, "Unknown")
        if sec not in by_sector:
            by_sector[sec] = {}
        mom = momentum_12m1m(close, dt)
        if not np.isnan(mom):
            by_sector[sec][ticker] = mom

    rs = {}
    for sec, tickers in by_sector.items():
        if len(tickers) < 2:
            for t, m in tickers.items():
                rs[t] = 0.0
            continue
        vals = list(tickers.values())
        median = np.median(vals)
        for t, m in tickers.items():
            rs[t] = m - median

    return rs
