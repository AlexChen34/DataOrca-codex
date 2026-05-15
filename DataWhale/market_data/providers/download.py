from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

from core.config import ROOT
from core.config import data_dir
from market_data.cache import ensure_indicators


def download_price_history(
    ticker: str,
    source: str = "yfinance",
    period: str = "5y",
    interval: str = "1d",
) -> dict[str, Any]:
    ticker = ticker.upper().strip()
    if source == "yfinance":
        return _download_yfinance(ticker, period, interval)
    if source == "ibkr":
        return _download_ibkr(ticker)
    return {"available": False, "message": f"Unsupported source: {source}"}


def download_price_histories_yfinance(
    tickers: list[str],
    period: str = "5y",
    interval: str = "1d",
) -> pd.DataFrame:
    try:
        import yfinance as yf
        _configure_yfinance_cache(yf)
    except Exception as exc:
        return pd.DataFrame([{"ticker": "", "available": False, "message": f"yfinance unavailable: {exc}"}])

    symbols = sorted({t.upper().strip() for t in tickers if str(t).strip()})
    if not symbols:
        return pd.DataFrame()
    try:
        raw = yf.download(
            symbols,
            period=period,
            interval=interval,
            progress=False,
            auto_adjust=False,
            threads=True,
            group_by="ticker",
        )
    except Exception as exc:
        return pd.DataFrame([{"ticker": ",".join(symbols), "available": False, "message": f"batch download failed: {exc}"}])

    rows = []
    for ticker in symbols:
        df = _extract_yfinance_frame(raw, ticker, len(symbols) == 1)
        if df.empty:
            rows.append({"ticker": ticker, "available": False, "message": "No price data returned"})
            continue
        result = _save_parquet(ticker, ensure_indicators(df), "yfinance")
        rows.append({"ticker": ticker, "available": True, "rows": result["rows"], "path": result["path"]})
    return pd.DataFrame(rows)


def _download_yfinance(ticker: str, period: str, interval: str) -> dict[str, Any]:
    try:
        import yfinance as yf
        _configure_yfinance_cache(yf)
    except Exception as exc:
        return {"available": False, "message": f"yfinance unavailable: {exc}"}

    try:
        raw = yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=False)
    except Exception as exc:
        return {"available": False, "message": f"yfinance download failed: {exc}"}
    if raw is None or raw.empty:
        return {"available": False, "message": "No price data returned"}

    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    df = raw.reset_index()
    df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
    rename = {"adj_close": "adj_close"}
    df = df.rename(columns=rename)
    keep = [c for c in ["date", "open", "high", "low", "close", "volume", "adj_close"] if c in df.columns]
    df = ensure_indicators(df[keep])
    return _save_parquet(ticker, df, "yfinance")


def _extract_yfinance_frame(raw: pd.DataFrame, ticker: str, single: bool) -> pd.DataFrame:
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex) and not single:
        if ticker not in raw.columns.get_level_values(0):
            return pd.DataFrame()
        df = raw[ticker].reset_index()
    else:
        df = raw.reset_index()
    df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]
    keep = [c for c in ["date", "open", "high", "low", "close", "volume", "adj_close"] if c in df.columns]
    if not {"date", "open", "high", "low", "close", "volume"}.issubset(set(keep)):
        return pd.DataFrame()
    return df[keep].dropna(subset=["close"])


def _configure_yfinance_cache(yf_module) -> None:
    cache_dir = ROOT / "runs" / "yfinance_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    if hasattr(yf_module, "set_tz_cache_location"):
        yf_module.set_tz_cache_location(str(cache_dir))


def _download_ibkr(ticker: str) -> dict[str, Any]:
    try:
        from market_data.providers.ibkr import fetch_daily_bars
    except Exception as exc:
        return {"available": False, "message": f"IBKR provider unavailable: {exc}"}
    result = fetch_daily_bars(ticker)
    if not result.get("available"):
        return result
    df = pd.DataFrame(result.get("data", []))
    if df.empty:
        return {"available": False, "message": "IBKR returned no bars"}
    df.columns = [str(c).lower() for c in df.columns]
    df = ensure_indicators(df)
    return _save_parquet(ticker, df, "ibkr")


def _save_parquet(ticker: str, df: pd.DataFrame, source: str) -> dict[str, Any]:
    path = data_dir() / f"{ticker}.parquet"
    path.parent.mkdir(exist_ok=True)
    df.to_parquet(path, index=False)
    return {
        "available": True,
        "ticker": ticker,
        "source": source,
        "rows": len(df),
        "path": str(path),
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
