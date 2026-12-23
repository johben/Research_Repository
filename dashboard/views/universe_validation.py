from __future__ import annotations

import streamlit as st
from services.issuer_validation_service import build_issuer_validation, validation_summary


def render(snapshot):
    st.title("Universe Validation")
    st.caption("Issuer identity, US listing, market-cap eligibility and field-level evidence coverage. Unknown facts remain pending.")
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
    st.info("Eligibility requires a supported US listing, active listing status, market capitalization of USD 100M–2B, fresh observations and separate traceable issuer and market-data evidence. Country of incorporation is informational. ADV is not a pass/fail rule unless a threshold is explicitly configured.")

    if result.empty:
        st.warning("No universe rows are available.")
        return

    status = st.multiselect("Eligibility status", ["Eligible", "Pending", "Ineligible"], default=["Eligible", "Pending", "Ineligible"])
    visible = result[result["Eligibility Status"].isin(status)].copy()
    st.caption(f"Showing {len(visible)} of {len(result)} companies. Pending means evidence is missing, incomplete, duplicated or stale; it does not mean the issuer failed.")

    summary_columns = ["Ticker", "Company", "Exchange", "Exchange Check", "Listing Status", "Listing Check",
                       "Market Cap USD", "Market Cap As Of", "Market Cap Check", "ADV USD",
                       "Liquidity Check", "Issuer Evidence Status", "Market Data Evidence Status",
                       "Source Coverage", "Eligibility Status", "Issues"]
    st.dataframe(visible[summary_columns], width="stretch", hide_index=True)

    with st.expander("Evidence register — field-level provenance", expanded=False):
        evidence_columns = ["Ticker", "Legal Name", "Country of Incorporation", "Issuer Last Verified",
                            "Issuer Source URL", "Issuer Source Type", "Market Data Source URL",
                            "Market Data Source Type", "Market Data Evidence Status", "Source Coverage"]
        st.dataframe(visible[evidence_columns], width="stretch", hide_index=True)
    st.download_button("Export validation results", visible.to_csv(index=False).encode("utf-8"), "universe-validation.csv", "text/csv")
