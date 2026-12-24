from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot
from services.finviz_store import FinvizLocalStore
from services.technical_data_service import (
    NUMERIC_COLUMNS, combine_technical_sources, prepare_technical_data,
    validate_technical_data, technical_coverage,
)
from services.technical_scanner import build_technical_scanner, filter_scanner
from services.technical_signals import detect_unusual_activity
from services.technical_charts import normalized_performance, performance_figure, price_technical_figure


def _latest_observations(technical: pd.DataFrame) -> pd.DataFrame:
    if technical.empty:
        return technical
    return technical.sort_values(["Ticker", "Price As Of"]).drop_duplicates("Ticker", keep="last").reset_index(drop=True)


def _render_scanner(technical: pd.DataFrame) -> None:
    st.markdown("#### Market Scanner")
    scanner = build_technical_scanner(_latest_observations(technical))
    if scanner.empty:
        st.info("No technical observations available for scanning.")
        return
    c1,c2,c3,c4 = st.columns(4)
    selected_tickers = c1.multiselect("Tickers", sorted(scanner["Ticker"].unique()), default=[], key="technical_scanner_tickers")
    selected_states = c2.multiselect("Trend state", ["Bullish","Recovery","Weakening","Bearish","Mixed","Insufficient Data"], default=[], key="technical_scanner_states")
    above = c3.selectbox("Position vs SMA 200", ["All","Above","Below"], key="technical_scanner_sma200")
    min_rvol = c4.number_input("Minimum relative volume", min_value=0.0, max_value=20.0, value=0.0, step=0.25, key="technical_scanner_rvol")
    filtered = filter_scanner(scanner, selected_tickers, selected_states, above, min_rvol)
    st.caption("Green = price above SMA 200; this is a descriptive trend condition, not a buy signal.")
    display_cols = [c for c in ["Ticker","Price As Of","Price USD","Trend State","Above SMA 200","Distance SMA 200 %","SMA 50 USD","SMA 200 USD","EMA Bullish","RSI 14","Relative Volume","ATR 14 USD"] if c in filtered]
    def color_state(row):
        above = row.get("Above SMA 200")
        color = "#d1fae5" if pd.notna(above) and bool(above) else "#fee2e2" if pd.notna(above) and not bool(above) else "#fef3c7" if row.get("Trend State") == "Insufficient Data" else ""
        return [f"background-color: {color}"] * len(row) if color else [""]
    if filtered.empty:
        st.info("No companies match the selected filters.")
    else:
        st.dataframe(filtered[display_cols].style.apply(color_state, axis=1), width="stretch", hide_index=True)
    st.caption(f"Showing {len(filtered)} of {len(scanner)} companies with observations. Relative Volume = latest session volume ÷ prior 20-session average volume.")


def _render_comparison(history: pd.DataFrame) -> None:
    st.markdown("#### Comparative Analysis")
    if history.empty:
        st.info("No local OHLCV history is available.")
        return
    available = sorted(history["Ticker"].unique())
    selected = st.multiselect("Compare tickers", available, default=available[:min(4,len(available))], max_selections=8, key="technical_comparison_tickers")
    period = st.selectbox("History window", ["3 months","6 months","1 year","2 years","All available"], index=2, key="technical_comparison_period")
    sessions = {"3 months":63,"6 months":126,"1 year":252,"2 years":504,"All available":0}[period]
    if len(selected) < 2:
        st.info("Select at least two tickers to compare relative performance.")
        return
    performance = normalized_performance(history, selected, sessions)
    if performance.empty:
        st.warning("The selected tickers do not have enough overlapping dates for a common-base comparison.")
        return
    st.plotly_chart(performance_figure(performance), width="stretch")
    summary = pd.DataFrame({
        "Ticker": performance.columns,
        "Latest index": [performance[c].iloc[-1] for c in performance.columns],
        "Return %": [(performance[c].iloc[-1]/100-1)*100 for c in performance.columns],
    })
    st.dataframe(summary.style.format({"Latest index":"{:.2f}","Return %":"{:+.2f}%"}), width="stretch", hide_index=True)
    st.caption("All selected series are rebased to 100 on their first shared trading date; this avoids comparing different starting dates.")


