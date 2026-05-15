import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from core.config import ROOT
from core.models import FundamentalSnapshot


CACHE_PATH = ROOT / "runs" / "fundamentals_cache.json"
CACHE_TTL_HOURS = 24


def get_fundamental_snapshot(ticker: str, refresh: bool = False) -> FundamentalSnapshot:
    ticker = ticker.upper()
    cache = _read_cache()
    cached = cache.get(ticker)
    if cached and not refresh and _fresh_enough(cached.get("fetched_at", "")):
        return _snapshot_from_dict(cached)
    snapshot = _fetch_yfinance_snapshot(ticker)
    cache[ticker] = snapshot.__dict__
    _write_cache(cache)
    return snapshot


def cached_snapshot(ticker: str) -> FundamentalSnapshot | None:
    cached = _read_cache().get(ticker.upper())
    if not cached:
        return None
    return _snapshot_from_dict(cached)


def score_fundamental_snapshot(snapshot: FundamentalSnapshot | None) -> dict[str, float | str]:
    if snapshot is None:
        return {
            "valuation_score": 50.0,
            "fundamentals_score": 50.0,
            "earnings_score": 50.0,
            "news_score": 50.0,
            "data_status": "technical_only",
        }

    valuation = 50.0
    if snapshot.forward_pe and snapshot.forward_pe > 0:
        if snapshot.forward_pe < 18:
            valuation += 25
        elif snapshot.forward_pe < 30:
            valuation += 10
        elif snapshot.forward_pe > 60:
            valuation -= 20
    if snapshot.price_to_book and snapshot.price_to_book > 12:
        valuation -= 10
    valuation = _clip(valuation)

    fundamentals = 50.0
    if snapshot.revenue_growth is not None:
        fundamentals += _scale(snapshot.revenue_growth, 0.0, 0.25, -10, 25)
    if snapshot.profit_margins is not None:
        fundamentals += _scale(snapshot.profit_margins, 0.0, 0.30, -10, 20)
    if snapshot.debt_to_equity is not None and snapshot.debt_to_equity > 150:
        fundamentals -= 15
    fundamentals = _clip(fundamentals)

    earnings = 50.0
    if snapshot.earnings_growth is not None:
        earnings += _scale(snapshot.earnings_growth, -0.10, 0.30, -20, 30)
    earnings = _clip(earnings)

    news = 50.0
    headline_count = len(snapshot.headlines or [])
    if headline_count >= 5:
        news += 10
    elif headline_count >= 2:
        news += 5
    if snapshot.recommendation:
        rec = snapshot.recommendation.lower()
        if "buy" in rec:
            news += 10
        elif "sell" in rec or "underperform" in rec:
            news -= 15
    news = _clip(news)

    status = "external_enriched" if snapshot.source == "yfinance" and not snapshot.warnings else "partial_external"
    return {
        "valuation_score": valuation,
        "fundamentals_score": fundamentals,
        "earnings_score": earnings,
        "news_score": news,
        "data_status": status,
    }


def snapshot_table(snapshot: FundamentalSnapshot | None) -> pd.DataFrame:
    if snapshot is None:
        return pd.DataFrame([{"Field": "Status", "Value": "No external snapshot loaded"}])
    fields = [
        "source", "fetched_at", "market_cap", "trailing_pe", "forward_pe", "price_to_book",
        "revenue_growth", "earnings_growth", "profit_margins", "debt_to_equity",
        "target_mean_price", "recommendation", "institutional_ownership",
    ]
    rows = [{"Field": field, "Value": getattr(snapshot, field)} for field in fields]
    return pd.DataFrame(rows)


def headlines_table(snapshot: FundamentalSnapshot | None) -> pd.DataFrame:
    if snapshot is None or not snapshot.headlines:
        return pd.DataFrame()
    return pd.DataFrame(snapshot.headlines)


def _fetch_yfinance_snapshot(ticker: str) -> FundamentalSnapshot:
    warnings = []
    info: dict[str, Any] = {}
    headlines: list[dict[str, Any]] = []
    institutional_ownership = None
    try:
        import yfinance as yf
        _configure_yfinance_cache(yf)

        obj = yf.Ticker(ticker)
        try:
            info = obj.get_info() or {}
        except Exception as exc:
            warnings.append(f"info unavailable: {exc}")
        try:
            news = obj.news or []
            for item in news[:8]:
                content = item.get("content", item) if isinstance(item, dict) else {}
                headlines.append({
                    "title": content.get("title") or item.get("title", ""),
                    "publisher": content.get("provider", {}).get("displayName") if isinstance(content.get("provider"), dict) else item.get("publisher", ""),
                    "published": content.get("pubDate") or item.get("providerPublishTime", ""),
                    "link": content.get("canonicalUrl", {}).get("url") if isinstance(content.get("canonicalUrl"), dict) else item.get("link", ""),
                })
        except Exception as exc:
            warnings.append(f"news unavailable: {exc}")
        try:
            holders = obj.institutional_holders
            if holders is not None and not holders.empty:
                pct_col = next((c for c in holders.columns if "% Out" in str(c) or "pct" in str(c).lower()), None)
                if pct_col:
                    institutional_ownership = float(pd.to_numeric(holders[pct_col], errors="coerce").dropna().sum())
        except Exception as exc:
            warnings.append(f"institutional holders unavailable: {exc}")
    except Exception as exc:
        warnings.append(f"yfinance unavailable: {exc}")

    return FundamentalSnapshot(
        ticker=ticker,
        source="yfinance",
        fetched_at=datetime.now().isoformat(timespec="seconds"),
        market_cap=_num(info.get("marketCap")),
        trailing_pe=_num(info.get("trailingPE")),
        forward_pe=_num(info.get("forwardPE")),
        price_to_book=_num(info.get("priceToBook")),
        revenue_growth=_num(info.get("revenueGrowth")),
        earnings_growth=_num(info.get("earningsGrowth")),
        profit_margins=_num(info.get("profitMargins")),
        debt_to_equity=_num(info.get("debtToEquity")),
        target_mean_price=_num(info.get("targetMeanPrice")),
        recommendation=info.get("recommendationKey"),
        institutional_ownership=institutional_ownership,
        headlines=headlines,
        warnings=warnings,
    )


def _read_cache() -> dict:
    if not CACHE_PATH.exists():
        return {}
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def _fresh_enough(fetched_at: str) -> bool:
    try:
        ts = datetime.fromisoformat(fetched_at)
    except Exception:
        return False
    return datetime.now() - ts < timedelta(hours=CACHE_TTL_HOURS)


def _snapshot_from_dict(data: dict) -> FundamentalSnapshot:
    return FundamentalSnapshot(**data)


def _num(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except Exception:
        return None


def _clip(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def _scale(value: float, low: float, high: float, out_low: float, out_high: float) -> float:
    if high == low:
        return 0
    pct = max(0, min(1, (value - low) / (high - low)))
    return out_low + pct * (out_high - out_low)


def _configure_yfinance_cache(yf_module) -> None:
    cache_dir = ROOT / "runs" / "yfinance_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    if hasattr(yf_module, "set_tz_cache_location"):
        yf_module.set_tz_cache_location(str(cache_dir))
