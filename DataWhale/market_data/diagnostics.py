from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd


def candidate_diagnostics(
    df: pd.DataFrame,
    base_score,
    snapshot,
    factor_scores: dict[str, Any],
    social: dict[str, Any],
    composite_score: float,
) -> dict[str, Any]:
    flags: list[str] = []
    missing: list[str] = []
    confidence = 35.0

    data_points, data_flags = _price_data_points(df)
    confidence += data_points
    flags.extend(data_flags)

    external_points, external_missing, external_flags = _external_points(snapshot)
    confidence += external_points
    missing.extend(external_missing)
    flags.extend(external_flags)

    social_points, social_missing = _social_points(social)
    confidence += social_points
    missing.extend(social_missing)

    agreement_points, agreement_flags = _factor_agreement_points(base_score, factor_scores, composite_score)
    confidence += agreement_points
    flags.extend(agreement_flags)

    if getattr(base_score, "warnings", None):
        flags.extend(base_score.warnings[:3])
        confidence -= min(12, len(base_score.warnings) * 4)

    confidence = round(max(0.0, min(100.0, confidence)), 1)
    gate = _decision_gate(composite_score, confidence, flags, missing)
    return {
        "confidence_score": confidence,
        "decision_gate": gate,
        "missing_factors": ", ".join(missing) if missing else "none",
        "quality_flags": ", ".join(flags) if flags else "none",
    }


def diagnostic_table(row: pd.Series | dict) -> pd.DataFrame:
    data = dict(row)
    fields = [
        ("Decision Gate", data.get("decision_gate", "-")),
        ("Confidence", data.get("confidence_score", "-")),
        ("Composite", data.get("composite_score", data.get("score", "-"))),
        ("Missing Factors", data.get("missing_factors", "-")),
        ("Quality Flags", data.get("quality_flags", "-")),
        ("Data Status", data.get("data_status", "-")),
    ]
    return pd.DataFrame([{"Check": k, "Value": str(v)} for k, v in fields])


def _price_data_points(df: pd.DataFrame) -> tuple[float, list[str]]:
    flags = []
    if df.empty:
        return 0.0, ["No price history"]
    points = 0.0
    rows = len(df)
    if rows >= 1000:
        points += 12
    elif rows >= 500:
        points += 8
    elif rows >= 220:
        points += 4
    else:
        flags.append("Short price history")

    stale_days = _stale_days(df)
    if stale_days <= 3:
        points += 8
    elif stale_days <= 10:
        points += 4
        flags.append(f"Price data stale {stale_days}d")
    else:
        flags.append(f"Price data stale {stale_days}d")

    avg_dollar_volume = float((df["close"] * df["volume"]).tail(20).mean())
    if avg_dollar_volume >= 50_000_000:
        points += 8
    elif avg_dollar_volume >= 5_000_000:
        points += 5
    else:
        flags.append("Low liquidity")

    if (df["volume"].fillna(0).tail(20) <= 0).any():
        flags.append("Recent zero volume")
    return points, flags


def _external_points(snapshot) -> tuple[float, list[str], list[str]]:
    missing = []
    flags = []
    if snapshot is None:
        return 0.0, ["fundamentals", "valuation", "earnings", "news", "institutional"], []

    fields = {
        "valuation": snapshot.forward_pe,
        "revenue_growth": snapshot.revenue_growth,
        "earnings_growth": snapshot.earnings_growth,
        "profit_margins": snapshot.profit_margins,
        "institutional": snapshot.institutional_ownership,
    }
    present = sum(value is not None for value in fields.values())
    for name, value in fields.items():
        if value is None:
            missing.append(name)
    points = present * 4.0

    if snapshot.headlines:
        points += 5
    else:
        missing.append("news")
    if snapshot.recommendation:
        points += 3
    else:
        missing.append("recommendation")
    if snapshot.warnings:
        flags.extend(snapshot.warnings[:2])
        points -= min(8, len(snapshot.warnings) * 2)
    return max(0.0, points), missing, flags


def _social_points(social: dict[str, Any]) -> tuple[float, list[str]]:
    status = social.get("status", "social_not_loaded")
    if status in {"social_not_loaded", "not_in_social_trends"}:
        return 0.0, ["social_heat"]
    return 7.0, []


def _factor_agreement_points(base_score, factor_scores: dict[str, Any], composite_score: float) -> tuple[float, list[str]]:
    flags = []
    points = 0.0
    technical = float(getattr(base_score, "score", 0) or 0)
    fundamentals = float(factor_scores.get("fundamentals_score", 50))
    valuation = float(factor_scores.get("valuation_score", 50))
    earnings = float(factor_scores.get("earnings_score", 50))

    if technical >= 70 and fundamentals >= 60:
        points += 10
    elif technical >= 70 and fundamentals <= 50:
        flags.append("Technical-led, weak fundamental confirmation")
        points += 3

    if composite_score >= 70:
        points += 5
    if valuation <= 25:
        flags.append("Valuation risk")
        points -= 5
    if earnings < 40:
        flags.append("Earnings pressure")
        points -= 4
    return points, flags


def _decision_gate(composite: float, confidence: float, flags: list[str], missing: list[str]) -> str:
    critical = any("Below MA200" in flag or "stale" in flag.lower() for flag in flags)
    if critical:
        return "RESEARCH_REQUIRED"
    if composite >= 75 and confidence >= 75 and len(missing) <= 2:
        return "ACTIONABLE_WATCHLIST"
    if composite >= 65 and confidence >= 60:
        return "WATCHLIST"
    if composite >= 60:
        return "RESEARCH_REQUIRED"
    return "PASS"


def _stale_days(df: pd.DataFrame) -> int:
    try:
        last_date = pd.to_datetime(df["date"].max()).to_pydatetime()
    except Exception:
        return 9999
    return max((datetime.now() - last_date).days, 0)
