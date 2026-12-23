from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot
from services.matching_service import build_matching_universe, filter_matching_universe


DISPLAY_COLUMNS = [
    "Ticker", "Company", "Country", "Exchange", "Sector", "Industry",
    "Market Cap USD", "Research Score /100", "Evidence Coverage %",
    "Revenue Growth YoY %", "Gross Margin %", "ADV USD",
    "Research Status", "Priority",
]


def _options(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return []
    return sorted(value for value in frame[column].dropna().astype(str).str.strip().unique() if value)


def _format_display(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    if "Market Cap USD" in result:
        result["Market Cap"] = result["Market Cap USD"].map(lambda x: "N/A" if pd.isna(x) else f"${x / 1e9:,.2f}B" if x >= 1e9 else f"${x / 1e6:,.1f}M")
    if "Research Score /100" in result:
        result["Research Score"] = result["Research Score /100"].map(lambda x: "N/A" if pd.isna(x) else f"{x:.1f}")
    for col in ["Revenue Growth YoY %", "Gross Margin %"]:
        if col in result:
            result[col] = result[col].map(lambda x: "N/A" if pd.isna(x) else f"{x:.1f}%")
    if "ADV USD" in result:
        result["ADV USD"] = result["ADV USD"].map(lambda x: "N/A" if pd.isna(x) else f"${x / 1e6:,.2f}M" if x >= 1e6 else f"${x:,.0f}")
    columns = [c for c in [
        "Ticker", "Company", "Country", "Exchange", "Sector", "Industry",
        "Market Cap", "Research Score", "Evidence Coverage %",
        "Revenue Growth YoY %", "Gross Margin %", "ADV USD",
        "Research Status", "Priority",
    ] if c in result.columns]
    return result[columns]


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
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Companies in universe", f"{len(frame):,}")
    k2.metric("Priority research", int(frame.get("Priority", pd.Series(dtype=str)).eq("High").sum()))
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

    sort_col = st.selectbox("Sort by", [c for c in [
        "Ticker", "Company", "Market Cap USD", "Research Score /100",
        "Evidence Coverage %", "Revenue Growth YoY %", "ADV USD",
    ] if c in filtered.columns], index=0)
    descending = st.toggle("Descending", value=False)
    filtered = filtered.sort_values(sort_col, ascending=not descending, na_position="last")
    shown = _format_display(filtered)
    st.dataframe(shown, width="stretch", hide_index=True, height=520)
    st.download_button(
        "Download filtered companies",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="matching_companies.csv",
        mime="text/csv",
    )

    st.subheader("Compare companies")
    ticker_options = filtered["Ticker"].astype(str).tolist()
    selected = st.multiselect("Select companies to compare", ticker_options, max_selections=5, placeholder="Choose up to five tickers")
    if selected:
        compare = filtered[filtered["Ticker"].isin(selected)].copy()
        compare_cols = [c for c in [
            "Ticker", "Company", "Sector", "Industry", "Market Cap USD",
            "Research Score /100", "Evidence Coverage %", "Revenue Growth YoY %",
            "Gross Margin %", "FCF Margin %", "ADV USD", "Cash Runway Years",
            "Insider Ownership %", "Institutional Ownership %", "Research Status",
        ] if c in compare.columns]
        st.dataframe(compare[compare_cols].set_index("Ticker").T, width="stretch")
        st.caption("Comparison uses repository values only. Missing fields remain N/A; no external market data is inferred.")
