from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot
from services.finviz_store import FinvizLocalStore
from services.technical_data_service import (
    NUMERIC_COLUMNS, combine_technical_sources, prepare_technical_data,
    validate_technical_data, technical_coverage,
)


def _display_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.columns:
        if column in NUMERIC_COLUMNS:
            result[column] = result[column].map(
                lambda value: "N/A" if pd.isna(value) else f"{value:,.2f}"
            ).astype("string")
        else:
            result[column] = result[column].map(
                lambda value: "N/A" if pd.isna(value) or str(value).strip() == "" else str(value)
            ).astype("string")
    return result


def render_technical_view(snapshot: RepositorySnapshot, tickers: list[str]) -> None:
    st.subheader("Technical View")
    repository_raw = snapshot.table("technical_metrics.csv")
    try:
        local_raw = FinvizLocalStore().load_technical_metrics(tickers)
    except Exception as exc:
        local_raw = pd.DataFrame()
        st.warning(f"Local Finviz observations could not be loaded: {type(exc).__name__}.")
    raw = combine_technical_sources(repository_raw, local_raw)
    technical = prepare_technical_data(raw, tickers)
    coverage = technical_coverage(raw, tickers)
    a, b, c = st.columns(3)
    a.metric("Companies in result set", coverage["companies"])
    b.metric("With technical observations", coverage["with_observations"])
    c.metric("Without observations", coverage["without_observations"])

    if raw.empty:
        st.info(
            "No technical observations have been recorded yet. The repository ledger and local "
            "Finviz database are both empty for the current result set."
        )
        st.caption(
            "Planned indicators: price, SMA 20/50/200, EMA 8/21, RSI 14, ATR 14, "
            "relative volume, average dollar volume and 52-week range."
        )
        return

    issues = validate_technical_data(raw)
    if issues:
        with st.expander(f"Data-quality warnings ({len(issues)})", expanded=True):
            for issue in issues:
                st.warning(issue)

    if technical.empty:
        st.info("No technical observations match the current company result set.")
        return

    st.caption(
        "Point-in-time observations from the repository ledger and local Finviz SQLite database. "
        "Local Finviz observations take precedence when ticker and observation date match. "
        "This view does not infer trading signals or treat missing values as zero."
    )
    available = [column for column in technical.columns if column in [
        "Ticker", "Price USD", "Price As Of", "SMA 20 USD", "SMA 50 USD",
        "SMA 200 USD", "EMA 8 USD", "EMA 21 USD", "RSI 14", "ATR 14 USD",
        "Relative Volume", "Average Dollar Volume USD", "52W High USD",
        "52W Low USD", "Technical Source Type", "Verified At",
    ]]
    st.dataframe(_display_frame(technical[available]), width="stretch", hide_index=True)
    st.download_button(
        "Export technical observations",
        technical.to_csv(index=False).encode("utf-8"),
        "technical_observations.csv",
        "text/csv",
        key="export_technical_observations",
    )
