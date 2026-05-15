from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from core.config import ROOT
from market_data.cache import load_many
from market_data.cache import ensure_indicators

RANK_SNAPSHOT_PATH = ROOT / "runs" / "rank_snapshots.parquet"


def run_static_portfolio_backtest(
    target_weights: dict[str, float],
    benchmarks: list[str] | None = None,
    years: int = 3,
    capital: float = 100_000,
) -> dict:
    benchmarks = benchmarks or ["SPY", "QQQ"]
    tickers = list(target_weights)
    frames = load_many(sorted(set(tickers + benchmarks)))
    returns = _returns_matrix({ticker: frames.get(ticker, pd.DataFrame()) for ticker in tickers}, years)
    if returns.empty:
        return {"metrics": pd.DataFrame(), "equity_curve": pd.DataFrame(), "warnings": ["No return data"]}

    weights = _aligned_weights(returns.columns.tolist(), target_weights)
    portfolio_returns = returns.dot(weights)
    equal_returns = returns.mean(axis=1)
    curve = pd.DataFrame({
        "date": returns.index,
        "Portfolio": capital * (1 + portfolio_returns).cumprod(),
        "Equal Weight": capital * (1 + equal_returns).cumprod(),
    })

    benchmark_returns = {}
    for ticker in benchmarks:
        b = _single_returns(frames.get(ticker, pd.DataFrame()), years)
        if b.empty:
            continue
        aligned = b.reindex(returns.index).ffill().fillna(0)
        benchmark_returns[ticker] = aligned
        curve[ticker] = capital * (1 + aligned).cumprod()

    metrics = [_metrics("Portfolio", portfolio_returns, curve["Portfolio"], years)]
    metrics.append(_metrics("Equal Weight", equal_returns, curve["Equal Weight"], years))
    for ticker, series in benchmark_returns.items():
        metrics.append(_metrics(ticker, series, curve[ticker], years))
    metric_df = pd.DataFrame(metrics)
    metric_df["Beat SPY"] = _beat(metric_df, "SPY")
    metric_df["Beat QQQ"] = _beat(metric_df, "QQQ")
    warnings = _warnings(metric_df)
    return {"metrics": metric_df, "equity_curve": curve, "warnings": warnings}


def run_rolling_point_in_time_backtest(
    universe: list[str],
    benchmarks: list[str] | None = None,
    years: int = 3,
    rebalance: str = "M",
    top_n: int = 8,
    max_weight: float = 0.18,
    min_history: int = 220,
    capital: float = 100_000,
) -> dict:
    benchmarks = benchmarks or ["SPY", "QQQ"]
    frames = _prepared_frames(load_many(sorted(set(universe + benchmarks))))
    price_matrix = _price_matrix({t: frames[t] for t in universe if t in frames}, years)
    if price_matrix.empty:
        return {"metrics": pd.DataFrame(), "equity_curve": pd.DataFrame(), "rebalance_log": pd.DataFrame(), "warnings": ["No price matrix"]}

    raw_returns = price_matrix.pct_change()
    returns = raw_returns.fillna(0)
    rebalance_dates = _rebalance_dates(returns.index, rebalance)
    weights_by_date = {}
    log_rows = []
    current_weights = pd.Series(0.0, index=returns.columns)
    for date in returns.index:
        if date in rebalance_dates:
            selected = _rank_point_in_time(frames, returns.columns.tolist(), date, min_history).head(top_n)
            current_weights = pd.Series(0.0, index=returns.columns)
            if not selected.empty:
                raw = selected.set_index("ticker")["score"]
                weights = _cap_series(raw / raw.sum(), max(max_weight, 1 / len(raw)))
                current_weights.loc[weights.index] = weights
                log_rows.append({
                    "date": date,
                    "tickers": ", ".join(weights.index.tolist()),
                    "avg_score": round(float(selected["score"].mean()), 2),
                    "holdings": len(weights),
                })
        weights_by_date[date] = current_weights.copy()

    weight_matrix = pd.DataFrame(weights_by_date).T.reindex(returns.index).fillna(0)
    strategy_returns = (weight_matrix.shift().fillna(0) * returns).sum(axis=1)
    equal_returns = raw_returns.mean(axis=1, skipna=True).fillna(0)
    curve = pd.DataFrame({
        "date": returns.index,
        "Rolling Portfolio": capital * (1 + strategy_returns).cumprod(),
        "Universe Equal Weight": capital * (1 + equal_returns).cumprod(),
    })
    metrics = [_metrics("Rolling Portfolio", strategy_returns, curve["Rolling Portfolio"], years)]
    metrics.append(_metrics("Universe Equal Weight", equal_returns, curve["Universe Equal Weight"], years))
    for ticker in benchmarks:
        b = _single_returns(frames.get(ticker, pd.DataFrame()), years)
        if b.empty:
            continue
        aligned = b.reindex(returns.index).ffill().fillna(0)
        curve[ticker] = capital * (1 + aligned).cumprod()
        metrics.append(_metrics(ticker, aligned, curve[ticker], years))
    metric_df = pd.DataFrame(metrics)
    metric_df["Beat SPY"] = _beat(metric_df, "SPY")
    metric_df["Beat QQQ"] = _beat(metric_df, "QQQ")
    return {
        "metrics": metric_df,
        "equity_curve": curve,
        "rebalance_log": pd.DataFrame(log_rows),
        "warnings": _warnings(metric_df),
        "method": "point_in_time_price_only",
    }


