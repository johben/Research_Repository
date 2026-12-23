from __future__ import annotations

from datetime import date, datetime, timezone
import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot


def _parse_date(value: object) -> date | None:
    """Parse common ISO date values without pandas' vectorized datetime parser."""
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
    """Pass a predictable string-only frame to Streamlit/Arrow."""
    result = frame.copy()
    for column in result.columns:
        result[column] = result[column].map(lambda value: "" if value is None else str(value))
    return result


def render(snapshot: RepositorySnapshot) -> None:
    st.title("Research Monitoring")

    universe = snapshot.table("universe.csv")
    sources = snapshot.table("sources/source-register.csv")
    priority = snapshot.table("priority_research.csv")
    watch = snapshot.table("watchlist.csv")
    rejected = snapshot.table("rejected.csv")

    columns = st.columns(4)
    for column, label, frame in zip(
        columns,
        ["Priority Research", "Watchlist", "Rejected", "Sources registered"],
        [priority, watch, rejected, sources],
    ):
        column.metric(label, len(frame))

    st.subheader("Source register")
    if sources.empty:
        st.info("No sources registered.")
    else:
        if "Ticker" in sources.columns:
            options = ["All"] + sorted(sources["Ticker"].astype(str).unique().tolist())
            ticker = st.selectbox("Filter source ticker", options)
            if ticker != "All":
                sources = sources[sources["Ticker"].astype(str) == ticker]
        st.dataframe(_display_frame(sources), width="stretch", hide_index=True)

    st.subheader("Coverage & stale research")
    if universe.empty:
        st.info("Universe unavailable.")
    else:
        visible_columns = [
            name for name in [
                "Ticker", "Company", "Market Cap USD", "Market Cap As Of",
                "Last Reviewed", "Source URL", "Notes",
            ] if name in universe.columns
        ]
        data = universe[visible_columns].copy()

        review_column = next(
            (name for name in data.columns if name.lower() in ("last reviewed", "last_reviewed")),
            None,
        )
        if review_column:
            today = datetime.now(timezone.utc).date()
            review_status = []
            for value in data[review_column].tolist():
                reviewed = _parse_date(value)
                if reviewed is None:
                    review_status.append("Missing / invalid date")
                elif (today - reviewed).days > 90:
                    review_status.append("Review due")
                else:
                    review_status.append("Recent")
            data["Review status"] = review_status

        st.dataframe(_display_frame(data), width="stretch", hide_index=True)

    st.subheader("Research lists")
    for label, frame in [
        ("Priority research", priority),
        ("Watchlist", watch),
        ("Rejected candidates", rejected),
    ]:
        with st.expander(label):
            if frame.empty:
                st.caption("No records.")
            else:
                st.dataframe(_display_frame(frame), width="stretch", hide_index=True)
