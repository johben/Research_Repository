from __future__ import annotations

import pandas as pd
import streamlit as st

from models.repository import RepositorySnapshot
from services.research_intelligence_service import (
    COVERAGE_DOMAINS,
    build_research_intelligence,
    build_comparison,
)


def _string_frame(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.columns:
        result[column] = result[column].map(
            lambda value: "" if value is None else str(value)
        )
    return result


def _missing_domains(value: object) -> list[str]:
    text = str(value or "").strip()
    return [item.strip() for item in text.split(",") if item.strip()]


def _queue_presentation(queue: pd.DataFrame) -> pd.DataFrame:
    """Compact queue; full evidence detail is shown in the company panel."""
    view = queue.copy()
    view["Missing Domains"] = view["Missing Evidence"].map(
        lambda value: len(_missing_domains(value))
    )
    columns = [
        "Ticker", "Company", "Research Status", "Priority",
        "Research Coverage", "Missing Domains", "Score Complete",
        "Final Score /100", "Next Action",
    ]
    return view[columns]


def _coverage_presentation(queue: pd.DataFrame) -> pd.DataFrame:
    """Keep the coverage overview scannable; avoid a very wide evidence-list column."""
    view = queue.copy()
    view["Missing Domains"] = view["Missing Evidence"].map(
        lambda value: len(_missing_domains(value))
    )
    columns = [
        "Ticker", "Company", "Research Coverage", "Coverage Domains Complete",
        "Missing Domains", "Market Cap USD", "Revenue Growth YoY %",
        "Gross Margin %",
    ]
    return view[columns]


def _render_domain_detail(selected: pd.Series, key_prefix: str) -> None:
    missing = _missing_domains(selected.get("Missing Evidence", ""))
    st.markdown(f"**{selected['Ticker']} · {selected['Company']}**")
    st.write(f"**Next research action:** {selected.get('Next Action', 'N/A')}")
    st.caption(
        f"Evidence coverage: {selected.get('Research Coverage', '0/8')} · "
        f"{len(missing)} domains still missing."
    )
    domain_rows = [
        {
            "Evidence domain": domain,
            "Status": "Missing" if domain in missing else "Recorded",
        }
        for domain in COVERAGE_DOMAINS
    ]
    st.dataframe(
        _string_frame(pd.DataFrame(domain_rows)),
        width="stretch",
        hide_index=True,
        height=min(340, 38 * len(domain_rows) + 38),
        key=f"{key_prefix}_{selected['Ticker']}",
    )


def render(snapshot: RepositorySnapshot) -> None:
    st.title("Research Intelligence")
    st.caption(
        "Evidence-aware prioritization, research coverage, company comparison "
        "and decision history."
    )
    queue, _ = build_research_intelligence(snapshot)
    if queue.empty:
        st.warning("The company universe is unavailable.")
        return

    total = len(queue)
    high = int(queue["Priority"].astype(str).str.casefold().eq("high").sum())
    complete_scores = int(queue["Score Complete"].eq("Yes").sum())
    avg_coverage = queue["Coverage Domains Complete"].mean() if total else 0
    a, b, c, d = st.columns(4)
    a.metric("Companies tracked", total)
    b.metric("High-priority research", high)
    c.metric("Evidence-complete scores", complete_scores)
    d.metric("Average evidence coverage", f"{avg_coverage:.1f}/8")

    st.info(
        "Coverage measures the presence of eight research evidence domains. "
        "It is not a quality rating, investment score, probability of success "
        "or eligibility decision. Missing evidence is not treated as negative fundamentals."
    )
    tabs = st.tabs(["Research queue", "Coverage", "Company comparison", "Decision log"])

    with tabs[0]:
        st.subheader("Research queue")
        st.caption(
            "Workflow order uses the repository's explicit Priority field, then "
            "lower evidence coverage first. It is not a return forecast or an investment ranking."
        )
        x, y, z = st.columns([1, 1, 2])
        statuses = ["All"] + sorted(
            v for v in queue["Research Status"].dropna().astype(str).unique() if v
        )
        priorities = ["All"] + sorted(
            v for v in queue["Priority"].dropna().astype(str).unique() if v
        )
        status = x.selectbox("Research status", statuses)
        priority = y.selectbox("Priority", priorities)
        query = z.text_input("Search ticker or company", key="intelligence_queue_search")
        filtered = queue.copy()
        if status != "All":
            filtered = filtered[filtered["Research Status"].astype(str) == status]
        if priority != "All":
            filtered = filtered[filtered["Priority"].astype(str) == priority]
        if query.strip():
            term = query.strip()
            filtered = filtered[
                filtered["Ticker"].str.contains(term, case=False, na=False)
                | filtered["Company"].str.contains(term, case=False, na=False)
            ]

        st.caption(f"Showing {len(filtered)} of {total} companies.")
        st.dataframe(
            _string_frame(_queue_presentation(filtered)),
            width="stretch",
            hide_index=True,
            height=520,
        )
        st.download_button(
            "Export research queue",
            filtered.to_csv(index=False).encode("utf-8"),
            "research_queue.csv",
            "text/csv",
        )

        if not filtered.empty:
            st.divider()
            st.subheader("Company research detail")
            detail_options = filtered["Ticker"].astype(str).tolist()
            default_ticker = "RSKD" if "RSKD" in detail_options else detail_options[0]
            selected_ticker = st.selectbox(
                "Inspect evidence gaps", detail_options,
                index=detail_options.index(default_ticker),
                key="intelligence_queue_detail_ticker",
            )
            selected = filtered[filtered["Ticker"] == selected_ticker].iloc[0]
            _render_domain_detail(selected, "queue_domain_detail")

    with tabs[1]:
        st.subheader("Research coverage")
        st.caption(
            "Coverage is a completeness indicator only. A domain is counted when "
            "the relevant repository ledger contains a usable record."
        )
        coverage = _coverage_presentation(queue)
        st.dataframe(
            _string_frame(coverage),
            width="stretch",
            hide_index=True,
            height=520,
        )
        st.download_button(
            "Export coverage",
            queue.to_csv(index=False).encode("utf-8"),
            "research_coverage.csv",
            "text/csv",
        )
        st.divider()
        st.subheader("Company evidence detail")
        coverage_options = queue["Ticker"].astype(str).tolist()
        default_coverage_ticker = "RSKD" if "RSKD" in coverage_options else coverage_options[0]
        coverage_ticker = st.selectbox(
            "Inspect coverage by company",
            coverage_options,
            index=coverage_options.index(default_coverage_ticker),
            key="intelligence_coverage_detail_ticker",
        )
        coverage_selected = queue[queue["Ticker"] == coverage_ticker].iloc[0]
        _render_domain_detail(coverage_selected, "coverage_domain_detail")

    with tabs[2]:
        st.subheader("Company comparison")
        options = sorted(queue["Ticker"].astype(str).unique().tolist())
        selected = st.multiselect(
            "Select 2–5 companies", options,
            default=["RSKD"] if "RSKD" in options else [],
            max_selections=5,
        )
        if len(selected) < 2:
            st.info("Select at least two companies to compare.")
        else:
            comparison = build_comparison(snapshot, selected)
            st.dataframe(_string_frame(comparison), width="stretch", hide_index=True)
            st.caption("Only recorded values are shown. N/A means the repository has no value for that metric.")
            st.download_button(
                "Export comparison",
                comparison.to_csv(index=False).encode("utf-8"),
                "company_comparison.csv",
                "text/csv",
            )

    with tabs[3]:
        st.subheader("Decision log")
        decisions = snapshot.table("research_decisions.csv")
        if decisions.empty:
            st.info(
                "No research decisions recorded yet. Add a dated, evidence-linked "
                "row to research_decisions.csv when a decision is made."
            )
        else:
            if "Ticker" in decisions.columns:
                tickers = ["All"] + sorted(decisions["Ticker"].astype(str).unique().tolist())
                selected_ticker = st.selectbox("Filter decision ticker", tickers)
                if selected_ticker != "All":
                    decisions = decisions[decisions["Ticker"].astype(str) == selected_ticker]
            st.dataframe(_string_frame(decisions), width="stretch", hide_index=True)
        st.caption(
            "This dashboard is read-only. Decision history is maintained in GitHub "
            "through reviewed CSV changes; no UI writeback is performed."
        )
