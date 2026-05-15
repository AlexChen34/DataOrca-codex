import pandas as pd

from core.models import MultiFactorScore
from market_data.cache import available_tickers, load_many
from market_data.diagnostics import candidate_diagnostics
from market_data.fundamentals import cached_snapshot, get_fundamental_snapshot, score_fundamental_snapshot
from market_data.providers.social import cached_social_heat, get_social_heat
from market_data.scoring import score_stock


DEFAULT_WEIGHTS = {
    "technical_score": 0.35,
    "valuation_score": 0.12,
    "fundamentals_score": 0.14,
    "earnings_score": 0.09,
    "news_score": 0.08,
    "volume_pressure_score": 0.10,
    "institutional_flow_score": 0.05,
    "social_heat_score": 0.07,
}


def run_market_screener(
    tickers: list[str] | None = None,
    enrich_top_n: int = 0,
    enrich_social_top_n: int = 0,
    min_composite: float = 0,
    weights: dict[str, float] | None = None,
) -> pd.DataFrame:
    universe = tickers or available_tickers()
    frames = load_many(universe)
    base_rows = []
    for ticker, df in frames.items():
        base = score_stock(ticker, df)
        if base is None:
            continue
        base_rows.append((ticker, df, base))

    base_rows.sort(key=lambda item: item[2].score, reverse=True)
    enrich_set = {ticker for ticker, _, _ in base_rows[:max(enrich_top_n, 0)]}
    social_set = {ticker for ticker, _, _ in base_rows[:max(enrich_social_top_n, 0)]}
    rows = []
    for ticker, df, base in base_rows:
        snapshot = get_fundamental_snapshot(ticker) if ticker in enrich_set else cached_snapshot(ticker)
        factor_scores = score_fundamental_snapshot(snapshot)
        social = get_social_heat(ticker) if ticker in social_set else cached_social_heat(ticker)
        volume_score = _volume_pressure_score(df)
        institutional_score = _institutional_flow_score(snapshot, volume_score)
        composite = _composite_score(
            base.score,
            factor_scores,
            volume_score,
            institutional_score,
            float(social["score"]),
            weights or DEFAULT_WEIGHTS,
        )
        if composite < min_composite:
            continue
        thesis = _thesis(base.trend, factor_scores["data_status"], social["status"], composite)
        diagnostics = candidate_diagnostics(df, base, snapshot, factor_scores, social, composite)
        warnings = list(base.warnings)
        if snapshot and snapshot.warnings:
            warnings.extend(snapshot.warnings[:2])
        rows.append(MultiFactorScore(
            ticker=ticker,
            as_of=base.as_of,
            composite_score=round(composite, 1),
            technical_score=round(base.score, 1),
            valuation_score=round(float(factor_scores["valuation_score"]), 1),
            fundamentals_score=round(float(factor_scores["fundamentals_score"]), 1),
            earnings_score=round(float(factor_scores["earnings_score"]), 1),
            news_score=round(float(factor_scores["news_score"]), 1),
            volume_pressure_score=round(volume_score, 1),
            institutional_flow_score=round(institutional_score, 1),
            social_heat_score=round(float(social["score"]), 1),
            price=base.price,
            trend=base.trend,
            data_status=str(factor_scores["data_status"]),
            confidence_score=float(diagnostics["confidence_score"]),
            decision_gate=str(diagnostics["decision_gate"]),
            missing_factors=str(diagnostics["missing_factors"]),
            quality_flags=str(diagnostics["quality_flags"]),
            thesis=thesis,
            warnings=warnings,
        ).__dict__)

    if not rows:
        return pd.DataFrame()
    result = pd.DataFrame(rows).sort_values(["composite_score", "technical_score"], ascending=False).reset_index(drop=True)
    result.insert(0, "rank", range(1, len(result) + 1))
    return result


def _volume_pressure_score(df: pd.DataFrame) -> float:
    if df.empty or len(df) < 30:
        return 50.0
    last = df.iloc[-1]
    vol20 = df["volume"].rolling(20).mean().iloc[-1]
    if not vol20 or pd.isna(vol20):
        return 50.0
    volume_ratio = float(last["volume"] / vol20)
    price_return = float(df["close"].pct_change(5).iloc[-1])
    score = 50 + min(25, max(-10, (volume_ratio - 1) * 20)) + min(25, max(-20, price_return * 250))
    return max(0, min(100, score))


def _institutional_flow_score(snapshot, volume_score: float) -> float:
    if snapshot is None or snapshot.institutional_ownership is None:
        return 50.0
    ownership = float(snapshot.institutional_ownership)
    if ownership <= 1:
        ownership *= 100
    ownership_score = max(35.0, min(75.0, 40.0 + ownership * 0.35))
    return round((ownership_score * 0.65) + (volume_score * 0.35), 1)


def _composite_score(
    technical: float,
    factor_scores: dict,
    volume_score: float,
    institutional_score: float,
    social_score: float,
    weights: dict[str, float],
) -> float:
    values = {
        "technical_score": technical,
        "valuation_score": float(factor_scores["valuation_score"]),
        "fundamentals_score": float(factor_scores["fundamentals_score"]),
        "earnings_score": float(factor_scores["earnings_score"]),
        "news_score": float(factor_scores["news_score"]),
        "volume_pressure_score": volume_score,
        "institutional_flow_score": institutional_score,
        "social_heat_score": social_score,
    }
    total_weight = sum(weights.values()) or 1
    return sum(values[k] * weights.get(k, 0) for k in values) / total_weight


def _thesis(trend: str, data_status: str, social_status: str, composite: float) -> str:
    if composite >= 75:
        return f"{trend} technical profile with strong multi-factor confirmation."
    if composite >= 60:
        return f"{trend} setup with enough evidence for watchlist or small sizing."
    if social_status == "social_not_loaded":
        return "Technical candidate; load external and social snapshots before allocating capital."
    if data_status == "technical_only":
        return "Technical-only candidate; load external snapshot before allocating capital."
    return "Mixed evidence; wait for stronger confirmation."
