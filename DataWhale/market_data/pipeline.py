from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from core.config import ROOT
from market_data.cache import load_many
from market_data.fundamentals import get_fundamental_snapshot
from market_data.providers.download import download_price_histories_yfinance
from market_data.providers.social import get_social_heat, social_cache_status
from market_data.providers.universe import refresh_universe_cache, universe_status
from market_data.scoring import market_regime
from market_data.screener import run_market_screener
from market_data.universe_filter import (
    clear_universe_filter_cache,
    download_candidates,
    screener_tickers_from_working_universe,
    universe_filter_summary,
)
from portfolio.optimizer import build_watchlist_portfolio
from backtesting.portfolio import run_static_portfolio_backtest
from reports.daily import build_daily_report, save_daily_report


RUN_LOG_PATH = ROOT / "runs" / "pipeline_runs.jsonl"


def run_market_data_pipeline(
    refresh_universe: bool = False,
    refresh_social: bool = True,
    update_prices: bool = True,
    download_exception_limit: int = 25,
    max_price_symbols: int | None = None,
    enrich_top_n: int = 20,
    enrich_social_top_n: int = 40,
    period: str = "5y",
) -> dict[str, Any]:
    started = datetime.now()
    warnings: list[str] = []

    if refresh_universe:
        _, universe_warnings = refresh_universe_cache(include_network=True)
        warnings.extend(universe_warnings)
        clear_universe_filter_cache()

    social_seed = screener_tickers_from_working_universe(max_symbols=enrich_social_top_n)
    if refresh_social and social_seed:
        get_social_heat(social_seed[0], refresh=True)
        clear_universe_filter_cache()

    price_tickers = screener_tickers_from_working_universe()
    candidates = download_candidates(download_exception_limit)
    if not candidates.empty:
        price_tickers += candidates["symbol"].tolist()
    price_tickers = sorted(set(price_tickers))
    if max_price_symbols:
        price_tickers = price_tickers[:max_price_symbols]

    download_result = pd.DataFrame()
    if update_prices and price_tickers:
        download_result = download_price_histories_yfinance(price_tickers, period=period)
        clear_universe_filter_cache()

    scorable = screener_tickers_from_working_universe()
    screener = run_market_screener(
        scorable,
        enrich_top_n=enrich_top_n,
        enrich_social_top_n=enrich_social_top_n,
    )

    for ticker in screener.head(enrich_top_n)["ticker"].tolist() if not screener.empty else []:
        get_fundamental_snapshot(ticker, refresh=True)
    if enrich_top_n:
        screener = run_market_screener(
            scorable,
            enrich_top_n=0,
            enrich_social_top_n=0,
        )
    portfolio = build_watchlist_portfolio(screener)
    portfolio_backtest = run_static_portfolio_backtest(portfolio.target_weights) if portfolio.target_weights else {}

    report_path = _save_pipeline_report(screener, portfolio, portfolio_backtest)
    elapsed = round((datetime.now() - started).total_seconds(), 2)
    summary = {
        "started_at": started.isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed,
        "refresh_universe": refresh_universe,
        "refresh_social": refresh_social,
        "update_prices": update_prices,
        "requested_price_symbols": len(price_tickers),
        "price_success": int(download_result["available"].sum()) if not download_result.empty and "available" in download_result else 0,
        "price_failed": _failed_downloads(download_result),
        "scorable_symbols": len(scorable),
        "screener_rows": len(screener),
        "top": _top_rows(screener),
        "portfolio": _portfolio_summary(portfolio, portfolio_backtest),
        "universe": universe_filter_summary(),
        "universe_cache": universe_status(),
        "social_cache": social_cache_status(),
        "report_path": str(report_path) if report_path else "",
        "warnings": warnings,
    }
    _append_run_log(summary)
    return summary


def latest_pipeline_runs(limit: int = 10) -> pd.DataFrame:
    if not RUN_LOG_PATH.exists():
        return pd.DataFrame()
    rows = []
    for line in RUN_LOG_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return pd.DataFrame(rows[-limit:][::-1])


def _save_pipeline_report(screener: pd.DataFrame, portfolio, portfolio_backtest: dict) -> Path | None:
    if screener.empty:
        return None
    frames = load_many(["SPY", "QQQ"])
    regime = market_regime(frames)
    report = build_daily_report(
        regime,
        screener,
        {
            "holdings": len(portfolio.tickers),
            "annual_volatility": portfolio.expected_risk.get("annual_volatility", 0),
            "avg_correlation": portfolio.expected_risk.get("avg_correlation", 0),
            "target_weights": portfolio.target_weights,
            "backtest": _backtest_rows(portfolio_backtest),
        },
    )
    return save_daily_report(report)


def _failed_downloads(download_result: pd.DataFrame) -> list[dict[str, Any]]:
    if download_result.empty or "available" not in download_result:
        return []
    failed = download_result[download_result["available"] == False]  # noqa: E712
    cols = [c for c in ["ticker", "message"] if c in failed.columns]
    return failed[cols].to_dict("records") if cols else []


def _top_rows(screener: pd.DataFrame) -> list[dict[str, Any]]:
    if screener.empty:
        return []
    cols = [
        "rank", "ticker", "composite_score", "technical_score", "valuation_score",
        "fundamentals_score", "earnings_score", "news_score", "volume_pressure_score",
        "institutional_flow_score", "social_heat_score", "price", "trend",
        "data_status", "confidence_score", "decision_gate", "missing_factors",
        "quality_flags", "thesis",
    ]
    return screener[[c for c in cols if c in screener.columns]].head(10).to_dict("records")


def _portfolio_summary(portfolio, portfolio_backtest: dict) -> dict[str, Any]:
    return {
        "optimizer": portfolio.optimizer,
        "tickers": portfolio.tickers,
        "target_weights": portfolio.target_weights,
        "expected_risk": portfolio.expected_risk,
        "warnings": portfolio.warnings,
        "backtest": _backtest_rows(portfolio_backtest),
        "backtest_warnings": portfolio_backtest.get("warnings", []) if portfolio_backtest else [],
    }


def _backtest_rows(portfolio_backtest: dict) -> list[dict[str, Any]]:
    if not portfolio_backtest:
        return []
    metrics = portfolio_backtest.get("metrics", pd.DataFrame())
    if metrics.empty:
        return []
    return metrics.to_dict("records")


def _append_run_log(summary: dict[str, Any]) -> None:
    RUN_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=True) + "\n")