def build_weekly_rank_snapshots(
    universe: list[str],
    years: int = 3,
    top_n: int | None = None,
    max_weight: float = 0.18,
    min_history: int = 220,
    save: bool = True,
    path: Path = RANK_SNAPSHOT_PATH,
) -> pd.DataFrame:
    frames = _prepared_frames(load_many(universe))
    weekly_dates = _snapshot_calendar(frames, years)
    if not weekly_dates:
        return pd.DataFrame()
    rows = []
    for date in weekly_dates:
        ranked = _rank_point_in_time(frames, universe, date, min_history, include_ineligible=True).copy()
        if ranked.empty:
            continue
        ranked = ranked.sort_values(["eligible", "score", "mom20"], ascending=[False, False, False]).reset_index(drop=True)
        ranked["rank"] = range(1, len(ranked) + 1)
        eligible = ranked[ranked["eligible"]].head(top_n) if top_n else ranked[ranked["eligible"]]
        weights = _snapshot_weights(eligible, max_weight)
        for rank, (_, row) in enumerate(ranked.iterrows(), start=1):
            ticker = row["ticker"]
            rows.append({
                "as_of": date,
                "ticker": ticker,
                "rank": int(row["rank"]),
                "universe_size": len(ranked),
                "eligible": bool(row["eligible"]),
                "coverage_reason": row["coverage_reason"],
                "rank_bucket": _rank_bucket(rank),
                "score": round(float(row["score"]), 2),
                "price": round(float(row["price"]), 4),
                "mom20": round(float(row["mom20"]) * 100, 2),
                "vol20": round(float(row["vol20"]) * 100, 2),
                "suggested_weight": round(float(weights.get(ticker, 0)), 4),
                "method": "price_only_point_in_time",
            })
    snapshots = pd.DataFrame(rows)
    if save and not snapshots.empty:
        path.parent.mkdir(parents=True, exist_ok=True)
        snapshots.to_parquet(path, index=False)
    return snapshots


