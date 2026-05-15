import numpy as np
import pandas as pd

from core.models import StockScore


def score_stock(ticker: str, df: pd.DataFrame) -> StockScore | None:
    if df.empty or len(df) < 220:
        return None
    last = df.dropna(subset=["close"]).iloc[-1]
    mom20 = float(last.get("mom20", 0) or 0)
    vol20 = float(last.get("vol20", 0) or 0)
    rsi = float(last.get("rsi", 50) or 50)
    price = float(last["close"])
    ma50 = float(last.get("ma50", np.nan))
    ma200 = float(last.get("ma200", np.nan))
    above_ma50 = bool(price > ma50) if not np.isnan(ma50) else False
    above_ma200 = bool(price > ma200) if not np.isnan(ma200) else False

    trend_points = (35 if above_ma200 else 0) + (25 if above_ma50 else 0)
    momentum_points = max(0, min(25, mom20 * 250))
    rsi_points = 10 if 40 <= rsi <= 70 else 4 if 30 <= rsi < 40 or 70 < rsi <= 78 else 0
    vol_penalty = min(20, max(0, (vol20 - 0.35) * 40))
    score = max(0, min(100, trend_points + momentum_points + rsi_points - vol_penalty))

    if score >= 75:
        trend = "Leadership"
        thesis = "Trend and momentum are aligned; consider pullback or breakout entries with defined risk."
    elif score >= 55:
        trend = "Constructive"
        thesis = "Setup is usable but needs confirmation from volume, trend, or benchmark relative strength."
    elif score >= 40:
        trend = "Neutral"
        thesis = "Mixed evidence; keep on watchlist instead of adding risk."
    else:
        trend = "Defensive"
        thesis = "Trend quality is weak; capital preservation is preferred."

    warnings = []
    if vol20 > 0.6:
        warnings.append("High realized volatility")
    if rsi > 78:
        warnings.append("RSI extended")
    if not above_ma200:
        warnings.append("Below MA200")

    return StockScore(
        ticker=ticker,
        as_of=str(last["date"])[:10],
        price=price,
        score=round(score, 1),
        trend=trend,
        momentum_20d=round(mom20 * 100, 2),
        volatility_20d=round(vol20 * 100, 2),
        rsi=round(rsi, 1),
        above_ma50=above_ma50,
        above_ma200=above_ma200,
        thesis=thesis,
        warnings=warnings,
    )


def rank_universe(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for ticker, df in frames.items():
        score = score_stock(ticker, df)
        if score is None:
            continue
        rows.append(score.__dict__)
    if not rows:
        return pd.DataFrame()
    ranked = pd.DataFrame(rows).sort_values(["score", "momentum_20d"], ascending=False)
    ranked.insert(0, "rank", range(1, len(ranked) + 1))
    return ranked.reset_index(drop=True)


def market_regime(frames: dict[str, pd.DataFrame]) -> dict:
    qqq = frames.get("QQQ")
    spy = frames.get("SPY")
    checks = []
    for name, df in [("QQQ", qqq), ("SPY", spy)]:
        if df is None or df.empty:
            continue
        last = df.iloc[-1]
        checks.append({
            "ticker": name,
            "above_ma200": bool(last["close"] > last["ma200"]),
            "mom20": float(last.get("mom20", 0) or 0),
        })
    risk_points = sum(1 for c in checks if c["above_ma200"]) + sum(1 for c in checks if c["mom20"] > 0)
    if risk_points >= 4:
        state = "Risk-On"
    elif risk_points == 3:
        state = "Constructive"
    elif risk_points == 2:
        state = "Neutral"
    else:
        state = "Defensive"
    return {"state": state, "checks": checks, "risk_points": risk_points, "max_points": 4}
