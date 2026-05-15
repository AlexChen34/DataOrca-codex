from core.models import StrategySpec


STRATEGIES = {
    "trend_follow_v1": StrategySpec(
        strategy_id="trend_follow_v1",
        name="Trend Follow",
        status="approved",
        entry_rule="Close > MA50 and MA50 > MA200",
        exit_rule="Close < MA50 or trailing stop hit",
        risk_rule="10% trailing stop, daily bars, no leverage",
        benchmark=["buy_hold", "SPY", "QQQ"],
        notes="Simple, explainable trend strategy for US large-cap equities.",
    ),
    "momentum_breakout_v1": StrategySpec(
        strategy_id="momentum_breakout_v1",
        name="Momentum Breakout",
        status="probation",
        entry_rule="20-day momentum > 8% and Close > MA50",
        exit_rule="Momentum < 0 or Close < MA50",
        risk_rule="12% stop, daily bars, no leverage",
        benchmark=["buy_hold", "SPY", "QQQ"],
        notes="Needs cross-universe validation before promotion.",
    ),
    "mean_reversion_v0": StrategySpec(
        strategy_id="mean_reversion_v0",
        name="Mean Reversion Prototype",
        status="archived",
        entry_rule="RSI < 30",
        exit_rule="RSI > 50",
        risk_rule="8% stop",
        benchmark=["buy_hold"],
        notes="Archived from daily workflow until it proves robust after costs.",
    ),
}


def visible_strategies() -> list[StrategySpec]:
    return [s for s in STRATEGIES.values() if s.status in {"approved", "probation"}]


def all_strategies() -> list[StrategySpec]:
    return list(STRATEGIES.values())


def get_strategy(strategy_id: str) -> StrategySpec:
    return STRATEGIES[strategy_id]
