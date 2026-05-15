import streamlit as st

from core.config import load_config
from market_data.cache import available_tickers
from market_data.universe_filter import screener_tickers_from_working_universe, universe_filter_summary
from ui.pages import page_execution, page_portfolio, page_screener, page_single_stock, page_strategy_lab, page_system, page_today


st.set_page_config(page_title="DataWhale", layout="wide", page_icon="🐋")

PAGES = {
    "Today": page_today,
    "Screener": page_screener,
    "Single Stock": page_single_stock,
    "Portfolio": page_portfolio,
    "Strategy Lab": page_strategy_lab,
    "Execution": page_execution,
    "System": page_system,
}


def sidebar_state() -> dict:
    cfg = load_config()
    tickers = available_tickers()
    market_universe = screener_tickers_from_working_universe()
    active_universe = market_universe or [t for t in cfg.get("default_universe", []) if t in tickers] or tickers[:10]
    summary = universe_filter_summary()
    with st.sidebar:
        st.title("DataWhale")
        st.caption("Automated analysis and trading workflow")
        ticker = st.selectbox("Primary ticker", tickers, index=tickers.index("NVDA") if "NVDA" in tickers else 0)
        st.metric("Active Market Universe", len(active_universe))
        st.caption(f"Filtered working set: {summary.get('working_symbols', 0)} symbols")
        st.caption(f"Local price files: {len(tickers)} symbols")
        st.divider()
        st.caption("Today uses the filtered market universe automatically.")
        st.caption("Heavy external jobs still require explicit action.")
        st.caption("Broker/live trading is disabled in this MVP.")
    return {"ticker": ticker, "universe": active_universe, "config": cfg}


def main() -> None:
    state = sidebar_state()
    st.title("DataWhale")
    st.caption("Fast, modular, benchmark-first trading research system")
    page_name = st.radio("Workflow", list(PAGES), horizontal=True, label_visibility="collapsed")
    st.divider()
    PAGES[page_name](state)


if __name__ == "__main__":
    main()
