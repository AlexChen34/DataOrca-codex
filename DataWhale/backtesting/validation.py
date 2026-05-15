import pandas as pd

from backtesting.engine import run_backtest


def benchmark_returns(target: pd.DataFrame, benchmarks: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    target_returns = _period_returns(target)
    rows.append({"Ticker": "Target", **target_returns})
    for name, df in benchmarks.items():
        if df.empty:
            continue
        rows.append({"Ticker": name, **_period_returns(df)})
    result = pd.DataFrame(rows)
    if result.empty:
        return result
    for col in ["1M %", "3M %", "1Y %"]:
        if col in result.columns and len(result) > 1:
            result[f"Rel {col}"] = result[col] - result[col].iloc[1]
    return result.round(2)


def walk_forward(df: pd.DataFrame, ticker: str, strategy_id: str, capital: float, window_years: int = 3) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    data = df.copy()
    data["year"] = pd.to_datetime(data["date"]).dt.year
    years = sorted(data["year"].dropna().unique())
    rows = []
    for start_year in years:
        end_year = start_year + window_years - 1
        subset = data[(data["year"] >= start_year) & (data["year"] <= end_year)]
        if len(subset) < 220:
            continue
        result = run_backtest(subset.drop(columns=["year"]), ticker, strategy_id, capital)
        rows.append({
            "Window": f"{start_year}-{end_year}",
            "Return %": result.total_return,
            "CAGR %": result.cagr,
            "Sharpe": result.sharpe,
            "Max DD %": result.max_drawdown,
            "Status": result.status,
            "Warnings": "; ".join(result.warnings),
        })
    return pd.DataFrame(rows)


def parameter_sensitivity(df: pd.DataFrame, ticker: str, strategy_id: str, capital: float) -> pd.DataFrame:
    rows = []
    if strategy_id == "momentum_breakout_v1":
        for threshold in [0.03, 0.05, 0.08, 0.10, 0.12, 0.15]:
            result = run_backtest(df, ticker, strategy_id, capital, {"momentum_threshold": threshold})
            rows.append({
                "Parameter": f"momentum_threshold={threshold:.0%}",
                "Return %": result.total_return,
                "CAGR %": result.cagr,
                "Sharpe": result.sharpe,
                "Max DD %": result.max_drawdown,
                "Status": result.status,
            })
    else:
        for short_window in [20, 50, 100]:
            result = run_backtest(df, ticker, strategy_id, capital, {"short_window": short_window, "long_window": 200})
            rows.append({
                "Parameter": f"short_window={short_window}",
                "Return %": result.total_return,
                "CAGR %": result.cagr,
                "Sharpe": result.sharpe,
                "Max DD %": result.max_drawdown,
                "Status": result.status,
            })
    return pd.DataFrame(rows)


def approval_report(backtest_row: dict) -> pd.DataFrame:
    checks = [
        {
            "Gate": "Beat buy-and-hold",
            "Passed": backtest_row.get("total_return", 0) > backtest_row.get("buy_hold_return", 0),
            "Evidence": f"{backtest_row.get('total_return', 0):.1f}% vs {backtest_row.get('buy_hold_return', 0):.1f}%",
        },
        {
            "Gate": "Sharpe >= 0.60",
            "Passed": backtest_row.get("sharpe", 0) >= 0.60,
            "Evidence": f"{backtest_row.get('sharpe', 0):.2f}",
        },
        {
            "Gate": "Max DD <= 35%",
            "Passed": backtest_row.get("max_drawdown", 100) <= 35,
            "Evidence": f"{backtest_row.get('max_drawdown', 100):.1f}%",
        },
    ]
    return pd.DataFrame(checks)


def _period_returns(df: pd.DataFrame) -> dict[str, float]:
    close = df["close"].dropna()
    if close.empty:
        return {"1M %": 0.0, "3M %": 0.0, "1Y %": 0.0}
    return {
        "1M %": _ret(close, 21),
        "3M %": _ret(close, 63),
        "1Y %": _ret(close, 252),
    }


def _ret(close: pd.Series, bars: int) -> float:
    if len(close) <= bars:
        return 0.0
    return float((close.iloc[-1] / close.iloc[-bars] - 1) * 100)
