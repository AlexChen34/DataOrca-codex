import math

import numpy as np
import pandas as pd

from core.models import StrategyResult
from strategies.registry import get_strategy


def run_backtest(
    df: pd.DataFrame,
    ticker: str,
    strategy_id: str,
    capital: float = 100_000,
    params: dict | None = None,
) -> StrategyResult:
    spec = get_strategy(strategy_id)
    if df.empty or len(df) < 220:
        empty = pd.DataFrame()
        return StrategyResult(strategy_id, ticker, "-", "-", 0, 0, 0, 0, 0, empty, empty, {}, "failed", ["Not enough data"])

    data = df.dropna(subset=["close", "ma50", "ma200"]).copy().reset_index(drop=True)
    signals = _signals(data, strategy_id, params or {})
    returns = data["close"].pct_change().fillna(0)
    position = signals.shift().fillna(0)
    strategy_returns = position * returns
    equity = capital * (1 + strategy_returns).cumprod()
    buy_hold = capital * (1 + returns).cumprod()
    trades = _trade_log(data, signals)

    total_return = equity.iloc[-1] / capital - 1
    years = max((data["date"].iloc[-1] - data["date"].iloc[0]).days / 365.25, 0.01)
    cagr = (equity.iloc[-1] / capital) ** (1 / years) - 1
    sharpe = _sharpe(strategy_returns)
    max_dd = _max_drawdown(equity)
    win_rate = _win_rate(trades)
    bh_return = buy_hold.iloc[-1] / capital - 1
    bh_cagr = (buy_hold.iloc[-1] / capital) ** (1 / years) - 1

    status, warnings = _approval_status(total_return, sharpe, max_dd, bh_return, spec.status)
    curve = pd.DataFrame({
        "date": data["date"],
        "equity": equity,
        "buy_hold": buy_hold,
        "position": position,
    })

    return StrategyResult(
        strategy_id=strategy_id,
        ticker=ticker,
        start=str(data["date"].iloc[0])[:10],
        end=str(data["date"].iloc[-1])[:10],
        total_return=round(total_return * 100, 2),
        cagr=round(cagr * 100, 2),
        sharpe=round(sharpe, 2),
        max_drawdown=round(max_dd * 100, 2),
        win_rate=round(win_rate * 100, 2),
        trades=trades,
        equity_curve=curve,
        benchmark={"buy_hold_return": round(bh_return * 100, 2), "buy_hold_cagr": round(bh_cagr * 100, 2)},
        status=status,
        warnings=warnings,
    )


def _signals(data: pd.DataFrame, strategy_id: str, params: dict | None = None) -> pd.Series:
    params = params or {}
    if strategy_id == "trend_follow_v1":
        short_window = int(params.get("short_window", 50))
        long_window = int(params.get("long_window", 200))
        short_ma = data["close"].rolling(short_window).mean()
        long_ma = data["close"].rolling(long_window).mean()
        return ((data["close"] > short_ma) & (short_ma > long_ma)).astype(int)
    if strategy_id == "momentum_breakout_v1":
        threshold = float(params.get("momentum_threshold", 0.08))
        return ((data["mom20"] > threshold) & (data["close"] > data["ma50"])).astype(int)
    if strategy_id == "mean_reversion_v0":
        return ((data["rsi"] < 30) | ((data["rsi"].shift() < 45) & (data["rsi"] < 50))).astype(int)
    return pd.Series(0, index=data.index)


def _trade_log(data: pd.DataFrame, signals: pd.Series) -> pd.DataFrame:
    changes = signals.diff().fillna(signals)
    rows = []
    entry = None
    entry_px = None
    for i, change in changes.items():
        if change > 0 and entry is None:
            entry = data.loc[i, "date"]
            entry_px = float(data.loc[i, "close"])
        elif change < 0 and entry is not None:
            exit_date = data.loc[i, "date"]
            exit_px = float(data.loc[i, "close"])
            pnl_pct = exit_px / entry_px - 1
            rows.append({
                "entry_date": str(entry)[:10],
                "entry_px": round(entry_px, 2),
                "exit_date": str(exit_date)[:10],
                "exit_px": round(exit_px, 2),
                "pnl_pct": round(pnl_pct * 100, 2),
                "win": pnl_pct > 0,
            })
            entry = None
            entry_px = None
    return pd.DataFrame(rows)


def _sharpe(returns: pd.Series) -> float:
    if returns.std() == 0 or math.isnan(returns.std()):
        return 0.0
    return float((returns.mean() / returns.std()) * np.sqrt(252))


def _max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    dd = equity / peak - 1
    return abs(float(dd.min()))


def _win_rate(trades: pd.DataFrame) -> float:
    if trades.empty or "win" not in trades.columns:
        return 0.0
    return float(trades["win"].mean())


def _approval_status(total_return: float, sharpe: float, max_dd: float, bh_return: float, registry_status: str) -> tuple[str, list[str]]:
    warnings = []
    if total_return < bh_return:
        warnings.append("Did not beat ticker buy-and-hold")
    if sharpe < 0.6:
        warnings.append("Sharpe below approval threshold")
    if max_dd > 0.35:
        warnings.append("Max drawdown above 35%")
    if registry_status == "archived":
        return "archived", ["Archived in registry"] + warnings
    if warnings:
        return "probation", warnings
    return "approved", []