def load_rank_snapshots(path: Path = RANK_SNAPSHOT_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_parquet(path)


def rank_snapshot_status(expected_universe: list[str], path: Path = RANK_SNAPSHOT_PATH) -> dict:
    snapshots = load_rank_snapshots(path)
    if snapshots.empty:
        return {
            "snapshot_exists": False,
            "rows": 0,
            "weeks": 0,
            "tickers": 0,
            "latest_as_of": "-",
            "latest_missing": None,
            "latest_extra": None,
            "path": str(path),
        }
    coverage = rank_snapshot_coverage(snapshots, expected_universe)
    latest = coverage.tail(1).iloc[0] if not coverage.empty else {}
    return {
        "snapshot_exists": True,
        "rows": len(snapshots),
        "weeks": int(snapshots["as_of"].nunique()),
        "tickers": int(snapshots["ticker"].nunique()),
        "latest_as_of": str(snapshots["as_of"].max())[:10],
        "latest_missing": int(latest.get("missing_from_snapshot", 0)) if len(coverage) else 0,
        "latest_extra": int(latest.get("extra_not_expected", 0)) if len(coverage) else 0,
        "path": str(path),
    }


def benchmark_gate(metrics: pd.DataFrame, strategy_name: str = "Weekly Rank Portfolio") -> dict:
    if metrics.empty or strategy_name not in set(metrics.get("Name", [])):
        return {"status": "RESEARCH_ONLY", "reason": "No strategy metrics available"}
    row = metrics[metrics["Name"] == strategy_name].iloc[0]
    checks = []
    for benchmark in ["SPY", "QQQ"]:
        bench = metrics[metrics["Name"] == benchmark]
        if bench.empty:
            continue
        checks.append({
            "check": f"Beat {benchmark} CAGR",
            "passed": float(row["CAGR %"]) > float(bench["CAGR %"].iloc[0]),
            "evidence": f"{row['CAGR %']}% vs {float(bench['CAGR %'].iloc[0])}%",
        })
    checks.append({"check": "Sharpe >= 0.60", "passed": float(row["Sharpe"]) >= 0.60, "evidence": str(row["Sharpe"])})
    checks.append({"check": "Max DD <= 35%", "passed": float(row["Max DD %"]) <= 35, "evidence": f"{row['Max DD %']}%"})
    failed = [item for item in checks if not item["passed"]]
    if any("QQQ" in item["check"] for item in failed):
        status = "RESEARCH_ONLY"
    elif failed:
        status = "PROBATION"
    else:
        status = "APPROVED"
    return {
        "status": status,
        "reason": " | ".join(f"{item['check']}: {item['evidence']}" for item in failed) or "All benchmark gates passed",
        "checks": checks,
    }


def rank_snapshot_coverage(snapshots: pd.DataFrame, expected_universe: list[str]) -> pd.DataFrame:
    if snapshots.empty:
        return pd.DataFrame()
    expected = set(expected_universe)
    rows = []
    for as_of, group in snapshots.groupby("as_of"):
        tickers = set(group["ticker"])
        rows.append({
            "as_of": as_of,
            "snapshot_tickers": len(tickers),
            "expected_tickers": len(expected),
            "eligible": int(group.get("eligible", pd.Series([True] * len(group))).sum()),
            "missing_from_snapshot": len(expected - tickers),
            "extra_not_expected": len(tickers - expected),
        })
    return pd.DataFrame(rows).sort_values("as_of")


def run_weekly_rank_snapshot_backtest(
    universe: list[str],
    years: int = 3,
    rebalance: str = "M",
    top_n: int = 8,
    max_weight: float = 0.18,
    capital: float = 100_000,
    snapshots: pd.DataFrame | None = None,
) -> dict:
    frames = _prepared_frames(load_many(universe + ["SPY", "QQQ"]))
    price_matrix = _price_matrix({t: frames[t] for t in universe if t in frames}, years)
    if price_matrix.empty:
        return {"metrics": pd.DataFrame(), "equity_curve": pd.DataFrame(), "rebalance_log": pd.DataFrame(), "snapshots": pd.DataFrame(), "warnings": ["No price matrix"]}
    if snapshots is None or snapshots.empty:
        snapshots = build_weekly_rank_snapshots(universe, years=years, top_n=None, max_weight=max_weight, save=True)
    if snapshots.empty:
        return {"metrics": pd.DataFrame(), "equity_curve": pd.DataFrame(), "rebalance_log": pd.DataFrame(), "snapshots": snapshots, "warnings": ["No rank snapshots"]}

    snapshots = snapshots.copy()
    snapshots["as_of"] = pd.to_datetime(snapshots["as_of"])
    raw_returns = price_matrix.pct_change()
    returns = raw_returns.fillna(0)
    rebalance_dates = _rebalance_dates(returns.index, rebalance)
    current_weights = pd.Series(0.0, index=returns.columns)
    weights_by_date = {}
    log_rows = []
    for date in returns.index:
        if date in rebalance_dates:
            latest = _latest_snapshot(snapshots, date)
            current_weights = pd.Series(0.0, index=returns.columns)
            if not latest.empty:
                selected = latest[
                    (latest["ticker"].isin(returns.columns)) & (latest.get("eligible", True) == True)
                ].sort_values("rank").head(top_n)
                if not selected.empty:
                    weights = selected.set_index("ticker")["suggested_weight"].astype(float)
                    weights = _cap_series(weights / weights.sum(), max(max_weight, 1 / len(weights)))
                    current_weights.loc[weights.index] = weights
                    log_rows.append({
                        "date": date,
                        "snapshot_as_of": selected["as_of"].iloc[0],
                        "snapshot_universe": int(latest["ticker"].nunique()),
                        "snapshot_eligible": int(latest.get("eligible", pd.Series([True] * len(latest))).sum()),
                        "tickers": ", ".join(weights.index.tolist()),
                        "avg_rank": round(float(selected["rank"].mean()), 2),
                        "avg_score": round(float(selected["score"].mean()), 2),
                        "holdings": len(weights),
                    })
        weights_by_date[date] = current_weights.copy()

    weight_matrix = pd.DataFrame(weights_by_date).T.reindex(returns.index).fillna(0)
    strategy_returns = (weight_matrix.shift().fillna(0) * returns).sum(axis=1)
    equal_returns = raw_returns.mean(axis=1, skipna=True).fillna(0)
    curve = pd.DataFrame({
        "date": returns.index,
        "Weekly Rank Portfolio": capital * (1 + strategy_returns).cumprod(),
        "Universe Equal Weight": capital * (1 + equal_returns).cumprod(),
    })
    metrics = [_metrics("Weekly Rank Portfolio", strategy_returns, curve["Weekly Rank Portfolio"], years)]
    metrics.append(_metrics("Universe Equal Weight", equal_returns, curve["Universe Equal Weight"], years))
    for ticker in ["SPY", "QQQ"]:
        b = _single_returns(frames.get(ticker, pd.DataFrame()), years)
        if b.empty:
            continue
        aligned = b.reindex(returns.index).ffill().fillna(0)
        curve[ticker] = capital * (1 + aligned).cumprod()
        metrics.append(_metrics(ticker, aligned, curve[ticker], years))
    metric_df = pd.DataFrame(metrics)
    metric_df["Beat SPY"] = _beat(metric_df, "SPY")
    metric_df["Beat QQQ"] = _beat(metric_df, "QQQ")
    return {
        "metrics": metric_df,
        "equity_curve": curve,
        "rebalance_log": pd.DataFrame(log_rows),
        "snapshots": snapshots,
        "warnings": _warnings(metric_df),
        "method": "weekly_rank_snapshot_no_lookahead",
    }


def _returns_matrix(frames: dict[str, pd.DataFrame], years: int) -> pd.DataFrame:
    series = []
    cutoff = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    for ticker, df in frames.items():
        if df.empty:
            continue
        data = df.copy()
        data["date"] = pd.to_datetime(data["date"])
        data = data[data["date"] >= cutoff]
        if len(data) < 120:
            continue
        series.append(data.set_index("date")["close"].pct_change().rename(ticker))
    if not series:
        return pd.DataFrame()
    return pd.concat(series, axis=1).dropna()


def _prepared_frames(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = {}
    for ticker, df in frames.items():
        if df.empty:
            continue
        data = df.copy()
        data["date"] = pd.to_datetime(data["date"])
        data = data.sort_values("date").drop_duplicates("date")
        out[ticker] = ensure_indicators(data)
    return out


def _price_matrix(frames: dict[str, pd.DataFrame], years: int) -> pd.DataFrame:
    cutoff = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    series = []
    for ticker, df in frames.items():
        data = df[df["date"] >= cutoff]
        if len(data) < 120:
            continue
        series.append(data.set_index("date")["close"].rename(ticker))
    if not series:
        return pd.DataFrame()
    return pd.concat(series, axis=1).ffill().dropna(how="all").dropna(axis=1, thresh=120)


def _rebalance_dates(index: pd.DatetimeIndex, rebalance: str) -> set[pd.Timestamp]:
    dates = pd.Series(index=index, data=index)
    if rebalance == "W":
        iso = dates.index.isocalendar()
        grouped = dates.groupby([iso.year, iso.week]).first()
    elif rebalance == "Q":
        grouped = dates.groupby([dates.index.year, dates.index.quarter]).first()
    else:
        grouped = dates.groupby([dates.index.year, dates.index.month]).first()
    return set(pd.to_datetime(grouped.values))


def _rank_point_in_time(frames: dict[str, pd.DataFrame], universe: list[str], date: pd.Timestamp, min_history: int, include_ineligible: bool = False) -> pd.DataFrame:
    rows = []
    for ticker in universe:
        df = frames.get(ticker, pd.DataFrame())
        if df.empty:
            if include_ineligible:
                rows.append(_empty_ineligible_row(ticker, "missing_local_data"))
            continue
        hist = df[df["date"] <= date].copy()
        if len(hist) < min_history:
            if include_ineligible:
                rows.append(_ineligible_row(ticker, hist, "insufficient_history") if not hist.empty else _empty_ineligible_row(ticker, "no_history"))
            continue
        hist = ensure_indicators(hist)
        last = hist.iloc[-1]
        price = float(last["close"])
        ma50 = float(last.get("ma50", np.nan))
        ma200 = float(last.get("ma200", np.nan))
        mom20 = float(last.get("mom20", 0) or 0)
        vol20 = float(last.get("vol20", 0) or 0)
        rsi = float(last.get("rsi", 50) or 50)
        avg_dollar_volume = float((hist["close"] * hist["volume"]).tail(20).mean())
        eligible = True
        reason = "eligible"
        if price < 5:
            eligible, reason = False, "below_min_price"
        elif avg_dollar_volume < 5_000_000:
            eligible, reason = False, "below_min_liquidity"
        elif np.isnan(ma50) or np.isnan(ma200):
            eligible, reason = False, "missing_ma"
        if not eligible and not include_ineligible:
            continue
        trend_points = (35 if price > ma200 else 0) + (25 if price > ma50 else 0)
        momentum_points = max(0, min(25, mom20 * 250))
        rsi_points = 10 if 40 <= rsi <= 70 else 4 if 30 <= rsi < 40 or 70 < rsi <= 78 else 0
        liquidity_points = 8 if avg_dollar_volume >= 50_000_000 else 4
        vol_penalty = min(20, max(0, (vol20 - 0.35) * 40))
        score = max(0, min(100, trend_points + momentum_points + rsi_points + liquidity_points - vol_penalty)) if eligible else 0
        rows.append({
            "ticker": ticker,
            "score": score,
            "price": price,
            "mom20": mom20,
            "vol20": vol20,
            "eligible": eligible,
            "coverage_reason": reason,
        })
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["eligible", "score", "mom20"], ascending=[False, False, False])


def _ineligible_row(ticker: str, hist: pd.DataFrame, reason: str) -> dict:
    last = hist.iloc[-1]
    return {
        "ticker": ticker,
        "score": 0.0,
        "price": float(last.get("close", 0) or 0),
        "mom20": 0.0,
        "vol20": 0.0,
        "eligible": False,
        "coverage_reason": reason,
    }


def _empty_ineligible_row(ticker: str, reason: str) -> dict:
    return {
        "ticker": ticker,
        "score": 0.0,
        "price": 0.0,
        "mom20": 0.0,
        "vol20": 0.0,
        "eligible": False,
        "coverage_reason": reason,
    }


def _snapshot_calendar(frames: dict[str, pd.DataFrame], years: int) -> list[pd.Timestamp]:
    cutoff = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    indexes = []
    for df in frames.values():
        if df.empty:
            continue
        dates = pd.to_datetime(df["date"])
        dates = dates[dates >= cutoff]
        if not dates.empty:
            indexes.append(pd.DatetimeIndex(dates))
    if not indexes:
        return []
    combined = indexes[0]
    for idx in indexes[1:]:
        combined = combined.union(idx)
    return sorted(_rebalance_dates(combined.sort_values(), "W"))


def _snapshot_weights(eligible: pd.DataFrame, max_weight: float) -> pd.Series:
    if eligible.empty:
        return pd.Series(dtype=float)
    raw = eligible.set_index("ticker")["score"].clip(lower=1)
    return _cap_series(raw / raw.sum(), max(max_weight, 1 / len(raw)))


def _cap_series(weights: pd.Series, max_weight: float) -> pd.Series:
    out = weights.copy()
    for _ in range(5):
        out = out.clip(upper=max_weight)
        out = out / out.sum()
    return out


def _rank_bucket(rank: int) -> str:
    if rank <= 5:
        return "TOP_5"
    if rank <= 10:
        return "TOP_10"
    if rank <= 20:
        return "TOP_20"
    return "WATCH"


def _latest_snapshot(snapshots: pd.DataFrame, date: pd.Timestamp) -> pd.DataFrame:
    available = snapshots[snapshots["as_of"] <= date]
    if available.empty:
        return pd.DataFrame()
    latest_date = available["as_of"].max()
    return available[available["as_of"] == latest_date].copy()


def _single_returns(df: pd.DataFrame, years: int) -> pd.Series:
    if df.empty:
        return pd.Series(dtype=float)
    cutoff = pd.Timestamp.today().normalize() - pd.DateOffset(years=years)
    data = df.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data[data["date"] >= cutoff]
    if len(data) < 120:
        return pd.Series(dtype=float)
    return data.set_index("date")["close"].pct_change().rename("return").dropna()


def _aligned_weights(columns: list[str], weights: dict[str, float]) -> np.ndarray:
    raw = np.array([float(weights.get(col, 0)) for col in columns])
    if raw.sum() == 0:
        return np.repeat(1 / len(columns), len(columns))
    return raw / raw.sum()


def _metrics(name: str, returns: pd.Series, equity: pd.Series, years: int) -> dict:
    total_return = float(equity.iloc[-1] / equity.iloc[0] - 1)
    if isinstance(returns.index, pd.DatetimeIndex) and len(returns.index) > 1:
        periods = max((returns.index[-1] - returns.index[0]).days / 365.25, 0.01)
    else:
        periods = max(len(returns) / 252, 0.01)
    cagr = float((equity.iloc[-1] / equity.iloc[0]) ** (1 / periods) - 1)
    vol = float(returns.std() * np.sqrt(252))
    sharpe = float((returns.mean() / returns.std()) * np.sqrt(252)) if returns.std() else 0.0
    max_dd = _max_drawdown(equity)
    return {
        "Name": name,
        "Total Return %": round(total_return * 100, 2),
        "CAGR %": round(cagr * 100, 2),
        "Annual Vol %": round(vol * 100, 2),
        "Sharpe": round(sharpe, 2),
        "Max DD %": round(max_dd * 100, 2),
        "Years": round(periods, 2),
    }


def _max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    return abs(float((equity / peak - 1).min()))


def _beat(metrics: pd.DataFrame, benchmark: str) -> list[bool | None]:
    if benchmark not in set(metrics["Name"]):
        return [None for _ in range(len(metrics))]
    bench = float(metrics.loc[metrics["Name"] == benchmark, "CAGR %"].iloc[0])
    return [float(value) > bench for value in metrics["CAGR %"]]


def _warnings(metrics: pd.DataFrame) -> list[str]:
    warnings = []
    portfolio = metrics[metrics["Name"].astype(str).str.contains("Portfolio", na=False)]
    if portfolio.empty:
        return ["Portfolio metrics unavailable"]
    row = portfolio.iloc[0]
    if row["Sharpe"] < 0.6:
        warnings.append("Portfolio Sharpe below 0.60")
    if row["Max DD %"] > 35:
        warnings.append("Portfolio max drawdown above 35%")
    for benchmark in ["SPY", "QQQ"]:
        bench = metrics[metrics["Name"] == benchmark]
        if not bench.empty and float(row["CAGR %"]) < float(bench["CAGR %"].iloc[0]):
            warnings.append(f"Portfolio CAGR did not beat {benchmark}")
    return warnings
