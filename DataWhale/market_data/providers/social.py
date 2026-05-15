from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from core.config import ROOT


CACHE_PATH = ROOT / "runs" / "social_heat_cache.json"
CACHE_TTL_HOURS = 6
APEWISDOM_URL = "https://apewisdom.io/api/v1.0/filter/all-stocks/page/{page}"


def get_social_heat(ticker: str, refresh: bool = False) -> dict[str, Any]:
    ticker = ticker.upper()
    cache = _read_cache()
    cached = cache.get(ticker)
    if cached and not refresh and _fresh_enough(cached.get("fetched_at", "")):
        return cached
    if refresh or not cache:
        cache.update(_fetch_apewisdom_pages())
        _write_cache(cache)
    return cache.get(ticker, _neutral_heat(ticker, "not_in_social_trends"))


def cached_social_heat(ticker: str) -> dict[str, Any]:
    cache = _read_cache()
    return cache.get(ticker.upper(), _neutral_heat(ticker.upper(), "social_not_loaded"))


def cached_social_heat_map() -> dict[str, dict[str, Any]]:
    return {key: value for key, value in _read_cache().items() if not key.startswith("_")}


def social_heat_table(limit: int = 30) -> pd.DataFrame:
    cache = _read_cache()
    if not cache:
        return pd.DataFrame()
    rows = [row for key, row in cache.items() if not key.startswith("_")]
    return pd.DataFrame(rows).sort_values(["score", "mentions"], ascending=False).head(limit)


def social_cache_status() -> dict[str, Any]:
    cache = _read_cache()
    modified = "-"
    if CACHE_PATH.exists():
        modified = datetime.fromtimestamp(CACHE_PATH.stat().st_mtime).isoformat(timespec="seconds")
    return {
        "cache_path": str(CACHE_PATH),
        "cache_exists": CACHE_PATH.exists(),
        "cache_modified": modified,
        "symbols": len([key for key in cache if not key.startswith("_")]),
        "ttl_hours": CACHE_TTL_HOURS,
    }


def _fetch_apewisdom_pages(pages: int = 3) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    for page in range(1, pages + 1):
        try:
            req = urllib.request.Request(
                APEWISDOM_URL.format(page=page),
                headers={"User-Agent": "DataWhale research app"},
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
            for item in payload.get("results", []):
                ticker = str(item.get("ticker", "")).upper().strip()
                if not ticker:
                    continue
                rank = int(item.get("rank") or len(rows) + 1)
                mentions = int(item.get("mentions") or item.get("mentions_24h") or 0)
                upvotes = int(item.get("upvotes") or 0)
                rows[ticker] = {
                    "ticker": ticker,
                    "source": "apewisdom",
                    "fetched_at": datetime.now().isoformat(timespec="seconds"),
                    "rank": rank,
                    "mentions": mentions,
                    "upvotes": upvotes,
                    "score": _score_heat(rank, mentions),
                    "status": "social_trending",
                    "warnings": [],
                }
        except Exception as exc:
            warnings.append(f"page {page}: {exc}")
    if warnings and not rows:
        rows["_STATUS"] = _neutral_heat("_STATUS", "; ".join(warnings))
    return rows


def _score_heat(rank: int, mentions: int) -> float:
    rank_score = max(0.0, 50.0 - min(rank, 100) * 0.35)
    mention_score = min(50.0, mentions ** 0.5 * 5)
    return round(max(0.0, min(100.0, rank_score + mention_score)), 1)


def _neutral_heat(ticker: str, status: str) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "source": "apewisdom",
        "fetched_at": "",
        "rank": None,
        "mentions": 0,
        "upvotes": 0,
        "score": 50.0,
        "status": status,
        "warnings": [],
    }


def _read_cache() -> dict[str, dict[str, Any]]:
    if not CACHE_PATH.exists():
        return {}
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_cache(cache: dict[str, dict[str, Any]]) -> None:
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def _fresh_enough(fetched_at: str) -> bool:
    try:
        ts = datetime.fromisoformat(fetched_at)
    except Exception:
        return False
    return datetime.now() - ts < timedelta(hours=CACHE_TTL_HOURS)
