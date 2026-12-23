from __future__ import annotations

import streamlit as st
from services.issuer_validation_service import build_issuer_validation, validation_summary


def render(snapshot):
    st.title("Universe Validation")
    st.caption("Issuer identity, US listing, market-cap eligibility and evidence coverage. Unknown facts remain pending.")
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
    st.info("Eligibility uses the repository's USD 100M–2B market-cap target and US exchange listing. Liquidity is displayed but is not used as a pass/fail rule until a minimum ADV threshold is explicitly approved.")
    if result.empty:
        st.warning("No universe rows are available.")
        return
    status = st.multiselect("Eligibility status", ["Eligible", "Pending", "Ineligible"], default=["Eligible", "Pending", "Ineligible"])
    visible = result[result["Eligibility Status"].isin(status)]
    st.caption(f"Showing {len(visible)} of {len(result)} companies. Pending means evidence is missing or stale, not that the issuer failed.")
    st.dataframe(visible, width="stretch", hide_index=True)
    st.download_button("Export validation results", visible.to_csv(index=False).encode("utf-8"), "universe-validation.csv", "text/csv")
