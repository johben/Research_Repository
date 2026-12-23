from __future__ import annotations

import pandas as pd
import streamlit as st

from services.issuer_validation_service import build_issuer_validation, validation_summary


def _search_filter(frame: pd.DataFrame) -> pd.DataFrame:
    query = st.text_input(
        "Search ticker or company",
        placeholder="e.g. RSKD or Riskified",
        key="universe_validation_search",
    ).strip().casefold()
    if not query:
        return frame
    mask = (
        frame["Ticker"].fillna("").astype(str).str.casefold().str.contains(query, regex=False)
        | frame["Company"].fillna("").astype(str).str.casefold().str.contains(query, regex=False)
    )
    return frame.loc[mask].copy()


def render(snapshot):
    st.title("Universe Validation")
    st.caption(
        "Issuer identity, US listing, market-cap eligibility and field-level evidence coverage. "
        "Unknown facts remain pending."
    )
    tables = snapshot.tables
    result = build_issuer_validation(
        tables.get("universe.csv"),
        tables.get("issuer_profiles.csv"),
        tables.get("market_data.csv"),
    )
    summary = validation_summary(result)

    cols = st.columns(4)
    cols[0].metric("Discovery companies", summary["total"])
    cols[1].metric("Eligible", summary["eligible"])
    cols[2].metric("Pending verification", summary["pending"])
    cols[3].metric("Ineligible", summary["ineligible"])
    st.info(
        "Eligibility requires a supported US listing, active listing status, market capitalization "
        "of USD 100M–2B, fresh observations and separate traceable issuer and market-data evidence. "
        "Country of incorporation is informational. ADV is not a pass/fail rule unless a threshold "
        "is explicitly configured."
    )

    if result.empty:
        st.warning("No universe rows are available.")
        return

    filter_cols = st.columns([1.2, 1.2, 2])
    with filter_cols[0]:
        statuses = st.multiselect(
            "Eligibility",
            ["Eligible", "Pending", "Ineligible"],
            default=["Eligible", "Pending", "Ineligible"],
        )
    with filter_cols[1]:
        coverage = st.multiselect(
            "Source coverage",
            ["Complete", "Incomplete"],
            default=["Complete", "Incomplete"],
        )
    with filter_cols[2]:
        st.caption("Filters use AND logic. Pending means evidence is missing, incomplete, duplicated or stale; it does not mean the issuer failed.")

    visible = result[
        result["Eligibility Status"].isin(statuses)
        & result["Source Coverage"].isin(coverage)
    ].copy()
    visible = _search_filter(visible)
    st.caption(f"Showing {len(visible)} of {len(result)} companies.")

    st.subheader("Eligibility checks")
    summary_columns = [
        "Ticker", "Company", "Exchange", "Exchange Check", "Listing Check",
        "Market Cap USD", "Market Cap As Of", "Market Cap Check",
        "Liquidity Check", "Issuer Evidence Status", "Market Data Evidence Status",
        "Source Coverage", "Eligibility Status", "Issues",
    ]
    st.dataframe(visible[summary_columns], width="stretch", hide_index=True)

    st.subheader("Evidence register")
    st.caption(
        "Evidence is displayed in separate issuer and market-data registers to keep source provenance "
        "readable. Ticker and company remain the first columns in both tables."
    )
    issuer_tab, market_tab = st.tabs(["Issuer evidence", "Market data evidence"])

    with issuer_tab:
        issuer_columns = [
            "Ticker", "Company", "Legal Name", "Exchange", "Listing Status",
            "Country of Incorporation", "Issuer Last Verified", "Issuer Evidence Status",
            "Issuer Source URL", "Issuer Source Type",
        ]
        issuer_view = visible[issuer_columns].copy()
        st.dataframe(
            issuer_view,
            width="stretch",
            hide_index=True,
            column_config={
                "Issuer Source URL": st.column_config.LinkColumn(
                    "Issuer source", display_text="Open source", help="Open the source used to verify issuer identity and listing."
                )
            },
        )

    with market_tab:
        market_columns = [
            "Ticker", "Company", "Market Cap USD", "Market Cap As Of",
            "ADV USD", "ADV As Of", "Market Data Evidence Status",
            "Market Data Source URL", "Market Data Source Type",
        ]
        market_view = visible[market_columns].copy()
        st.dataframe(
            market_view,
            width="stretch",
            hide_index=True,
            column_config={
                "Market Data Source URL": st.column_config.LinkColumn(
                    "Market-data source", display_text="Open source", help="Open the source used for market observations."
                )
            },
        )

    with st.expander("Validation issues — detail by company", expanded=False):
        issue_view = visible[["Ticker", "Company", "Eligibility Status", "Issues"]].copy()
        st.dataframe(issue_view, width="stretch", hide_index=True)

    st.download_button(
        "Export validation results",
        visible.to_csv(index=False).encode("utf-8"),
        "universe-validation.csv",
        "text/csv",
    )
