import math

import numpy as np
import pandas as pd

from core.models import PortfolioPlan
from market_data.cache import load_many
from market_data.scoring import rank_universe


def build_portfolio_plan(frames: dict[str, pd.DataFrame], max_weight: float = 0.15, top_n: int = 8) -> PortfolioPlan:
    ranked = rank_universe(frames)
    if ranked.empty:
        return PortfolioPlan("-", [], {}, {}, [], {"max_weight": max_weight, "top_n": top_n}, "score_weighted", ["No ranked assets"])

    selected = ranked.head(top_n).copy()
    raw = selected["score"].clip(lower=1)
    weights = raw / raw.sum()
    weights = weights.clip(upper=max_weight)
    weights = weights / weights.sum()
    target = dict(zip(selected["ticker"], weights.round(4)))
    risk = _portfolio_risk(frames, list(target), target)
    orders = [{"ticker": t, "target_weight": w, "action": "Set target"} for t, w in target.items()]
    warnings = []
    if max(target.values(), default=0) >= max_weight:
        warnings.append("At least one target is capped by max weight")
    return PortfolioPlan(
        as_of=str(selected["as_of"].iloc[0]),
        tickers=list(target),
        target_weights=target,
        expected_risk=risk,
        rebalance_orders=orders,
        constraints={"max_weight": max_weight, "top_n": top_n, "long_only": True},
        optimizer="score_weighted_capped",
        warnings=warnings,
    )


def rebalance_table(target_weights: dict[str, float], current_weights: dict[str, float], portfolio_value: float) -> pd.DataFrame:
    tickers = sorted(set(target_weights) | set(current_weights))
    rows = []
    for ticker in tickers:
        current = float(current_weights.get(ticker, 0))
        target = float(target_weights.get(ticker, 0))
        delta = target - current
        rows.append({
            "Ticker": ticker,
            "Current Weight": round(current, 4),
            "Target Weight": round(target, 4),
            "Delta Weight": round(delta, 4),
            "Dollar Delta": round(delta * portfolio_value, 2),
            "Action": "Buy" if delta > 0.005 else "Sell" if delta < -0.005 else "Hold",
        })
    return pd.DataFrame(rows)


def build_watchlist_portfolio(
    screener: pd.DataFrame,
    max_weight: float = 0.18,
    top_n: int = 8,
    min_confidence: float = 70,
) -> PortfolioPlan:
    if screener.empty:
        return PortfolioPlan("-", [], {}, {}, [], {"max_weight": max_weight, "top_n": top_n}, "watchlist_quality_weighted", ["No screener results"])

    eligible = _eligible_candidates(screener, min_confidence).head(top_n).copy()
    if eligible.empty:
        return PortfolioPlan("-", [], {}, {}, [], {"max_weight": max_weight, "top_n": top_n}, "watchlist_quality_weighted", ["No eligible gated candidates"])

    frames = load_many(eligible["ticker"].tolist())
    eligible["volatility_penalty"] = eligible["ticker"].map(lambda ticker: _recent_volatility(frames.get(ticker, pd.DataFrame())))
    raw = (
        eligible["composite_score"].astype(float)
        * (eligible["confidence_score"].astype(float) / 100)
        * eligible["decision_gate"].map(_gate_multiplier)
        / eligible["volatility_penalty"].clip(lower=0.25)
    )
    effective_max = max(max_weight, 1 / max(len(raw), 1))
    weights = _cap_and_normalize(raw, effective_max)
    target = dict(zip(eligible["ticker"], weights.round(4)))
    risk = _portfolio_risk(frames, list(target), target)
    orders = _watchlist_orders(eligible, target)
    warnings = _watchlist_warnings(eligible, target, max_weight, effective_max, risk)
    return PortfolioPlan(
        as_of=str(eligible["as_of"].iloc[0]) if "as_of" in eligible else "-",
        tickers=list(target),
        target_weights=target,
        expected_risk=risk,
        rebalance_orders=orders,
        constraints={"max_weight": max_weight, "effective_max_weight": effective_max, "top_n": top_n, "min_confidence": min_confidence, "long_only": True},
        optimizer="watchlist_quality_vol_adjusted",
        warnings=warnings,
    )


