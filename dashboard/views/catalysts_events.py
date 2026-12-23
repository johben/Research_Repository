from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot


def render(snapshot: RepositorySnapshot) -> None:
    st.title("Catalysts & Events")
    universe = snapshot.table("universe.csv")
    all_catalysts = snapshot.table("catalysts.csv")
    ipo = snapshot.table("ipo_tracker.csv")

    # The company selector represents the full research universe, not only
    # companies that already have catalyst records.
    universe_tickers = (
        universe["Ticker"].dropna().astype(str).str.strip().tolist()
        if "Ticker" in universe.columns else []
    )
    catalyst_tickers = (
        all_catalysts["Ticker"].dropna().astype(str).str.strip().tolist()
        if "Ticker" in all_catalysts.columns else []
    )
    tickers = sorted({ticker for ticker in universe_tickers + catalyst_tickers if ticker})
    options = ["All companies"] + tickers

    selected = st.selectbox("Company", options, key="catalyst_company_filter")
    df = all_catalysts.copy()
    if selected != "All companies":
        if "Ticker" not in df.columns:
            df = df.iloc[0:0]
        else:
            df = df[df["Ticker"].astype(str).str.strip().str.upper() == selected.upper()]

    search = st.text_input("Search catalyst", key="catalyst_search")
    if search and not df.empty:
        mask = df.astype(str).apply(
            lambda column: column.str.contains(search, case=False, na=False)
        ).any(axis=1)
        df = df[mask]

    st.metric("Catalyst records", len(df))
    if df.empty:
        if selected == "All companies":
            st.info("No catalyst records are registered yet. Add dated, sourced events to catalysts.csv.")
        else:
            st.info(
                f"No catalysts are currently registered for {selected}. "
                "This does not mean the company has no upcoming catalysts; research coverage is pending."
            )
    else:
        st.dataframe(df, width="stretch", hide_index=True)
        date_column = next(
            (
                column for column in df.columns
                if column.strip().lower() in (
                    "date", "event date", "expected date", "catalyst date",
                    "expected date/window",
                )
            ),
            None,
        )
        if date_column:
            parsed_dates = pd.to_datetime(df[date_column], errors="coerce")
            dated = df.loc[parsed_dates.notna()].copy()
            if not dated.empty:
                dated["Parsed date"] = parsed_dates[parsed_dates.notna()]
                st.subheader("Dated events")
                st.dataframe(
                    dated.sort_values("Parsed date"),
                    width="stretch",
                    hide_index=True,
                )

    st.subheader("IPO, lock-up & potential supply")
    if ipo.empty:
        st.info("No IPO or lock-up events recorded.")
    else:
        ipo_view = ipo
        if selected != "All companies" and "Ticker" in ipo.columns:
            ipo_view = ipo[ipo["Ticker"].astype(str).str.strip().str.upper() == selected.upper()]
        if ipo_view.empty:
            st.info(f"No IPO or lock-up records are registered for {selected}.")
        else:
            st.dataframe(ipo_view, width="stretch", hide_index=True)

    st.caption(
        "The company filter includes every ticker in universe.csv. "
        "Missing event records are shown as pending research, not as evidence that no catalyst exists."
    )
