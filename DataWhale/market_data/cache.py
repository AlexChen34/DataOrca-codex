from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from core.config import data_dir
from core.models import DataQualityReport


REQUIRED_COLUMNS = {"date", "open", "high", "low", "close", "volume"}


def available_tickers() -> list[str]:
    return sorted(p.stem for p in data_dir().glob("*.parquet") if not p.stem.endswith("_options"))


def load_price_data(ticker: str) -> pd.DataFrame:
    path = data_dir() / f"{ticker.upper()}.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df.columns = [str(c).lower() for c in df.columns]
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    df = df.sort_values("date").drop_duplicates("date").reset_index(drop=True)
    return ensure_indicators(df)


def load_many(tickers: list[str]) -> dict[str, pd.DataFrame]:
    return {ticker: load_price_data(ticker) for ticker in tickers}


def ensure_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan
    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    volume = df["volume"].astype(float)
    df["return_1d"] = close.pct_change()
    df["ma5"] = df.get("ma5", close.rolling(5).mean())
    df["ma20"] = df.get("ma20", close.rolling(20).mean())
    df["ma50"] = df.get("ma50", close.rolling(50).mean())
    df["ma200"] = df.get("ma200", close.rolling(200).mean())
    df["mom20"] = df.get("mom20", close.pct_change(20))
    df["vol20"] = df["return_1d"].rolling(20).std() * np.sqrt(252)
    if "rsi" not in df.columns or df["rsi"].isna().all():
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean().replace(0, np.nan)
        rs = gain / loss
        df["rsi"] = 100 - (100 / (1 + rs))
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low - close.shift()).abs(),
    ], axis=1).max(axis=1)
    df["atr14"] = tr.rolling(14).mean()
    return df


def quality_report(ticker: str, df: pd.DataFrame) -> DataQualityReport:
    if df.empty:
        return DataQualityReport(ticker=ticker, rows=0, start="-", end="-", stale_days=9999, warnings=["No local data"])
    warnings = []
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        warnings.append(f"Missing columns: {', '.join(sorted(missing))}")
    if df["date"].duplicated().any():
        warnings.append("Duplicate dates detected")
    if (df["volume"].fillna(0) <= 0).tail(20).any():
        warnings.append("Recent zero/empty volume bars")
    last_date = pd.to_datetime(df["date"].max()).to_pydatetime()
    stale_days = max((datetime.now() - last_date).days, 0)
    if stale_days > 5:
        warnings.append(f"Data stale: {stale_days} days")
    return DataQualityReport(
        ticker=ticker,
        rows=len(df),
        start=str(df["date"].min())[:10],
        end=str(df["date"].max())[:10],
        stale_days=stale_days,
        warnings=warnings,
    )
