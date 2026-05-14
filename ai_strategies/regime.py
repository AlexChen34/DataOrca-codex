"""P1-4 / Section 4: Multi-Factor Regime Filter.

Two versions:
  1. compute_regime() — 5-factor weighted (for AI Thematic tab)
  2. compute_regime_4f() — 4-factor equal-weighted (for Scoring Lab per Section 4)
"""

import numpy as np
import pandas as pd
from pathlib import Path

_DATA_DIR = Path(__file__).parent.parent / 'data'


def _load_series(ticker: str, column: str = 'close') -> pd.Series:
    fpath = _DATA_DIR / f'{ticker}.parquet'
    if not fpath.exists():
        return None
    df = pd.read_parquet(fpath)
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')
    return df.get(column) if column in df.columns else None


def _above_ma(series: pd.Series, dt: pd.Timestamp, window: int = 200) -> bool:
    """Check if price > N-day MA at given date."""
    if series is None:
        return True  # default to allow if no data
    px = series.asof(dt)
    ma = series.rolling(window).mean().asof(dt)
    if pd.isna(px) or pd.isna(ma):
        return True
    return px > ma


def credit_spread_healthy(dt: pd.Timestamp) -> bool:
    """P1-4: HYG/TLT ratio as credit spread proxy.
    HYG > TLT 200-day ratio → credit healthy."""
    hyg = _load_series('HYG', 'close')
    tlt = _load_series('TLT', 'close')
    if hyg is None or tlt is None:
        return True
    hyg_px = hyg.asof(dt)
    tlt_px = tlt.asof(dt)
    if pd.isna(hyg_px) or pd.isna(tlt_px) or tlt_px <= 0:
        return True
    ratio = hyg_px / tlt_px
    ratio_ma = (hyg / tlt).rolling(200).mean().asof(dt)
    if pd.isna(ratio_ma):
        return True
    return ratio > ratio_ma


def vix_below_threshold(dt: pd.Timestamp, threshold: float = 25.0) -> bool:
    """P1-4: VIX below threshold."""
    vix = _load_series('VIX', 'close')
    if vix is None:
        return True
    vix_val = vix.asof(dt)
    if pd.isna(vix_val):
        return True
    return vix_val < threshold


def soxx_qqq_relative_strength(dt: pd.Timestamp) -> bool:
    """P1-4: SOXX outperforming QQQ (20-day relative)."""
    # Use SMH as SOXX proxy since SOXX data may not be available
    smh = _load_series('SMH', 'close')
    qqq = _load_series('QQQ', 'close')
    if smh is None:
        return _above_ma(qqq, dt, 50)  # Fallback
    if qqq is None:
        return True
    smh_px = smh.asof(dt)
    qqq_px = qqq.asof(dt)
    if pd.isna(smh_px) or pd.isna(qqq_px) or qqq_px <= 0:
        return True
    ratio = smh_px / qqq_px
    ratio_ma = (smh / qqq).rolling(50).mean().asof(dt)
    if pd.isna(ratio_ma):
        return True
    return ratio > ratio_ma


def compute_regime(dt: pd.Timestamp) -> dict:
    """
    P1-4: Multi-factor regime assessment.
    Returns dict with score, state, target_exposure, and component signals.
    """
    signals = {
        "qqq_above_200ma": _above_ma(_load_series('QQQ'), dt, 200),
        "spy_above_200ma": _above_ma(_load_series('SPY'), dt, 200),
        "credit_healthy": credit_spread_healthy(dt),
        "vix_below_25": vix_below_threshold(dt, 25.0),
        "soxx_outperforming": soxx_qqq_relative_strength(dt),
    }

    weights = {"qqq_above_200ma": 0.25, "spy_above_200ma": 0.25,
               "credit_healthy": 0.20, "vix_below_25": 0.15,
               "soxx_outperforming": 0.15}

    score = sum(weights[k] for k, v in signals.items() if v)

    if score >= 0.70:
        state = "risk_on"
        target_exposure = 1.0
    elif score >= 0.40:
        state = "reduced"
        target_exposure = 0.5
    else:
        state = "risk_off"
        target_exposure = 0.0  # Can be overridden to 0.20

    return {
        "date": str(dt)[:10],
        "regime_score": round(score * 100),
        "state": state,
        "target_exposure": target_exposure,
        "signals": signals,
    }


# ── Section 4: 4-Factor Equal-Weighted Regime ─────────────────

def compute_regime_4f(dt: pd.Timestamp) -> dict:
    """
    Section 4: SPY>200SMA (25%) + QQQ>200SMA (25%) + HYG/TLT>100SMA (25%) + VIX<25 (25%).
    Equal-weighted. Returns dict with score (0-100) and state.
    """
    spy = _load_series('SPY')
    qqq = _load_series('QQQ')
    hyg = _load_series('HYG')
    tlt = _load_series('TLT')
    vix = _load_series('VIX')

    signals = {
        "spy_above_200ma": _above_ma(spy, dt, 200),
        "qqq_above_200ma": _above_ma(qqq, dt, 200),
        "credit_healthy": False,
        "vix_below_25": False,
    }

    # HYG/TLT ratio > 100SMA
    if hyg is not None and tlt is not None:
        hyg_px = hyg.asof(dt); tlt_px = tlt.asof(dt)
        if not pd.isna(hyg_px) and not pd.isna(tlt_px) and tlt_px > 0:
            ratio = hyg_px / tlt_px
            ratio_ma = (hyg / tlt).rolling(100).mean().asof(dt)
            if not pd.isna(ratio_ma):
                signals["credit_healthy"] = ratio > ratio_ma

    # VIX < 25
    if vix is not None:
        v = vix.asof(dt)
        if not pd.isna(v):
            signals["vix_below_25"] = v < 25

    score = sum(1 for v in signals.values() if v) / 4.0

    if score >= 0.75:
        state = "FULL_RISK_ON"
        target_exposure = 1.0
    elif score >= 0.50:
        state = "MODERATE_RISK"
        target_exposure = 0.7
    elif score >= 0.25:
        state = "DEFENSIVE"
        target_exposure = 0.4
    else:
        state = "RISK_OFF"
        target_exposure = 0.0

    return {
        "date": str(dt)[:10],
        "regime_score": round(score * 100),
        "state": state,
        "target_exposure": target_exposure,
        "signals": signals,
    }
