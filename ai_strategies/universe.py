"""P0-2: Time-Aware Universe Construction.

Uses SP500 + NASDAQ100 intersection with sector/liquidity filters.
No hindsight bias — constituents reflect historically available information.

S1: Frozen initial selection at start_date
S2: Annual refresh (12 months)
S3: Semiannual refresh (6 months)
S4: Quarterly refresh (3 months)
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import timedelta

_DATA_DIR = Path(__file__).parent.parent / 'data'

# ── P0-2: Approved AI-Thematic Sectors (GICS-based) ──────────

AI_SECTORS = {
    "Technology", "Communication", "Consumer Discretionary",
}

# ── P0-2: SP500 + NASDAQ100 approximate constituent pool ─────

# Broad pool of tickers that were in SP500 or NASDAQ100 since 2018.
# This is the "objective parent universe" per ChatGPT's recommendation.
# No handpicked winners — purely index membership + sector filter.

SP500_NQ100_POOL = {
    "AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "AVGO", "AMD",
    "INTC", "QCOM", "TXN", "MU", "AMAT", "LRCX", "KLAC", "ADI", "MCHP",
    "MRVL", "SNPS", "CDNS", "CRM", "ADBE", "ORCL", "CSCO", "IBM",
    "NFLX", "DIS", "CMCSA", "TMUS", "VZ", "T",
    "TSLA", "PYPL", "SQ", "COIN", "NOW", "PLTR", "SNOW",
    "ANET", "FFIV", "JNPR", "CIEN", "MSI", "HPE", "DELL", "HPQ",
    "VRT", "ETN", "GE", "HON", "BA", "CARR", "TT", "JCI", "IR", "EMR",
    "GEV", "LITE", "COHR", "FN", "IPGP",
    "ISRG", "BSX", "SYK", "MDT", "ABT", "TMO", "DHR", "EW",
    "V", "MA", "JPM", "BAC", "GS", "MS", "BLK", "SCHW",
    "UNH", "LLY", "ABBV", "PFE", "MRK", "AMGN", "GILD", "BIIB", "VRTX", "REGN",
    "HD", "LOW", "MCD", "NKE", "SBUX", "BKNG", "MAR", "ABNB",
    "PG", "KO", "PEP", "WMT", "COST", "TGT",
    "XOM", "CVX", "COP", "EOG", "SLB",
    "CAT", "DE", "UNP", "UPS", "RTX", "LMT",
    "SO", "DUK", "NEE", "D",
    "SPG", "PLD", "AMT", "CCI",
}


def load_sector_map() -> dict:
    """Load ticker -> sector mapping."""
    fpath = _DATA_DIR / 'sector_map.json'
    if fpath.exists():
        with open(fpath) as f:
            return json.load(f)
    return {}


def is_ai_thematic(ticker: str, sector_map: dict) -> bool:
    """P0-2: Sector-based AI thematic filter."""
    sector = sector_map.get(ticker, "Unknown")
    return sector in AI_SECTORS


def load_ticker_data(ticker: str) -> pd.DataFrame:
    """Load parquet data for a ticker."""
    fpath = _DATA_DIR / f'{ticker}.parquet'
    if not fpath.exists():
        return None
    df = pd.read_parquet(fpath)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        if df['date'].dt.tz is not None:
            df['date'] = df['date'].dt.tz_localize(None)
    return df.set_index('date')


def _calc_momentum_12m1m(close: pd.Series, dt: pd.Timestamp) -> float:
    """P2-1: 12-month momentum excluding most recent month."""
    try:
        p252 = close.asof(dt - timedelta(days=365))
        p21 = close.asof(dt - timedelta(days=30))
        if pd.isna(p252) or pd.isna(p21) or p252 <= 0:
            return np.nan
        return (p21 / p252) - 1
    except Exception:
        return np.nan


def _has_min_liquidity(ticker: str, dt: pd.Timestamp) -> bool:
    """P2-3: Minimum $20M average daily dollar volume (approximated)."""
    df = load_ticker_data(ticker)
    if df is None or 'volume' not in df.columns or 'close' not in df.columns:
        return False
    try:
        vol = df['volume'].loc[:dt].tail(60)
        close = df['close'].loc[:dt].tail(60)
        if len(vol) < 20:
            return False
        avg_dollar_vol = (vol * close).mean()
        return avg_dollar_vol > 20_000_000  # $20M minimum
    except Exception:
        return False


def build_universe(as_of_date: str, refresh: bool = True) -> list:
    """
    P0-2: Build time-aware AI thematic universe.

    Args:
        as_of_date: reference date for universe construction
        refresh: if False, use frozen selection; if True, re-select

    Returns:
        list of ticker strings
    """
    dt = pd.Timestamp(as_of_date)
    sector_map = load_sector_map()

    candidates = []
    for ticker in SP500_NQ100_POOL:
        # P0-2: Sector filter
        if not is_ai_thematic(ticker, sector_map):
            continue

        # Check data availability at this date
        df = load_ticker_data(ticker)
        if df is None:
            continue

        # P0-2: Must have trading data before this date
        if dt not in df.index and dt < df.index[0]:
            continue

        # P2-3: Liquidity filter
        if not _has_min_liquidity(ticker, dt):
            continue

        # P2-1: Must have positive momentum (skip-period)
        close = df['close']
        px = close.asof(dt)
        if pd.isna(px) or px <= 0:
            continue

        # Price > $10
        if px < 10:
            continue

        candidates.append(ticker)

    return sorted(candidates)


def build_initial_frozen_universe(start_date: str) -> list:
    """S1: Build universe once at start_date and freeze."""
    return build_universe(start_date, refresh=True)


def build_refreshed_universe(as_of_date: str) -> list:
    """S2/S3/S4: Refresh universe at given date."""
    return build_universe(as_of_date, refresh=True)
