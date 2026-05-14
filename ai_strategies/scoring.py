"""Sections 5-7: Multi-Factor Ranking Engine + Hierarchical Theme Ranking.

Composite score:
    final = 0.35*mom + 0.20*rs + 0.15*earnings + 0.15*ai_exp + 0.10*flow + 0.05*vol_qual

All scores are percentile-ranked (0-1) within the full universe, then ranked
hierarchically within themes.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import timedelta

_DATA_DIR = Path(__file__).parent.parent / 'data'

# ── Helpers ──────────────────────────────────────────────────

def _percentile_rank(values: List[float]) -> List[float]:
    """Convert raw values to 0-1 percentile ranks. Higher raw = higher score."""
    if len(values) < 2:
        return [0.5] * len(values)
    arr = np.array(values)
    ranks = np.argsort(np.argsort(arr)).astype(float)  # 0 = lowest
    ranks = ranks / max(len(arr) - 1, 1)  # 0-1
    return list(ranks)


def _load_close(ticker: str) -> pd.Series:
    """Load close price series for a ticker."""
    fpath = _DATA_DIR / f'{ticker}.parquet'
    if not fpath.exists():
        return None
    df = pd.read_parquet(fpath)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
    return df.get('close') if 'close' in df.columns else None


# ── Factor 1: Momentum Score (35%) ────────────────────────────

def momentum_12m1m(close: pd.Series, dt: pd.Timestamp) -> float:
    """Section 6.1: 12-month momentum excluding most recent month."""
    try:
        p252 = close.asof(dt - timedelta(days=365))
        p21 = close.asof(dt - timedelta(days=30))
        if pd.isna(p252) or pd.isna(p21) or p252 <= 0:
            return np.nan
        return (p21 / p252) - 1
    except Exception:
        return np.nan


def factor_momentum(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> Dict[str, float]:
    """Compute momentum factor for all tickers."""
    raw = {}
    for ticker, close in ticker_close.items():
        mom = momentum_12m1m(close, dt)
        if not np.isnan(mom):
            raw[ticker] = mom
    ranks = _percentile_rank(list(raw.values()))
    return {t: ranks[i] for i, t in enumerate(raw.keys())}


# ── Factor 2: Relative Strength Score (20%) ────────────────────

def factor_relative_strength(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> Dict[str, float]:
    """Section 6.2: Relative strength vs 3-month theme average."""
    raw = {}
    for ticker, close in ticker_close.items():
        p3m = close.asof(dt - timedelta(days=90))
        p0 = close.asof(dt)
        if pd.isna(p3m) or pd.isna(p0) or p3m <= 0:
            continue
        rs_3m = (p0 / p3m) - 1
        raw[ticker] = rs_3m

    if not raw:
        return {}

    # Theme-relative: subtract cross-sectional median
    all_vals = list(raw.values())
    median = np.median(all_vals)
    theme_adj = {t: v - median for t, v in raw.items()}

    ranks = _percentile_rank(list(theme_adj.values()))
    return {t: ranks[i] for i, t in enumerate(theme_adj.keys())}


# ── Factor 3: Earnings Revision Score (15%) ────────────────────

def factor_earnings(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> Dict[str, float]:
    """Section 6.3: Revenue growth proxy (y/y revenue growth approximation)."""
    raw = {}
    for ticker, close in ticker_close.items():
        # Proxy: 4-quarter return as revenue growth approximation
        p4q = close.asof(dt - timedelta(days=252))
        p0 = close.asof(dt)
        if pd.isna(p4q) or pd.isna(p0) or p4q <= 0:
            continue
        growth = (p0 / p4q) - 1
        raw[ticker] = growth

    if not raw:
        return {}

    ranks = _percentile_rank(list(raw.values()))
    return {t: ranks[i] for i, t in enumerate(raw.keys())}


# ── Factor 4: AI Exposure Score (15%) ─────────────────────────

def factor_ai_exposure(tickers: List[str]) -> Dict[str, float]:
    """Section 6.4: AI exposure score (0.0-1.0, pre-scaled)."""
    from .themes import get_ai_exposure
    return {t: get_ai_exposure(t) for t in tickers}


# ── Factor 5: Institutional Flow Score (10%) ──────────────────

def factor_institutional_flow(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> Dict[str, float]:
    """Section 6.5: close / SMA_50 as institutional accumulation proxy."""
    raw = {}
    for ticker, close in ticker_close.items():
        px = close.asof(dt)
        ma50 = close.rolling(50).mean().asof(dt)
        if pd.isna(px) or pd.isna(ma50) or ma50 <= 0:
            continue
        flow = px / ma50  # >1 means above trend (accumulation)
        raw[ticker] = flow

    if not raw:
        return {}

    ranks = _percentile_rank(list(raw.values()))
    return {t: ranks[i] for i, t in enumerate(raw.keys())}


# ── Factor 6: Volatility Quality Score (5%) ────────────────────

def factor_volatility_quality(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> Dict[str, float]:
    """Section 6.6: Lower ATR/close is better → inverted rank."""
    raw = {}
    for ticker, close in ticker_close.items():
        rets = close.pct_change().dropna()
        if len(rets) < 20:
            continue
        vol20 = rets.tail(20).std() * np.sqrt(252)
        px = close.asof(dt)
        if pd.isna(px) or px <= 0:
            continue
        raw[ticker] = vol20  # Store raw — lower is better

    if not raw:
        return {}

    ranks = _percentile_rank(list(raw.values()))
    # Invert: lower volatility = higher score
    return {t: 1.0 - ranks[i] for i, t in enumerate(raw.keys())}


# ── Composite Score ──────────────────────────────────────────

def compute_composite_scores(ticker_close: Dict[str, pd.Series], dt: pd.Timestamp) -> pd.DataFrame:
    """
    Sections 5-7: Full multi-factor scoring + hierarchical theme ranking.
    Returns DataFrame with all factor scores + final score.
    """
    tickers = list(ticker_close.keys())

    # Compute all 6 factors
    f1 = factor_momentum(ticker_close, dt)
    f2 = factor_relative_strength(ticker_close, dt)
    f3 = factor_earnings(ticker_close, dt)
    f4 = factor_ai_exposure(tickers)
    f5 = factor_institutional_flow(ticker_close, dt)
    f6 = factor_volatility_quality(ticker_close, dt)

    # Assemble
    rows = []
    for t in tickers:
        s1 = f1.get(t, 0.0)
        s2 = f2.get(t, 0.0)
        s3 = f3.get(t, 0.0)
        s4 = f4.get(t, 0.0)
        s5 = f5.get(t, 0.0)
        s6 = f6.get(t, 0.0)

        # Section 5: final composite
        final = (0.35 * s1 + 0.20 * s2 + 0.15 * s3 + 0.15 * s4 +
                 0.10 * s5 + 0.05 * s6)

        rows.append({
            "ticker": t,
            "mom_score": round(s1, 4),
            "rs_score": round(s2, 4),
            "earnings_score": round(s3, 4),
            "ai_exposure_score": round(s4, 4),
            "flow_score": round(s5, 4),
            "vol_quality_score": round(s6, 4),
            "final_score": round(final, 4),
        })

    df = pd.DataFrame(rows).sort_values("final_score", ascending=False).reset_index(drop=True)
    df["rank"] = range(1, len(df) + 1)

    # Section 7: Theme-level rankings
    from .themes import get_ticker_themes
    df["themes"] = df["ticker"].apply(get_ticker_themes)
    df["n_themes"] = df["themes"].apply(len)

    return df


# ── Hierarchical selection (Section 7) ─────────────────────────

def select_candidates(scored: pd.DataFrame, max_positions: int = 15) -> List[str]:
    """
    Section 7: Hierarchical theme-level selection.
    Pick top candidates per theme, respecting max_candidates, then cross-theme.
    """
    from .themes import THEMES

    selected = []
    theme_counts = {k: 0 for k in THEMES}

    for _, row in scored.iterrows():
        ticker = row["ticker"]
        themes = row["themes"]
        if not themes:
            continue

        # Check if any theme still has capacity
        can_add = any(theme_counts.get(t, 0) < THEMES.get(t, {}).get("max_candidates", 1)
                      for t in themes)
        if not can_add:
            continue

        # Add and increment all eligible themes
        selected.append(ticker)
        for t in themes:
            if t in theme_counts:
                theme_counts[t] += 1

        if len(selected) >= max_positions:
            break

    return selected
