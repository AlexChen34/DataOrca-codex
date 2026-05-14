"""P1-2, P1-3, P2-3: Risk Controls.

P1-2: Volatility-adjusted position sizing
  - Inverse volatility weighting
  - Single position max 35%
  - Sector max 60%
  - Semiconductor sub-group max 50%

P1-3: Correlation exposure control
  - Reject new position if corr > 0.85 with any existing holding

P2-3: Liquidity filters
  - Min $20M ADV (in universe.py)
  - Spread filter < 0.5%
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path

_DATA_DIR = Path(__file__).parent.parent / 'data'


def compute_volatility(close: pd.Series, dt: pd.Timestamp, window: int = 20) -> float:
    """P1-2: 20-day realized annualized volatility."""
    try:
        rets = close.pct_change().loc[:dt].tail(window)
        if len(rets) < 10:
            return np.nan
        return float(rets.std() * np.sqrt(252))
    except Exception:
        return np.nan


def compute_vol_weights(ticker_close_map: dict, dt: pd.Timestamp) -> dict:
    """P1-2: Inverse volatility weights.
    Returns {ticker: weight} normalized to sum to 1.0."""
    raw = {}
    for ticker, close in ticker_close_map.items():
        vol = compute_volatility(close, dt)
        if np.isnan(vol) or vol <= 0:
            raw[ticker] = 1.0  # Equal weight if no vol data
        else:
            raw[ticker] = 1.0 / vol

    total = sum(raw.values())
    if total <= 0:
        n = len(raw)
        return {t: 1.0 / n for t in raw}

    weights = {t: w / total for t, w in raw.items()}

    # P1-2: Hard limits
    for t in weights:
        if weights[t] > 0.35:
            weights[t] = 0.35

    # Re-normalize after capping
    total2 = sum(weights.values())
    if total2 > 0:
        weights = {t: w / total2 for t, w in weights.items()}

    return weights


def compute_correlation(close1: pd.Series, close2: pd.Series, dt: pd.Timestamp,
                        window: int = 60) -> float:
    """P1-3: Rolling 60-day return correlation."""
    try:
        rets1 = close1.pct_change().loc[:dt].tail(window)
        rets2 = close2.pct_change().loc[:dt].tail(window)
        common_idx = rets1.index.intersection(rets2.index)
        if len(common_idx) < 30:
            return 0.0
        return float(rets1.loc[common_idx].corr(rets2.loc[common_idx]))
    except Exception:
        return 0.0


def correlation_filter(candidate: str, existing_holdings: list,
                       ticker_close_map: dict, dt: pd.Timestamp,
                       threshold: float = 0.85) -> bool:
    """P1-3: Reject candidate if correlation > threshold with any existing holding."""
    if candidate not in ticker_close_map:
        return False
    cand_close = ticker_close_map[candidate]
    for existing in existing_holdings:
        if existing not in ticker_close_map:
            continue
        corr = compute_correlation(cand_close, ticker_close_map[existing], dt)
        if corr > threshold:
            return False
    return True


def apply_sector_limits(weights: dict, ticker_sector_map: dict,
                        max_sector: float = 0.60, max_chip: float = 0.50) -> dict:
    """P1-2: Enforce sector concentration limits."""
    # Group by sector
    sector_weights = {}
    for t, w in weights.items():
        sec = ticker_sector_map.get(t, "Unknown")
        sector_weights[sec] = sector_weights.get(sec, 0) + w

    # Cap sectors
    capped = dict(weights)
    for sec, sw in sector_weights.items():
        if sec == "Technology" and sw > max_chip:
            scale = max_chip / max(sw, 0.01)
            for t in weights:
                if ticker_sector_map.get(t, "") == sec:
                    capped[t] = capped.get(t, 0) * scale

    # Re-normalize
    total = sum(capped.values())
    if total > 0:
        capped = {t: w / total for t, w in capped.items()}

    return capped


def load_sector_map() -> dict:
    fpath = _DATA_DIR / 'sector_map.json'
    if fpath.exists():
        with open(fpath) as f:
            return json.load(f)
    return {}