def portfolio_plan_table(plan: PortfolioPlan, screener: pd.DataFrame) -> pd.DataFrame:
    if not plan.target_weights:
        return pd.DataFrame()
    rows = []
    lookup = screener.set_index("ticker").to_dict("index") if not screener.empty and "ticker" in screener else {}
    for ticker, weight in plan.target_weights.items():
        row = lookup.get(ticker, {})
        rows.append({
            "Ticker": ticker,
            "Target Weight": weight,
            "Composite": row.get("composite_score"),
            "Confidence": row.get("confidence_score"),
            "Gate": row.get("decision_gate"),
            "Quality Flags": row.get("quality_flags", ""),
        })
    return pd.DataFrame(rows)


def _portfolio_risk(frames: dict[str, pd.DataFrame], tickers: list[str], weights: dict[str, float]) -> dict[str, float]:
    returns = []
    for ticker in tickers:
        df = frames.get(ticker, pd.DataFrame())
        if df.empty:
            continue
        r = df.set_index("date")["close"].pct_change().rename(ticker)
        returns.append(r)
    if not returns:
        return {"annual_volatility": 0.0, "diversification": 0.0}
    matrix = pd.concat(returns, axis=1).dropna().tail(252)
    if matrix.empty:
        return {"annual_volatility": 0.0, "diversification": 0.0}
    w = np.array([weights.get(t, 0) for t in matrix.columns])
    cov = matrix.cov().values * 252
    vol = float(math.sqrt(max(w.T @ cov @ w, 0)))
    diversification = 1 - max(weights.values(), default=1)
    avg_corr = float(matrix.corr().where(~np.eye(len(matrix.columns), dtype=bool)).stack().mean()) if len(matrix.columns) > 1 else 1.0
    return {
        "annual_volatility": round(vol * 100, 2),
        "diversification": round(diversification * 100, 2),
        "avg_correlation": round(avg_corr, 2),
    }


def _eligible_candidates(screener: pd.DataFrame, min_confidence: float) -> pd.DataFrame:
    allowed = {"ACTIONABLE_WATCHLIST", "WATCHLIST"}
    df = screener[screener["decision_gate"].isin(allowed)].copy()
    df = df[df["confidence_score"].astype(float) >= min_confidence]
    return df.sort_values(["decision_gate", "composite_score", "confidence_score"], ascending=[True, False, False])


def _gate_multiplier(gate: str) -> float:
    return 1.15 if gate == "ACTIONABLE_WATCHLIST" else 0.85


def _recent_volatility(df: pd.DataFrame) -> float:
    if df.empty or len(df) < 60:
        return 1.0
    vol = float(df["close"].pct_change().tail(60).std() * np.sqrt(252))
    return max(0.15, min(1.25, vol))


def _cap_and_normalize(raw: pd.Series, max_weight: float) -> pd.Series:
    weights = raw / raw.sum()
    for _ in range(5):
        weights = weights.clip(upper=max_weight)
        weights = weights / weights.sum()
    return weights


def _watchlist_orders(eligible: pd.DataFrame, target: dict[str, float]) -> list[dict]:
    rows = []
    for _, row in eligible.iterrows():
        ticker = row["ticker"]
        if ticker not in target:
            continue
        rows.append({
            "ticker": ticker,
            "target_weight": target[ticker],
            "gate": row.get("decision_gate", ""),
            "confidence": row.get("confidence_score", 0),
            "action": "Set target from gated watchlist",
        })
    return rows


def _watchlist_warnings(eligible: pd.DataFrame, target: dict[str, float], max_weight: float, effective_max: float, risk: dict[str, float]) -> list[str]:
    warnings = []
    if effective_max > max_weight:
        warnings.append("Max weight increased because selected holdings are too few")
    if max(target.values(), default=0) >= effective_max:
        warnings.append("At least one target is capped by max weight")
    if risk.get("annual_volatility", 0) > 35:
        warnings.append("Portfolio volatility is high")
    if (eligible["decision_gate"] == "WATCHLIST").any():
        warnings.append("Some holdings are WATCHLIST, not ACTIONABLE_WATCHLIST")
    return warnings
