from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot
from services.matching_service import build_matching_universe, filter_matching_universe
from services.matching_views_service import fundamental_chart_mode, prepare_financial_history


DISPLAY_COLUMNS = [
    "Ticker", "Company", "Country", "Exchange", "Sector", "Industry",
    "Market Cap USD", "Research Score /100", "Evidence Coverage %",
    "Revenue Growth YoY %", "Gross Margin %", "ADV USD",
    "Research Status", "Priority",
]
FINANCIAL_METRICS = [
    "Revenue USD M", "Revenue Growth YoY %", "Gross Profit USD M",
    "Gross Margin %", "Operating Income USD M", "Net Income USD M",
    "Adjusted EBITDA USD M", "Free Cash Flow USD M",
    "Cash & Investments USD M", "Debt USD M", "SBC USD M", "Diluted Shares M",
]


def _options(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return []
    return sorted(value for value in frame[column].dropna().astype(str).str.strip().unique() if value)


def _format_display(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    if "Market Cap USD" in result:
        result["Market Cap"] = result["Market Cap USD"].map(
            lambda x: "N/A" if pd.isna(x) else f"${x / 1e9:,.2f}B" if x >= 1e9 else f"${x / 1e6:,.1f}M"
        )
    if "Research Score /100" in result:
        result["Research Score"] = result["Research Score /100"].map(
            lambda x: "N/A" if pd.isna(x) else f"{x:.1f}"
        )
    for col in ["Revenue Growth YoY %", "Gross Margin %"]:
        if col in result:
            result[col] = result[col].map(lambda x: "N/A" if pd.isna(x) else f"{x:.1f}%")
    if "ADV USD" in result:
        result["ADV USD"] = result["ADV USD"].map(
            lambda x: "N/A" if pd.isna(x) else f"${x / 1e6:,.2f}M" if x >= 1e6 else f"${x:,.0f}"
        )
    columns = [c for c in [
        "Ticker", "Company", "Country", "Exchange", "Sector", "Industry",
        "Market Cap", "Research Score", "Evidence Coverage %",
        "Revenue Growth YoY %", "Gross Margin %", "ADV USD",
        "Research Status", "Priority",
    ] if c in result.columns]
    return result[columns]


def _render_master_view(filtered: pd.DataFrame) -> None:
    st.subheader("Master View")
    st.caption("Configurable discovery table. Missing values remain N/A and are never ranked as zero.")
    available = [column for column in DISPLAY_COLUMNS if column in filtered.columns]
    defaults = [column for column in [
        "Ticker", "Company", "Sector", "Industry", "Market Cap USD",
        "Research Score /100", "Revenue Growth YoY %", "Gross Margin %",
        "Research Status", "Priority",
    ] if column in available]
    selected_columns = st.multiselect(
        "Visible columns", available, default=defaults, key="matching_master_columns"
    )
    if not selected_columns:
        st.info("Select at least one column to display the Master View.")
    else:
        shown = filtered[selected_columns].copy()
        # Normalize mixed object columns before Streamlit converts the frame to Arrow.
        # Keep fully populated numeric columns numeric; display missing values as N/A.
        for column in shown.columns:
            series = shown[column]
            if pd.api.types.is_numeric_dtype(series.dtype) and not series.isna().any():
                continue
            shown[column] = series.map(
                lambda value: "N/A" if pd.isna(value) else str(value)
            ).astype("string")
        st.dataframe(shown, width="stretch", hide_index=True, height=560)
        st.download_button(
            "Export Master View",
            data=filtered[selected_columns].to_csv(index=False).encode("utf-8"),
            file_name="matching_companies_master.csv",
            mime="text/csv",
            key="export_master_view",
        )


def _render_fundamental_view(snapshot: RepositorySnapshot, tickers: list[str]) -> None:
    st.subheader("Fundamental View")
    metrics = prepare_financial_history(
        snapshot.table("financial_metrics.csv"), tickers
    )
    if metrics.empty:
        st.info(
            "No financial statement history is recorded for the companies currently in the result set. "
            "Add filing-backed rows to financial_metrics.csv to populate this view."
        )
        return

    companies = metrics["Ticker"].dropna().astype(str).unique().tolist()
    selected_tickers = st.multiselect(
        "Companies", companies, default=companies[:5], max_selections=10,
        key="fundamental_companies",
    )
    visible = metrics[metrics["Ticker"].isin(selected_tickers)].copy()
    if visible.empty:
        st.info("Select at least one company with recorded financial metrics.")
        return

    available_metrics = [column for column in FINANCIAL_METRICS if column in visible.columns]
    metric = st.selectbox("Financial metric", available_metrics, key="fundamental_metric")
    st.caption("Values are shown as recorded in the repository. USD monetary values are in millions unless stated otherwise.")
    st.dataframe(visible.drop(columns=["_Fiscal Year", "_Period Order"], errors="ignore"), width="stretch", hide_index=True)

    if "Period Type" not in visible.columns:
        st.warning("Fiscal-period labels could not be classified. The chart is disabled to avoid mixing incomparable periods.")
    else:
        period_types = sorted(visible["Period Type"].dropna().unique().tolist())
        preferred = "Quarterly" if "Quarterly" in period_types else period_types[0]
        period_type = st.selectbox(
            "Comparable period basis", period_types,
            index=period_types.index(preferred), key="fundamental_period_type",
        )
        comparable = visible[visible["Period Type"] == period_type].copy()
        chart_data = comparable.pivot_table(
            index="Fiscal Period", columns="Ticker", values=metric, aggfunc="first"
        )
        chronological_periods = comparable["Fiscal Period"].drop_duplicates().tolist()
        chart_data = chart_data.reindex(chronological_periods)
        chart_mode = fundamental_chart_mode(chart_data)
        if chart_mode == "single_observation":
            ticker = str(chart_data.columns[0])
            period = str(chart_data.index[0])
            value = float(chart_data.iloc[0, 0])
            st.metric(label=f"{ticker} · {metric}", value=f"{value:,.3f}")
            st.caption(f"{period} · Single recorded observation. A trend cannot be inferred from one data point.")
        elif chart_mode == "company_comparison":
            st.bar_chart(chart_data, y_label=metric)
            st.caption("Companies are compared for the same fiscal period; this is not a time trend.")
        elif chart_mode == "trend":
            st.line_chart(chart_data, y_label=metric)
        else:
            st.info("No numeric observations are available for the selected metric and period basis.")
        excluded = len(visible) - len(comparable)
        if excluded:
            st.caption(f"{excluded} observation(s) from other fiscal-period bases are excluded from this chart.")
    st.download_button(
        "Export fundamental history",
        data=visible.to_csv(index=False).encode("utf-8"),
        file_name="matching_companies_fundamentals.csv",
        mime="text/csv",
        key="export_fundamental_view",
    )


def _render_technical_view(snapshot: RepositorySnapshot, tickers: list[str]) -> None:
    st.subheader("Technical View")
    technical = snapshot.table("technical_metrics.csv")
    if technical.empty:
        st.info(
            "Technical data is not yet available in this repository. This view will activate "
            "when technical_metrics.csv contains source-backed observations; no prices or indicators "
            "are fabricated or inferred."
        )
        st.markdown(
            "**Planned coverage:** price and as-of date, SMA 50/200, EMA 8/21, RSI 14, "
            "ATR 14, relative volume, average dollar volume and 52-week range."
        )
        st.caption(f"Current result set: {len(tickers)} companies. Technical coverage: 0 recorded rows.")
        return

    if "Ticker" not in technical.columns:
        st.warning("technical_metrics.csv is present but does not contain the required Ticker column.")
        return
    selected = technical[technical["Ticker"].astype(str).isin(tickers)]
    st.dataframe(selected, width="stretch", hide_index=True)


def render(snapshot: RepositorySnapshot) -> None:
    st.title("Matching Companies")
    st.caption("Discovery and comparison workspace · 100-company research universe · GitHub source of truth")

    frame = build_matching_universe(
        snapshot.table("universe.csv"),
        snapshot.table("priority_research.csv"),
        snapshot.table("research_scores.csv"),
    )
    if frame.empty:
        st.warning("The discovery universe is empty or missing its Ticker column.")
        return

    complete_scores = int(frame.get("Score Complete", pd.Series(dtype=bool)).fillna(False).sum())
    populated_caps = int(frame.get("Market Cap USD", pd.Series(dtype=float)).notna().sum())
    high_priority = int(frame.get("Priority", pd.Series(dtype=str)).eq("High").sum())
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Companies in universe", f"{len(frame):,}")
    k2.metric("High-priority companies", high_priority)
    k3.metric("Market caps populated", f"{populated_caps}/{len(frame)}")
    k4.metric("Evidence-complete scores", complete_scores)

    with st.expander("Filters", expanded=True):
        c1, c2, c3 = st.columns([2, 1, 1])
        query = c1.text_input("Search ticker, company or industry", placeholder="e.g. RSKD, cybersecurity, robotics")
        sectors = c2.multiselect("Sector", _options(frame, "Sector"))
        exchanges = c3.multiselect("Exchange", _options(frame, "Exchange"))
        c4, c5, c6 = st.columns(3)
        statuses = c4.multiselect("Research status", _options(frame, "Research Status"))
        priorities = c5.multiselect("Priority", _options(frame, "Priority"))
        complete_only = c6.checkbox("Evidence-complete scores only", value=False)
        caps = frame["Market Cap USD"].dropna() if "Market Cap USD" in frame else pd.Series(dtype=float)
        if not caps.empty and caps.nunique() > 1:
            low, high = float(caps.min()), float(caps.max())
            cap_range = st.slider("Market cap range (USD)", min_value=low, max_value=high, value=(low, high), format="$%.0f")
        else:
            cap_range = None

    st.caption("Active filters are combined with AND logic. Clear a filter if it conflicts with your search.")
    filtered = filter_matching_universe(
        frame, query=query, sectors=sectors, exchanges=exchanges,
        statuses=statuses, priorities=priorities,
        cap_min=cap_range[0] if cap_range else None,
        cap_max=cap_range[1] if cap_range else None,
        complete_scores_only=complete_only,
    )
    st.subheader("Matching results")
    st.caption(f"Showing {len(filtered):,} of {len(frame):,} companies · blank financial fields mean not yet verified")
    if filtered.empty:
        st.info("No companies match the selected filters.")
        return

    sort_columns = [c for c in [
        "Ticker", "Company", "Market Cap USD", "Research Score /100",
        "Evidence Coverage %", "Revenue Growth YoY %", "ADV USD",
    ] if c in filtered.columns]
    c_sort, c_order = st.columns([3, 1])
    sort_col = c_sort.selectbox("Sort by", sort_columns, index=0)
    descending = c_order.toggle("Descending", value=False)
    filtered = filtered.sort_values(sort_col, ascending=not descending, na_position="last")

    master_tab, fundamental_tab, technical_tab = st.tabs(
        ["Master View", "Fundamental View", "Technical View"]
    )
    with master_tab:
        _render_master_view(filtered)
        st.subheader("Compare companies")
        ticker_options = filtered["Ticker"].astype(str).tolist()
        selected = st.multiselect(
            "Select companies to compare", ticker_options, max_selections=5,
            placeholder="Choose up to five tickers", key="master_compare_tickers",
        )
        if selected:
            compare = filtered[filtered["Ticker"].isin(selected)].copy()
            compare_cols = [c for c in [
                "Ticker", "Company", "Sector", "Industry", "Market Cap USD",
                "Research Score /100", "Evidence Coverage %", "Revenue Growth YoY %",
                "Gross Margin %", "FCF Margin %", "ADV USD", "Cash Runway Years",
                "Insider Ownership %", "Institutional Ownership %", "Research Status",
            ] if c in compare.columns]
            st.dataframe(compare[compare_cols].set_index("Ticker").T, width="stretch")
            st.caption("Comparison uses repository values only. Missing fields remain N/A.")
    with fundamental_tab:
        _render_fundamental_view(snapshot, filtered["Ticker"].astype(str).tolist())
    with technical_tab:
        _render_technical_view(snapshot, filtered["Ticker"].astype(str).tolist())
