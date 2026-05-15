from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class DataQualityReport:
    ticker: str
    rows: int
    start: str
    end: str
    stale_days: int
    warnings: list[str] = field(default_factory=list)


@dataclass
class StockScore:
    ticker: str
    as_of: str
    price: float
    score: float
    trend: str
    momentum_20d: float
    volatility_20d: float
    rsi: float
    above_ma50: bool
    above_ma200: bool
    thesis: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class FundamentalSnapshot:
    ticker: str
    source: str
    fetched_at: str
    market_cap: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    profit_margins: float | None = None
    debt_to_equity: float | None = None
    target_mean_price: float | None = None
    recommendation: str | None = None
    institutional_ownership: float | None = None
    headlines: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class MultiFactorScore:
    ticker: str
    as_of: str
    composite_score: float
    technical_score: float
    valuation_score: float
    fundamentals_score: float
    earnings_score: float
    news_score: float
    volume_pressure_score: float
    institutional_flow_score: float
    social_heat_score: float
    price: float
    trend: str
    data_status: str
    confidence_score: float
    decision_gate: str
    missing_factors: str
    quality_flags: str
    thesis: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class StrategySpec:
    strategy_id: str
    name: str
    status: str
    entry_rule: str
    exit_rule: str
    risk_rule: str
    benchmark: list[str]
    notes: str = ""


@dataclass
class StrategyResult:
    strategy_id: str
    ticker: str
    start: str
    end: str
    total_return: float
    cagr: float
    sharpe: float
    max_drawdown: float
    win_rate: float
    trades: pd.DataFrame
    equity_curve: pd.DataFrame
    benchmark: dict[str, Any]
    status: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class PortfolioPlan:
    as_of: str
    tickers: list[str]
    target_weights: dict[str, float]
    expected_risk: dict[str, float]
    rebalance_orders: list[dict[str, Any]]
    constraints: dict[str, Any]
    optimizer: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class OrderPreview:
    symbol: str
    side: str
    quantity: float
    order_type: str
    estimated_notional: float
    risk_checks: list[dict[str, Any]]
    approved_for_paper: bool
    approved_for_live: bool
