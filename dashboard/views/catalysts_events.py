from __future__ import annotations

from datetime import date, datetime, timezone
import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot


def _parse_event_date(value: object) -> date | None:
    """Parse ISO-style event dates without pandas' format inference."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed.date()
    except ValueError:
        try:
            return date.fromisoformat(text[:10])
        except ValueError:
            return None


def _display_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize values before handing tabular data to Streamlit/Arrow."""
    result = frame.copy()
    for column in result.columns:
        result[column] = result[column].map(
            lambda value: "" if value is None else str(value)
        )
    return result


def render(snapshot: RepositorySnapshot) -> None:
    st.title("Catalysts & Events")
    universe = snapshot.table("universe.csv")
    all_catalysts = snapshot.table("catalysts.csv")
    ipo = snapshot.table("ipo_tracker.csv")

    # Include every company in the research universe, even when no catalyst
    # has been recorded for it yet.
    universe_tickers = (
        universe["Ticker"].dropna().astype(str).str.strip().tolist()
        if "Ticker" in universe.columns else []
    )
    catalyst_tickers = (
        all_catalysts["Ticker"].dropna().astype(str).str.strip().tolist()
        if "Ticker" in all_catalysts.columns else []
    )
    tickers = sorted({ticker for ticker in universe_tickers + catalyst_tickers if ticker})
    selected = st.selectbox(
        "Company", ["All companies"] + tickers, key="catalyst_company_filter"
    )

    df = all_catalysts.copy()
    if selected != "All companies":
        if "Ticker" not in df.columns:
            df = df.iloc[0:0]
        else:
            df = df[
                df["Ticker"].astype(str).str.strip().str.upper() == selected.upper()
            ]

    search = st.text_input("Search catalyst", key="catalyst_search")
    if search and not df.empty:
        mask = df.astype(str).apply(
            lambda column: column.str.contains(search, case=False, na=False)
        ).any(axis=1)
        df = df[mask]

    st.metric("Catalyst records", len(df))
    if df.empty:
        if selected == "All companies":
            st.info(
                "No catalyst records are registered yet. Add dated, sourced events to catalysts.csv."
            )
        else:
            st.info(
                f"No catalysts are currently registered for {selected}. "
                "Research coverage is pending; this does not mean the company has no catalysts."
            )
    else:
        st.dataframe(_display_frame(df), width="stretch", hide_index=True)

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
            dated_rows = []
            for _, row in df.iterrows():
                parsed = _parse_event_date(row.get(date_column))
                if parsed is not None:
                    dated_rows.append((parsed, row.to_dict()))

            if dated_rows:
                dated_rows.sort(key=lambda item: item[0])
                dated = pd.DataFrame([row for _, row in dated_rows])
                dated.insert(
                    0, "Parsed date",
                    [parsed.isoformat() for parsed, _ in dated_rows],
                )
                st.subheader("Dated events")
                st.dataframe(
                    _display_frame(dated), width="stretch", hide_index=True
                )

    st.subheader("IPO, lock-up & potential supply")
    if ipo.empty:
        st.info("No IPO or lock-up events recorded.")
    else:
        ipo_view = ipo
        if selected != "All companies" and "Ticker" in ipo.columns:
            ipo_view = ipo[
                ipo["Ticker"].astype(str).str.strip().str.upper() == selected.upper()
            ]
        if ipo_view.empty:
            st.info(f"No IPO or lock-up records are registered for {selected}.")
        else:
            st.dataframe(
                _display_frame(ipo_view), width="stretch", hide_index=True
            )

    st.caption(
        "The company filter includes every ticker in universe.csv. "
        "Missing event records are shown as pending research, not as evidence that no catalyst exists."
    )
