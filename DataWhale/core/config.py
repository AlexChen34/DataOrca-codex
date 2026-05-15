import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.json"
EXAMPLE_CONFIG_PATH = ROOT / "config.example.json"


DEFAULT_CONFIG = {
    "data_dir": "data",
    "default_universe": ["NVDA", "MSFT", "AAPL", "AVGO", "AMD", "AMZN", "GOOGL", "META", "QQQ", "SPY"],
    "benchmarks": ["SPY", "QQQ"],
    "execution": {
        "mode": "paper",
        "max_position_pct": 0.15,
        "max_order_notional": 25000,
        "max_portfolio_heat": 0.85,
    },
    "portfolio": {
        "current_weights": {},
        "default_value": 100000,
    },
    "providers": {
        "sec_user_agent": "DataWhale research app contact@example.com",
        "prefer_openbb": False,
        "prefer_yahooquery": False,
        "external_refresh_mode": "manual",
    },
    "universe_filter": {
        "min_price": 5.0,
        "min_avg_dollar_volume": 5000000,
        "max_stale_days": 10,
        "social_exception_score": 85,
        "social_exception_mentions": 100,
        "max_working_symbols": 500,
        "priority_symbols": ["CIEN", "COHR", "LITE", "FN", "GLW", "ANET", "NVDA", "AVGO", "AMD"],
        "priority_keywords": ["optical", "photonics", "transceiver", "datacenter", "semiconductor", "artificial intelligence"],
    },
    "ibkr": {
        "host": "127.0.0.1",
        "port": 7497,
        "client_id": 11,
        "account_id": "",
    },
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            user_config = json.load(f)
        return _deep_merge(DEFAULT_CONFIG, user_config)
    return DEFAULT_CONFIG.copy()


def data_dir() -> Path:
    cfg = load_config()
    path = Path(cfg.get("data_dir", "data"))
    if not path.is_absolute():
        path = ROOT / path
    path.mkdir(exist_ok=True)
    return path


def _deep_merge(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged
