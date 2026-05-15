import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backtesting.engine import run_backtest
from backtesting.portfolio import benchmark_gate, load_rank_snapshots, rank_snapshot_coverage, rank_snapshot_status, run_rolling_point_in_time_backtest, run_static_portfolio_backtest, run_weekly_rank_snapshot_backtest
from backtesting.validation import approval_report, benchmark_returns, parameter_sensitivity, walk_forward
from core.config import CONFIG_PATH, EXAMPLE_CONFIG_PATH, ROOT, load_config
from core.runtime import git_commit, optional_dependency_status
from execution.audit import read_audit, record_paper_intent
from execution.guardrails import preview_order
from market_data.cache import available_tickers, load_many, load_price_data, quality_report
from market_data.diagnostics import candidate_diagnostics, diagnostic_table
from market_data.fundamentals import get_fundamental_snapshot, headlines_table, snapshot_table
from market_data.fundamentals import cached_snapshot, score_fundamental_snapshot
from market_data.providers.download import download_price_history
from market_data.providers.ibkr import ibkr_status
from market_data.providers.social import cached_social_heat, get_social_heat, social_cache_status, social_heat_table
from market_data.providers.universe import (
    load_universe_cache,
    local_coverage_table,
    refresh_universe_cache,
    universe_status,
)
from market_data.pipeline import latest_pipeline_runs, run_market_data_pipeline
from market_data.screener import run_market_screener
from market_data.scoring import market_regime, rank_universe, score_stock
from market_data.universe_filter import (
    build_working_universe,
    clear_universe_filter_cache,
    download_candidates,
    screener_tickers_from_working_universe,
    universe_filter_summary,
)
from portfolio.optimizer import build_portfolio_plan, build_watchlist_portfolio, portfolio_plan_table, rebalance_table
from reports.daily import build_daily_report, list_reports, save_daily_report
from strategies.registry import all_strategies, visible_strategies
from ui.components import compact_table, metric_row, status_pill


@st.cache_data(ttl=900, show_spinner=False)
def _cached_today_screener(tickers: tuple[str, ...]) -> pd.DataFrame:
    return run_market_screener(list(tickers), enrich_top_n=0, enrich_social_top_n=0)


def page_today(state: dict) -> None:
    st.header("Today")
    with st.expander("Market Data Pipeline", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        refresh_universe = c1.checkbox("Universe", value=False)
        refresh_social = c2.checkbox("Social", value=True)
        update_prices = c3.checkbox("Prices", value=True)
        max_symbols = c4.number_input("Max symbols", min_value=10, max_value=500, value=min(250, max(10, len(state["universe"]))), step=10)
        c5, c6, c7 = st.columns(3)
        exception_limit = c5.number_input("Exception downloads", min_value=0, max_value=100, value=25, step=5)
        enrich_top_n = c6.number_input("Enrich top N", min_value=0, max_value=50, value=20, step=5)
        enrich_social_top_n = c7.number_input("Social top N", min_value=0, max_value=100, value=40, step=10)
        if st.button("Run Market Refresh", type="primary"):
            with st.spinner("Refreshing universe, prices, social heat, fundamentals, screener, and daily report..."):
                summary = run_market_data_pipeline(
                    refresh_universe=refresh_universe,
                    refresh_social=refresh_social,
                    update_prices=update_prices,
                    download_exception_limit=int(exception_limit),
                    max_price_symbols=int(max_symbols),
                    enrich_top_n=int(enrich_top_n),
                    enrich_social_top_n=int(enrich_social_top_n),
                )
            st.session_state["pipeline_summary"] = summary
            st.session_state["screener_results"] = pd.DataFrame(summary.get("top", []))
            st.cache_data.clear()
            st.success(f"Pipeline completed in {summary['elapsed_seconds']}s")
        summary = st.session_state.get("pipeline_summary")
        if summary:
            metric_row([
                ("Scorable", str(summary.get("scorable_symbols", 0)), None),
                ("Screener Rows", str(summary.get("screener_rows", 0)), None),
                ("Price Success", str(summary.get("price_success", 0)), None),
                ("Price Failed", str(len(summary.get("price_failed", []))), None),
            ])
            compact_table(pd.DataFrame(summary.get("top", [])), 260)
            portfolio_summary = summary.get("portfolio", {})
            if portfolio_summary:
                st.markdown("**V5.3 Target Portfolio**")
                compact_table(pd.DataFrame([
                    {"Ticker": ticker, "Target Weight": weight}
                    for ticker, weight in portfolio_summary.get("target_weights", {}).items()
                ]), 220)
                backtest_rows = portfolio_summary.get("backtest", [])
                if backtest_rows:
                    st.markdown("**V5.4 Portfolio Backtest**")
                    compact_table(pd.DataFrame(backtest_rows), 220)
            if summary.get("price_failed"):
                st.warning("Failed downloads: " + ", ".join(row.get("ticker", "") for row in summary["price_failed"]))

    frames = load_many(state["universe"] + ["SPY", "QQQ"])
    regime = market_regime(frames)
    ranked = rank_universe({t: frames[t] for t in state["universe"] if t in frames})
    auto_screener = _cached_today_screener(tuple(state["universe"]))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Market Regime", regime["state"], f"{regime['risk_points']}/{regime['max_points']} checks")
    c2.metric("Universe", f"{len(state['universe'])} tickers")
    c3.metric("Top Composite", f"{auto_screener['composite_score'].max():.1f}" if not auto_screener.empty else "-")
    c4.metric("Data Files", f"{len(available_tickers())}")

    st.subheader("Top Opportunities")
    screener_results = st.session_state.get("screener_results", pd.DataFrame())
    if not screener_results.empty and "ticker" in screener_results.columns and "composite_score" in screener_results.columns:
        st.caption("Using latest Screener results. Re-run Screener for fresh multi-factor ranking.")
        source_results = screener_results
    else:
        st.caption("Auto-ranked from the filtered market universe with local prices and cached provider context.")
        source_results = auto_screener

    if not source_results.empty:
        show = source_results[[
            "rank", "ticker", "composite_score", "technical_score", "valuation_score",
            "fundamentals_score", "volume_pressure_score", "social_heat_score",
            "confidence_score", "decision_gate", "trend", "data_status", "thesis",
        ]].head(10)
    else:
        st.caption("Fallback: lightweight technical ranking.")
        show = ranked[["rank", "ticker", "score", "trend", "price", "momentum_20d", "volatility_20d", "thesis"]].head(10)
    compact_table(show, 320)

    st.subheader("Risk Alerts")
    alerts = []
    for _, row in ranked.head(12).iterrows():
        if row.get("warnings"):
            alerts.append({"Ticker": row["ticker"], "Warnings": ", ".join(row["warnings"])})
    compact_table(pd.DataFrame(alerts), 180)

    st.subheader("Daily Report")
    plan = build_watchlist_portfolio(auto_screener)
    report_text = build_daily_report(
        regime,
        auto_screener if not auto_screener.empty else ranked,
        {
            "holdings": len(plan.tickers),
            "annual_volatility": plan.expected_risk.get("annual_volatility", 0),
            "avg_correlation": plan.expected_risk.get("avg_correlation", 0),
            "target_weights": plan.target_weights,
        },
    )
    if st.button("Generate Daily Report"):
        path = save_daily_report(report_text)
        st.success(f"Saved report: {path}")
        st.session_state["daily_report_text"] = report_text
    with st.expander("Preview Report", expanded=False):
        st.markdown(st.session_state.get("daily_report_text", report_text))


def page_screener(state: dict) -> None:
    st.header("Full-Market Screener")
    st.caption("V4 uses a cache-backed universe and explicit provider enrichment. External data is loaded only when you request it.")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        source = st.selectbox(
            "Universe Source",
            ["V4 filtered tradable universe", "All local market", "V4 universe cache with local data", "Sidebar universe"],
        )
    with c2:
        min_score = st.slider("Min composite", 0, 100, 0, 5)
    with c3:
        enrich_top_n = st.slider("Enrich fundamentals top N", 0, 20, 0, 1)
    with c4:
        max_rows = st.number_input("Show rows", 10, 100, 30, 5)

    c5, c6 = st.columns([1, 3])
    with c5:
        enrich_social_top_n = st.slider("Enrich social top N", 0, 30, 0, 1)
    with c6:
        if st.button("Refresh V4 Universe Cache"):
            with st.spinner("Refreshing SEC/Nasdaq/local universe cache..."):
                universe_df, warnings = refresh_universe_cache(include_network=True)
            st.success(f"Universe cache refreshed: {len(universe_df)} symbols")
            if warnings:
                st.warning(" | ".join(warnings))

    if source == "V4 filtered tradable universe":
        tickers = screener_tickers_from_working_universe()
    elif source == "All local market":
        tickers = available_tickers()
    elif source == "V4 universe cache with local data":
        tickers = load_universe_cache(only_local=True)["symbol"].tolist()
    else:
        tickers = state["universe"]
    st.caption(f"Candidate universe: {len(tickers)} symbols")
    if st.button("Run Screener", type="primary"):
        with st.spinner("Running local market screener..."):
            st.session_state["screener_results"] = run_market_screener(
                tickers,
                enrich_top_n=enrich_top_n,
                enrich_social_top_n=enrich_social_top_n,
                min_composite=min_score,
            )

    results = st.session_state.get("screener_results", pd.DataFrame())
    if results.empty:
        st.info("Run the screener to rank local market candidates.")
        return

    metric_row([
        ("Candidates", str(len(results)), None),
        ("Top Composite", f"{results['composite_score'].max():.1f}", None),
        ("Actionable", str((results["decision_gate"] == "ACTIONABLE_WATCHLIST").sum()), None),
        ("External Enriched", str((results["data_status"] != "technical_only").sum()), None),
        ("Social Loaded", str((results["social_heat_score"] != 50.0).sum()), None),
    ])
    display_cols = [
        "rank", "ticker", "composite_score", "technical_score", "valuation_score",
        "fundamentals_score", "earnings_score", "news_score",
        "volume_pressure_score", "institutional_flow_score", "social_heat_score",
        "confidence_score", "decision_gate", "missing_factors", "quality_flags",
        "price", "trend", "data_status", "thesis",
    ]
    compact_table(results[display_cols].head(int(max_rows)), 520)

    with st.expander("Quality Gates", expanded=False):
        gate_counts = results["decision_gate"].value_counts().reset_index()
        gate_counts.columns = ["Gate", "Count"]
        compact_table(gate_counts, 160)
        review_cols = ["rank", "ticker", "composite_score", "confidence_score", "decision_gate", "missing_factors", "quality_flags"]
        compact_table(results[review_cols].head(30), 360)

    with st.expander("Score Method", expanded=False):
        st.markdown(
            """
- **Technical**: trend, MA50/MA200, 20-day momentum, RSI, volatility penalty.
- **Valuation**: forward P/E and price/book when external data is loaded.
- **Fundamentals**: revenue growth, margins, and debt when external data is loaded.
- **Earnings**: earnings growth when external data is loaded.
- **News**: recent headline availability and recommendation key when external data is loaded.
- **Volume Pressure**: local volume/price pressure proxy from parquet data.
- **Institutional Flow**: reported institutional ownership blended with volume pressure when available.
- **Social Heat**: ApeWisdom trend score when loaded; neutral when not loaded.
            """
        )

    with st.expander("Working Universe Filter", expanded=False):
        summary = universe_filter_summary()
        metric_row([
            ("Working Symbols", str(summary["working_symbols"]), None),
            ("Local Scorable", str(summary["local_symbols"]), None),
            ("Download Candidates", str(summary["download_candidates"]), None),
            ("Exceptions", str(summary["exceptions"]), None),
        ])
        compact_table(build_working_universe(True).head(60), 360)

    with st.expander("Download Exception Candidates", expanded=False):
        candidates = download_candidates(40)
        if candidates.empty:
            st.info("No social/theme exception candidates need local price data right now.")
        else:
            compact_table(candidates[[
                "symbol", "name", "reason", "social_score", "social_mentions", "theme_exception",
            ]], 260)
            symbols = candidates["symbol"].tolist()
            selected = st.selectbox("Candidate", symbols)
            provider = st.selectbox("Price Provider", ["yfinance", "ibkr"])
            if st.button("Download Selected Candidate"):
                with st.spinner(f"Downloading {selected} via {provider}..."):
                    result = download_price_history(selected, source=provider)
                if result.get("available"):
                    clear_universe_filter_cache()
                    st.cache_data.clear()
                    st.success(f"Saved {result['rows']} rows to {result['path']}")
                else:
                    st.error(result.get("message", "Download failed"))


def page_single_stock(state: dict) -> None:
    st.header("Single Stock")
    tickers = available_tickers()
    ticker = st.selectbox("Ticker", tickers, index=tickers.index(state["ticker"]) if state["ticker"] in tickers else 0)
    df = load_price_data(ticker)
    report = quality_report(ticker, df)
    score = score_stock(ticker, df)

    if score is None:
        st.error("Not enough data for this ticker.")
        return

    metric_row([
        ("Price", f"${score.price:,.2f}", None),
        ("Score", f"{score.score:.1f}/100", score.trend),
        ("20D Momentum", f"{score.momentum_20d:.2f}%", None),
        ("20D Vol", f"{score.volatility_20d:.1f}%", None),
    ])
    st.info(score.thesis)
    if score.warnings:
        st.warning(" | ".join(score.warnings))

    fig = go.Figure()
    plot_df = df.tail(260)
    fig.add_trace(go.Candlestick(x=plot_df["date"], open=plot_df["open"], high=plot_df["high"], low=plot_df["low"], close=plot_df["close"], name=ticker))
    fig.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["ma50"], name="MA50", line=dict(width=1.5)))
    fig.add_trace(go.Scatter(x=plot_df["date"], y=plot_df["ma200"], name="MA200", line=dict(width=1.5)))
    fig.update_layout(height=520, template="plotly_dark", margin=dict(l=0, r=0, t=30, b=0), xaxis_rangeslider_visible=False)
    st.plotly_chart(fig, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Setup")
        stop = score.price * 0.92
        target = score.price * 1.18
        st.write(f"Entry zone: current price or pullback toward MA50")
        st.write(f"Stop: ${stop:,.2f}")
        st.write(f"Target: ${target:,.2f}")
        st.write("Invalidation: close below MA200 or factor score below 45")
    with c2:
        st.subheader("Data Quality")
        st.write(report.__dict__)

    st.subheader("Benchmark Context")
    benchmarks = {b: load_price_data(b) for b in state["config"].get("benchmarks", ["SPY", "QQQ"])}
    benchmark_df = benchmark_returns(df, benchmarks)
    compact_table(benchmark_df, 220)

    st.subheader("Fundamentals, Valuation, Earnings, News & Flow")
    st.caption("External snapshot is loaded on demand and cached for 24 hours. The app remains usable without it.")
    c1, c2 = st.columns(2)
    with c1:
        load_external = st.button("Load External Snapshot")
    with c2:
        load_social = st.button("Load Social Heat")
    if load_external:
        with st.spinner(f"Loading external snapshot for {ticker}..."):
            st.session_state[f"snapshot_{ticker}"] = get_fundamental_snapshot(ticker, refresh=True)
    if load_social:
        with st.spinner(f"Loading social heat for {ticker}..."):
            st.session_state[f"social_{ticker}"] = get_social_heat(ticker, refresh=True)
    snapshot = st.session_state.get(f"snapshot_{ticker}")
    social = st.session_state.get(f"social_{ticker}")
    diagnostic_snapshot = snapshot or cached_snapshot(ticker)
    diagnostic_social = social or cached_social_heat(ticker)
    factor_scores = score_fundamental_snapshot(diagnostic_snapshot)
    diagnostics = candidate_diagnostics(df, score, diagnostic_snapshot, factor_scores, diagnostic_social, score.score)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Fundamental Snapshot**")
        compact_table(snapshot_table(snapshot), 360)
    with c2:
        st.markdown("**Recent Headlines**")
        compact_table(headlines_table(snapshot), 360)

    volume_ratio = float(df['volume'].iloc[-1] / df['volume'].rolling(20).mean().iloc[-1])
    price_return_5d = float(df['close'].pct_change(5).iloc[-1] * 100)
    ownership = getattr(snapshot, "institutional_ownership", None) if snapshot else None
    flow_df = pd.DataFrame([{
        "Metric": "Volume ratio vs 20D average",
        "Value": f"{volume_ratio:.2f}x",
    }, {
        "Metric": "5D price return",
        "Value": f"{price_return_5d:.2f}%",
    }, {
        "Metric": "Volume pressure proxy",
        "Value": "Positive" if volume_ratio > 1 and price_return_5d > 0 else "Neutral/Negative",
    }, {
        "Metric": "Reported institutional ownership",
        "Value": "-" if ownership is None else f"{ownership:.2f}",
    }])
    st.markdown("**Flow & Social Context**")
    compact_table(flow_df, 160)
    compact_table(pd.DataFrame([social]) if social else pd.DataFrame(), 160)

    st.markdown("**V5.2 Quality Gate**")
    compact_table(diagnostic_table({
        **diagnostics,
        "composite_score": score.score,
        "data_status": factor_scores["data_status"],
    }), 180)


def page_portfolio(state: dict) -> None:
    st.header("Portfolio")
    frames = load_many(state["universe"])
    cfg = load_config()
    mode = st.radio("Construction", ["Gated Watchlist", "Technical Score"], horizontal=True)
    max_weight = st.slider("Max position weight", 0.05, 0.30, 0.15, 0.01)
    top_n = st.slider("Number of holdings", 3, min(15, max(3, len(state["universe"]))), 8)
    min_confidence = st.slider("Min confidence", 50, 100, 70, 5)
    portfolio_value = st.number_input(
        "Portfolio value",
        min_value=1000,
        value=int(cfg.get("portfolio", {}).get("default_value", 100000)),
        step=10000,
    )
    screener_results = st.session_state.get("screener_results", pd.DataFrame())
    if screener_results.empty or "decision_gate" not in screener_results.columns:
        screener_results = _cached_today_screener(tuple(state["universe"]))
    if mode == "Gated Watchlist":
        plan = build_watchlist_portfolio(screener_results, max_weight=max_weight, top_n=top_n, min_confidence=min_confidence)
    else:
        plan = build_portfolio_plan(frames, max_weight=max_weight, top_n=top_n)

    metric_row([
        ("Optimizer", plan.optimizer, None),
        ("Holdings", str(len(plan.tickers)), None),
        ("Annual Vol", f"{plan.expected_risk.get('annual_volatility', 0):.1f}%", None),
        ("Diversification", f"{plan.expected_risk.get('diversification', 0):.1f}%", None),
    ])
    if plan.warnings:
        st.warning(" | ".join(plan.warnings))

    weights = portfolio_plan_table(plan, screener_results) if mode == "Gated Watchlist" else pd.DataFrame([{"Ticker": k, "Target Weight": v} for k, v in plan.target_weights.items()])
    st.subheader("Target Allocation")
    compact_table(weights, 260)

    fig = go.Figure(go.Pie(labels=list(plan.target_weights), values=list(plan.target_weights.values()), hole=0.45))
    fig.update_layout(height=360, template="plotly_dark", margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Rebalance Preview")
    current_weights = cfg.get("portfolio", {}).get("current_weights", {})
    editable_current = pd.DataFrame(
        [{"Ticker": k, "Current Weight": v} for k, v in current_weights.items()]
        or [{"Ticker": t, "Current Weight": 0.0} for t in plan.tickers]
    )
    edited = st.data_editor(editable_current, use_container_width=True, hide_index=True, num_rows="dynamic")
    current = {
        str(row["Ticker"]).upper(): float(row["Current Weight"])
        for _, row in edited.dropna(subset=["Ticker"]).iterrows()
    }
    compact_table(rebalance_table(plan.target_weights, current, portfolio_value), 320)

    st.subheader("Portfolio Backtest")
    years = st.slider("Backtest / snapshot years", 1, 7, 3)
    bt_mode = st.radio("Backtest mode", ["Weekly Rank Snapshot", "Rolling No-Lookahead", "Static Current Basket"], horizontal=True)
    rebalance = st.selectbox("Rebalance", ["M", "Q"], format_func=lambda x: "Monthly" if x == "M" else "Quarterly")
    if st.button("Run Portfolio Backtest", disabled=not bool(plan.target_weights)):
        if bt_mode == "Rolling No-Lookahead":
            st.session_state["portfolio_backtest"] = run_rolling_point_in_time_backtest(
                state["universe"],
                years=years,
                rebalance=rebalance,
                top_n=top_n,
                max_weight=max_weight,
                capital=portfolio_value,
            )
        elif bt_mode == "Weekly Rank Snapshot":
            st.session_state["portfolio_backtest"] = run_weekly_rank_snapshot_backtest(
                state["universe"],
                years=years,
                rebalance=rebalance,
                top_n=top_n,
                max_weight=max_weight,
                capital=portfolio_value,
            )
        else:
            st.session_state["portfolio_backtest"] = run_static_portfolio_backtest(plan.target_weights, years=years, capital=portfolio_value)
    backtest = st.session_state.get("portfolio_backtest")
    if backtest:
        method = backtest.get("method", "static_current_basket")
        st.caption(f"Method: {method}. Rolling mode rebuilds rank and weights using only price data available at each rebalance date.")
        if backtest.get("warnings"):
            st.warning(" | ".join(backtest["warnings"]))
        compact_table(backtest.get("metrics", pd.DataFrame()), 220)
        strategy_name = "Weekly Rank Portfolio" if bt_mode == "Weekly Rank Snapshot" else "Rolling Portfolio" if bt_mode == "Rolling No-Lookahead" else "Portfolio"
        gate = benchmark_gate(backtest.get("metrics", pd.DataFrame()), strategy_name)
        st.markdown("**Benchmark Gate**")
        st.metric("Status", gate["status"])
        st.caption(gate["reason"])
        compact_table(pd.DataFrame(gate.get("checks", [])), 180)
        rebalance_log = backtest.get("rebalance_log", pd.DataFrame())
        if rebalance_log is not None and not rebalance_log.empty:
            with st.expander("Rebalance Log", expanded=False):
                compact_table(rebalance_log.tail(24), 320)
        snapshots = backtest.get("snapshots", pd.DataFrame())
        if snapshots is not None and not snapshots.empty:
            with st.expander("Weekly Rank Snapshots", expanded=False):
                st.caption(f"Snapshots: {len(snapshots)} rows across {snapshots['as_of'].nunique()} weeks")
                coverage = rank_snapshot_coverage(snapshots, state["universe"])
                if not coverage.empty:
                    st.markdown("**Coverage**")
                    compact_table(coverage.tail(12), 240)
                compact_table(snapshots.tail(40), 360)
        curve = backtest.get("equity_curve", pd.DataFrame())
        if not curve.empty:
            fig_bt = go.Figure()
            for col in curve.columns:
                if col != "date":
                    fig_bt.add_trace(go.Scatter(x=curve["date"], y=curve[col], name=col))
            fig_bt.update_layout(height=420, template="plotly_dark", margin=dict(l=0, r=0, t=30, b=0))
            st.plotly_chart(fig_bt, use_container_width=True)


def page_strategy_lab(state: dict) -> None:
    st.header("Strategy Lab")
    mode = st.radio("Strategy workflow", ["Registry", "Backtest", "Walk-Forward", "Parameter Sensitivity"], horizontal=True)
    specs = all_strategies()
    registry = pd.DataFrame([s.__dict__ for s in specs])
    if mode == "Registry":
        compact_table(registry[["strategy_id", "name", "status", "entry_rule", "exit_rule", "risk_rule", "notes"]], 360)
        return

    visible = visible_strategies()
    strategy = st.selectbox("Strategy", visible, format_func=lambda s: f"{s.name} ({s.status})")
    ticker = st.selectbox("Ticker", available_tickers(), index=available_tickers().index(state["ticker"]) if state["ticker"] in available_tickers() else 0)
    capital = st.number_input("Capital", value=100000, step=10000)
    df = load_price_data(ticker)

    if mode == "Backtest" and st.button("Run Backtest", type="primary"):
        result = run_backtest(df, ticker, strategy.strategy_id, capital)
        st.session_state["last_backtest"] = result

    if mode == "Walk-Forward":
        window_years = st.slider("Window years", 2, 5, 3)
        if st.button("Run Walk-Forward", type="primary"):
            st.session_state["walk_forward"] = walk_forward(df, ticker, strategy.strategy_id, capital, window_years)
        compact_table(st.session_state.get("walk_forward", pd.DataFrame()), 420)
        return

    if mode == "Parameter Sensitivity":
        if st.button("Run Parameter Sensitivity", type="primary"):
            st.session_state["sensitivity"] = parameter_sensitivity(df, ticker, strategy.strategy_id, capital)
        compact_table(st.session_state.get("sensitivity", pd.DataFrame()), 420)
        return

    result = st.session_state.get("last_backtest")
    if result and mode == "Backtest":
        status_pill("Validation", result.status)
        metric_row([
            ("Total Return", f"{result.total_return:.1f}%", f"B&H {result.benchmark.get('buy_hold_return', 0):.1f}%"),
            ("CAGR", f"{result.cagr:.1f}%", f"B&H {result.benchmark.get('buy_hold_cagr', 0):.1f}%"),
            ("Sharpe", f"{result.sharpe:.2f}", None),
            ("Max DD", f"{result.max_drawdown:.1f}%", None),
        ])
        if result.warnings:
            st.warning(" | ".join(result.warnings))
        gates = approval_report({
            "total_return": result.total_return,
            "buy_hold_return": result.benchmark.get("buy_hold_return", 0),
            "sharpe": result.sharpe,
            "max_drawdown": result.max_drawdown,
        })
        st.subheader("Approval Gates")
        compact_table(gates, 180)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=result.equity_curve["date"], y=result.equity_curve["equity"], name="Strategy"))
        fig.add_trace(go.Scatter(x=result.equity_curve["date"], y=result.equity_curve["buy_hold"], name="Buy & Hold"))
        fig.update_layout(height=420, template="plotly_dark", margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig, use_container_width=True)
        st.subheader("Trades")
        compact_table(result.trades, 260)


