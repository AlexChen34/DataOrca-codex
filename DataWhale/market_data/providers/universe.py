from __future__ import annotations

import io
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from core.config import ROOT, load_config
from market_data.cache import available_tickers


CACHE_PATH = ROOT / "runs" / "universe_cache.csv"
NASDAQ_LISTED_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_LISTED_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


def load_universe_cache(only_local: bool = False) -> pd.DataFrame:
    if CACHE_PATH.exists():
        df = pd.read_csv(CACHE_PATH, keep_default_na=False)
    else:
        df = _local_universe()
    df = _normalize_universe(df)
    if only_local and "has_local_data" in df.columns:
        df = df[df["has_local_data"]]
    return df.reset_index(drop=True)


def refresh_universe_cache(include_network: bool = True) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    frames = [_local_universe()]
    if include_network:
        for name, fetcher in [("SEC", _fetch_sec_company_tickers), ("Nasdaq", _fetch_nasdaq_directory)]:
            try:
                fetched = fetcher()
                if fetched.empty:
                    warnings.append(f"{name} universe returned no rows")
                else:
                    frames.append(fetched)
            except Exception as exc:
                warnings.append(f"{name} universe unavailable: {exc}")
    universe = _merge_universe(frames)
    CACHE_PATH.parent.mkdir(exist_ok=True)
    universe.to_csv(CACHE_PATH, index=False)
    return universe, warnings


def universe_status() -> dict[str, Any]:
    local = set(available_tickers())
    cached = load_universe_cache()
    all_symbols = set(cached["symbol"]) if not cached.empty else set()
    modified = "-"
    if CACHE_PATH.exists():
        modified = datetime.fromtimestamp(CACHE_PATH.stat().st_mtime).isoformat(timespec="seconds")
    return {
        "cache_path": str(CACHE_PATH),
        "cache_exists": CACHE_PATH.exists(),
        "cache_modified": modified,
        "cached_symbols": len(all_symbols),
        "local_price_symbols": len(local),
        "local_coverage_pct": round(len(local & all_symbols) / max(len(all_symbols), 1) * 100, 2),
    }


def local_coverage_table(limit: int = 20) -> pd.DataFrame:
    df = load_universe_cache()
    if df.empty:
        return pd.DataFrame()
    cols = ["symbol", "name", "exchange", "asset_type", "source", "has_local_data"]
    return df[cols].sort_values(["has_local_data", "symbol"], ascending=[False, True]).head(limit)


def _local_universe() -> pd.DataFrame:
    return pd.DataFrame([{
        "symbol": ticker,
        "name": "",
        "exchange": "LOCAL",
        "asset_type": "ETF" if ticker in {"SPY", "QQQ", "TLT", "HYG", "SGOV", "SMH"} else "Equity",
        "source": "local_parquet",
        "cik": "",
        "has_local_data": True,
    } for ticker in available_tickers()])


def _fetch_sec_company_tickers() -> pd.DataFrame:
    cfg = load_config().get("providers", {})
    user_agent = cfg.get("sec_user_agent", "DataWhale research app contact@example.com")
    req = urllib.request.Request(SEC_TICKERS_URL, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=12) as response:
        data = response.read()
    raw = pd.read_json(io.BytesIO(data), orient="index")
    return pd.DataFrame({
        "symbol": raw["ticker"].astype(str).str.upper(),
        "name": raw["title"].astype(str),
        "exchange": "SEC",
        "asset_type": "Equity",
        "source": "sec_company_tickers",
        "cik": raw["cik_str"].astype(str),
    })


def _fetch_nasdaq_directory() -> pd.DataFrame:
    frames = []
    for url, exchange in [(NASDAQ_LISTED_URL, "NASDAQ"), (OTHER_LISTED_URL, "OTHER")]:
        with urllib.request.urlopen(url, timeout=12) as response:
            text = response.read().decode("utf-8", errors="ignore")
        df = pd.read_csv(io.StringIO(text), sep="|")
        df = df[~df.iloc[:, 0].astype(str).str.contains("File Creation Time", na=False)]
        if exchange == "NASDAQ":
            symbol_col, name_col = "Symbol", "Security Name"
        else:
            symbol_col, name_col = "ACT Symbol", "Security Name"
        out = pd.DataFrame({
            "symbol": df[symbol_col].astype(str).str.upper(),
            "name": df[name_col].astype(str),
            "exchange": exchange,
            "asset_type": df.get("ETF", "N").map(lambda value: "ETF" if value == "Y" else "Equity"),
            "source": "nasdaq_symbol_directory",
            "cik": "",
        })
        frames.append(out)
    return pd.concat(frames, ignore_index=True)


def _merge_universe(frames: list[pd.DataFrame]) -> pd.DataFrame:
    merged = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return _normalize_universe(merged).drop_duplicates("symbol", keep="first")


def _normalize_universe(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    local = set(available_tickers())
    out = df.copy()
    out["symbol"] = out["symbol"].astype(str).str.upper().str.strip()
    out = out[out["symbol"].str.match(r"^[A-Z][A-Z0-9.\-]{0,9}$", na=False)]
    for col in ["name", "exchange", "asset_type", "source", "cik"]:
        if col not in out.columns:
            out[col] = ""
    out["has_local_data"] = out["symbol"].isin(local)
    return out.sort_values(["has_local_data", "symbol"], ascending=[False, True]).reset_index(drop=True)