def _render_unusual_activity(history: pd.DataFrame) -> None:
    st.markdown("#### Unusual Activity")
    events = detect_unusual_activity(history)
    if events.empty:
        st.info("No rule-based unusual technical events were detected in the latest 20 sessions. This does not imply absence of market risk.")
        return
    kinds = sorted(events["Signal"].unique())
    selected = st.multiselect("Event types", kinds, default=kinds, key="technical_activity_types")
    filtered = events[events["Signal"].isin(selected)]
    st.dataframe(filtered, width="stretch", hide_index=True)
    st.caption("Rules: SMA 200 and EMA 8/21 crossovers, relative volume ≥ 2x prior 20-session average, and ATR% ≥ 1.5x its prior 20-session median. Events are descriptive, not trade recommendations.")


def _render_chart(history: pd.DataFrame) -> None:
    st.markdown("#### Technical Chart")
    if history.empty:
        st.info("No local OHLCV history is available for charting.")
        return
    tickers = sorted(history["Ticker"].unique())
    c1, c2 = st.columns([1, 2])
    ticker = c1.selectbox("Company chart", tickers, key="technical_chart_ticker")
    period = c2.selectbox("Chart window", ["3 months","6 months","1 year","2 years","All available"], index=2, key="technical_chart_period")
    sessions = {"3 months":63,"6 months":126,"1 year":252,"2 years":504,"All available":0}[period]
    data = history[history["Ticker"] == ticker].sort_values("Date")
    visible = data.tail(sessions) if sessions else data
    st.plotly_chart(price_technical_figure(history, ticker, sessions=sessions), width="stretch")
    st.caption(f"{ticker}: displaying {len(visible):,} of {len(data):,} daily observations · visible range {visible['Date'].min()} to {visible['Date'].max()}. Indicators are calculated using all available prior history before applying the chart window.")


def render_technical_view(snapshot: RepositorySnapshot, tickers: list[str]) -> None:
    st.subheader("Technical Intelligence")
    repository_raw = snapshot.table("technical_metrics.csv")
    try:
        store = FinvizLocalStore()
        local_raw = store.load_technical_metrics(tickers)
        history = store.load_ohlcv_universe(tickers)
    except Exception as exc:
        local_raw = pd.DataFrame()
        history = pd.DataFrame()
        st.warning(f"Local Finviz observations could not be loaded: {type(exc).__name__}.")
    raw = combine_technical_sources(repository_raw, local_raw)
    technical = prepare_technical_data(raw, tickers)
    coverage = technical_coverage(raw, tickers)
    a,b,c,d = st.columns(4)
    a.metric("Universe", coverage["companies"])
    b.metric("With observations", coverage["with_observations"])
    c.metric("OHLCV symbols", int(history["Ticker"].nunique()) if not history.empty else 0)
    d.metric("Without observations", coverage["without_observations"])
    if raw.empty and history.empty:
        st.info("No technical observations or local OHLCV history are available for this result set.")
        return
    if not raw.empty:
        issues = validate_technical_data(raw)
        if issues:
            with st.expander(f"Data-quality warnings ({len(issues)})", expanded=False):
                for issue in issues:
                    st.warning(issue)
    st.caption("Local-first technical research using the existing Finviz SQLite database. Opening this page makes no new provider requests. Missing values remain missing.")
    scanner_tab, comparison_tab, activity_tab, chart_tab = st.tabs(["Market Scanner","Comparative Analysis","Unusual Activity","Technical Chart"])
    with scanner_tab:
        _render_scanner(technical)
    with comparison_tab:
        _render_comparison(history)
    with activity_tab:
        _render_unusual_activity(history)
    with chart_tab:
        _render_chart(history)