def page_execution(state: dict) -> None:
    st.header("Execution")
    st.caption("Paper preview only in this MVP. Live order routing is intentionally disabled.")
    ticker = st.selectbox("Symbol", available_tickers(), index=available_tickers().index(state["ticker"]) if state["ticker"] in available_tickers() else 0)
    df = load_price_data(ticker)
    price = float(df["close"].iloc[-1]) if not df.empty else 0.0
    c1, c2, c3 = st.columns(3)
    side = c1.selectbox("Side", ["BUY", "SELL"])
    qty = c2.number_input("Quantity", min_value=1, value=10)
    portfolio_value = c3.number_input("Portfolio Value", min_value=1000, value=100000, step=10000)
    preview = preview_order(ticker, side, qty, price, portfolio_value)

    metric_row([
        ("Last Price", f"${price:,.2f}", None),
        ("Est. Notional", f"${preview.estimated_notional:,.0f}", None),
        ("Paper Approved", "Yes" if preview.approved_for_paper else "No", None),
        ("Live Approved", "No", None),
    ])
    compact_table(pd.DataFrame(preview.risk_checks), 220)
    if st.button("Record Paper Intent", disabled=not preview.approved_for_paper):
        path = record_paper_intent(preview)
        st.success(f"Paper intent recorded: {path}")
    st.subheader("Recent Paper Audit")
    compact_table(read_audit(20), 260)


