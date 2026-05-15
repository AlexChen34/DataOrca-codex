import pandas as pd
import streamlit as st


def metric_row(items: list[tuple[str, str, str | None]]) -> None:
    cols = st.columns(len(items))
    for col, (label, value, delta) in zip(cols, items):
        col.metric(label, value, delta=delta)


def status_pill(label: str, status: str) -> None:
    color = {
        "approved": "#1f9d55",
        "probation": "#b7791f",
        "archived": "#718096",
        "Risk-On": "#1f9d55",
        "Constructive": "#3182ce",
        "Neutral": "#b7791f",
        "Defensive": "#c53030",
    }.get(status, "#4a5568")
    st.markdown(
        f"<span style='padding:4px 10px;border-radius:999px;background:{color};color:white;font-size:0.85rem'>{label}: {status}</span>",
        unsafe_allow_html=True,
    )


def compact_table(df: pd.DataFrame, height: int = 280) -> None:
    if df.empty:
        st.info("No data available.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True, height=height)
