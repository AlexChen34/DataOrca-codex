from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path

import pandas as pd

from core.config import load_config
from market_data.cache import available_tickers
from market_data.cache import load_price_data
from market_data.providers.social import cached_social_heat_map
from market_data.providers.social import CACHE_PATH as SOCIAL_CACHE_PATH
from market_data.providers.universe import CACHE_PATH as UNIVERSE_CACHE_PATH
from market_data.providers.universe import load_universe_cache


LOW_VALUE_KEYWORDS = (
    "warrant", "right", "unit", "preferred", "depositary share",
    "closed end", "closed-end", "trust", "acquisition corp",
)

HARD_EXCLUDE_KEYWORDS = (
    "leveraged", "inverse", "daily", "2x", "3x", "ultra",
)


def build_working_universe(include_download_candidates: bool = True) -> pd.DataFrame:
    signature = _cache_signature()
    return _build_working_universe_cached(include_download_candidates, signature).copy()


def clear_universe_filter_cache() -> None:
    _build_working_universe_cached.cache_clear()


@lru_cache(maxsize=4)
def _build_working_universe_cached(include_download_candidates: bool, signature: tuple) -> pd.DataFrame:
    cfg = load_config()
    rules = cfg.get("universe_filter", {})
    universe = load_universe_cache()
    if universe.empty:
        return pd.DataFrame()

    rows = []
    social_map = cached_social_heat_map()
    for _, item in universe.iterrows():
        symbol = str(item["symbol"]).upper()
        name = str(item.get("name", ""))
        asset_type = str(item.get("asset_type", ""))
        meta_ok, meta_reason = _metadata_pass(symbol, name, asset_type)
        social = social_map.get(symbol, {"score": 50.0, "mentions": 0})
        theme_hit = _theme_hit(symbol, name, rules)
        social_hit = _social_exception(social, rules)
        if not bool(item.get("has_local_data")) and asset_type != "Equity" and not social_hit:
            continue
        exception = social_hit or theme_hit
        local_metrics = _local_metrics(symbol) if bool(item.get("has_local_data")) else {}
        decision, reason = _decision(meta_ok, meta_reason, local_metrics, exception, bool(item.get("has_local_data")), rules)
        if decision == "drop":
            continue
        if decision == "download_candidate" and not include_download_candidates:
            continue
        rows.append({
            "symbol": symbol,
            "name": name,
            "asset_type": asset_type,
            "has_local_data": bool(item.get("has_local_data")),
            "decision": decision,
            "reason": reason,
            "price": local_metrics.get("price"),
            "avg_dollar_volume_20d": local_metrics.get("avg_dollar_volume_20d"),
            "stale_days": local_metrics.get("stale_days"),
            "social_score": social.get("score", 50.0),
            "social_mentions": social.get("mentions", 0),
            "theme_exception": theme_hit,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return _sort_and_limit(df, int(rules.get("max_working_symbols", 500)))


def _cache_signature() -> tuple:
    return (
        _mtime(UNIVERSE_CACHE_PATH),
        _mtime(SOCIAL_CACHE_PATH),
        len(available_tickers()),
    )


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def screener_tickers_from_working_universe(max_symbols: int | None = None) -> list[str]:
    df = build_working_universe(include_download_candidates=False)
    if df.empty:
        return []
    tickers = df[df["has_local_data"]]["symbol"].tolist()
    return tickers[:max_symbols] if max_symbols else tickers


def download_candidates(limit: int = 30) -> pd.DataFrame:
    df = build_working_universe(include_download_candidates=True)
    if df.empty or "decision" not in df.columns:
        return pd.DataFrame()
    return df[df["decision"] == "download_candidate"].head(limit).reset_index(drop=True)


def universe_filter_summary() -> dict:
    df = build_working_universe(include_download_candidates=True)
    if df.empty:
        return {"working_symbols": 0, "local_symbols": 0, "download_candidates": 0}
    return {
        "working_symbols": len(df),
        "local_symbols": int(df["has_local_data"].sum()),
        "download_candidates": int((df["decision"] == "download_candidate").sum()),
        "exceptions": int(df["theme_exception"].sum() + (df["social_score"] >= 85).sum()),
    }


def _metadata_pass(symbol: str, name: str, asset_type: str) -> tuple[bool, str]:
    lowered = name.lower()
    if ".W" in symbol or "-WT" in symbol or symbol.endswith("-WS"):
        return False, "hard_excluded:warrant_symbol"
    if asset_type not in {"Equity", "ETF"}:
        return False, "unsupported_asset_type"
    for keyword in HARD_EXCLUDE_KEYWORDS:
        if keyword in lowered:
            return False, f"hard_excluded:{keyword}"
    for keyword in LOW_VALUE_KEYWORDS:
        if keyword in lowered:
            return False, f"metadata_excluded:{keyword}"
    return True, "metadata_ok"


def _local_metrics(symbol: str) -> dict:
    df = load_price_data(symbol)
    if df.empty:
        return {}
    last = df.iloc[-1]
    avg_dollar_volume = float((df["close"] * df["volume"]).tail(20).mean())
    last_date = pd.to_datetime(last["date"]).to_pydatetime()
    return {
        "price": float(last["close"]),
        "avg_dollar_volume_20d": avg_dollar_volume,
        "stale_days": max((datetime.now() - last_date).days, 0),
        "rows": len(df),
    }


def _decision(meta_ok: bool, meta_reason: str, metrics: dict, exception: bool, has_local: bool, rules: dict) -> tuple[str, str]:
    if meta_reason.startswith("hard_excluded"):
        return "drop", meta_reason
    if not meta_ok and not exception:
        return "drop", meta_reason
    if not has_local:
        return ("download_candidate", "social_or_theme_exception") if exception else ("drop", "no_local_price_data")
    if metrics.get("rows", 0) < 220 and not exception:
        return "drop", "insufficient_history"
    if metrics.get("stale_days", 9999) > float(rules.get("max_stale_days", 10)) and not exception:
        return "drop", "stale_price_data"
    if metrics.get("price", 0) < float(rules.get("min_price", 5.0)) and not exception:
        return "drop", "below_min_price"
    if metrics.get("avg_dollar_volume_20d", 0) < float(rules.get("min_avg_dollar_volume", 5000000)) and not exception:
        return "drop", "below_min_liquidity"
    return ("keep_exception", "social_or_theme_exception") if exception else ("keep", "tradable_core")


def _social_exception(social: dict, rules: dict) -> bool:
    return (
        float(social.get("score", 50.0)) >= float(rules.get("social_exception_score", 85))
        or int(social.get("mentions", 0)) >= int(rules.get("social_exception_mentions", 100))
    )


def _theme_hit(symbol: str, name: str, rules: dict) -> bool:
    if symbol in {str(s).upper() for s in rules.get("priority_symbols", [])}:
        return True
    lowered = name.lower()
    return any(str(keyword).lower() in lowered for keyword in rules.get("priority_keywords", []))


def _sort_and_limit(df: pd.DataFrame, max_symbols: int) -> pd.DataFrame:
    out = df.copy()
    out["liquidity_rank"] = out["avg_dollar_volume_20d"].fillna(0)
    order = ["has_local_data", "theme_exception", "social_score", "liquidity_rank"]
    out = out.sort_values(order, ascending=[False, False, False, False])
    return out.drop(columns=["liquidity_rank"]).head(max_symbols).reset_index(drop=True)