def page_system(state: dict) -> None:
    st.header("System")
    cfg = load_config()
    metric_row([
        ("Git Commit", git_commit(ROOT), None),
        ("Local Config", "Found" if CONFIG_PATH.exists() else "Using defaults", None),
        ("Data Files", str(len(available_tickers())), None),
        ("Mode", cfg["execution"].get("mode", "paper"), None),
    ])

    st.subheader("Optional Framework Adapters")
    compact_table(pd.DataFrame(optional_dependency_status()), 300)

    st.subheader("V4 Data Layer")
    compact_table(pd.DataFrame([universe_status(), social_cache_status()]), 180)
    st.markdown("**Tradable Universe Filter**")
    compact_table(pd.DataFrame([universe_filter_summary()]), 120)
    compact_table(local_coverage_table(25), 300)
    social_df = social_heat_table(20)
    if not social_df.empty:
        st.markdown("**Cached Social Heat**")
        compact_table(social_df, 240)

    st.subheader("IBKR / TWS Data Provider")
    compact_table(pd.DataFrame([ibkr_status()]), 160)
    st.caption("IBKR historical data is manual-only. TWS or IB Gateway must be running with API enabled before using the download provider.")

    st.subheader("V5 Pipeline Runs")
    runs = latest_pipeline_runs(10)
    if runs.empty:
        st.info("No pipeline run has been recorded yet.")
    else:
        display = runs[["started_at", "elapsed_seconds", "requested_price_symbols", "price_success", "scorable_symbols", "screener_rows", "report_path"]]
        compact_table(display, 260)

    st.subheader("Rank Snapshot Store")
    status = rank_snapshot_status(state["universe"])
    compact_table(pd.DataFrame([status]), 160)
    snapshots = load_rank_snapshots() if status.get("snapshot_exists") else pd.DataFrame()
    if not snapshots.empty:
        coverage = rank_snapshot_coverage(snapshots, state["universe"])
        compact_table(coverage.tail(12), 240)

    st.subheader("Recent Reports")
    report_rows = [{"Report": str(path), "Modified": pd.Timestamp(path.stat().st_mtime, unit="s")} for path in list_reports()[:10]]
    compact_table(pd.DataFrame(report_rows), 220)

    st.subheader("Paper Audit")
    compact_table(read_audit(10), 220)

    st.subheader("Config")
    st.code(json.dumps(cfg, indent=2), language="json")

    st.subheader("Local Paths")
    st.write(f"Root: `{ROOT}`")
    st.write(f"Config example: `{EXAMPLE_CONFIG_PATH}`")
    st.write(f"Data directory: `{ROOT / cfg.get('data_dir', 'data')}`")
